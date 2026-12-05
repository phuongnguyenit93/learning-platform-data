# Testing the Endpoint in a Live Environment

## 1. Role of Module Actuator in Runtime Testing

Spring Modulith helps divide a Spring Boot application into **application modules** with public APIs and clear dependency relationships. Module graph documentation shows the **structure detected from code**, whereas **Spring Modulith Actuator** provides module metadata from the **started application build**. Upon deployment, you need to confirm that the running build detects the right modules, publishes a valid endpoint, and restricts reading architectural information to authorized personnel.

This lesson belongs to the **Module Actuator** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The full learning module covers application module boundary documentation and interaction observability using module graphs, Actuator, event metrics, tracing, and context propagation. This lesson focuses on **testing the endpoint in a live environment**: from dependencies and HTTP exposure to JSON assertions, Docker/Kubernetes access, security, and post-deploy smoke tests.

After studying this lesson, you should be able to:

1. Distinguish an endpoint that is **registered**, **exposed over HTTP**, **reachable**, and **returning the right architecture**.
2. Call the endpoint on the correct host, port, base path, and profile.
3. Verify HTTP status codes, JSON structure, modules, and dependency types.
4. Create repeatable smoke tests against a specific build.
5. Know when to cross-check against the module graph, architectural tests, and operational telemetry.

## 2. Which Endpoint Should Be Tested?

In current Spring Modulith versions, the architectural endpoint has **ID modulith**, accessed by default at the URL:

~~~http
GET /actuator/modulith HTTP/1.1
Host: localhost:8080
~~~

The endpoint reads metadata of the application modules recognized by the application: technical name, display name, root package, and dependency relationships. It is not an endpoint for re-running architecture tests, invoking listeners, or replaying events.

**Version note:** Current Spring Modulith APIs use the path **/actuator/modulith**; very old versions used endpoint ID **applicationmodules**. When an application belongs to an older release train, check the exact documentation for its version, dependencies, and Actuator discovery before concluding a URL is wrong.

~~~mermaid
flowchart LR
    Test["Tester / CI"] --> Net["Network / Gateway / Port-forward"]
    Net --> Auth["Security + HTTP exposure"]
    Auth --> Endpoint["GET /actuator/modulith"]
    Endpoint --> Json["Module metadata JSON"]
    Json --> Check["Compare module names, packages, dependencies"]
    Check --> Verdict{"Matches contract?"}
    Verdict -->|Yes| Pass["PASS"]
    Verdict -->|No| Investigate["Investigate build, profile, structure"]
~~~

For a test run to be meaningful, **HTTP 200 is only the first step**. The JSON body may still miss modules, contain wrong packages, or show relationships inconsistent with the expected architecture.

## 3. Preparing Dependencies and Configuration

### 3.1. Dependencies

If you need both Module Actuator and inter-module observation instrumentation, use the Spring Modulith **Insight starter**:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

The starter includes Spring Modulith's Actuator and observability integration alongside foundational Actuator support. If you only need the metadata endpoint, use the component dependencies:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
}
~~~

These examples assume the application already declares a **compatible BOM or dependency management** for Spring Boot and Spring Modulith; do not manually mix versions from the two ecosystems. Having only **spring-boot-starter-actuator** will not automatically create Spring Modulith's architectural endpoint.

### 3.2. Exposing the Endpoint over HTTP

Example **application.yml** configuration for a lab environment:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info,modulith,metrics
~~~

If the server runs on port 8080 without a separate management port configured, the address is typically **http://localhost:8080/actuator/modulith**.

Spring Boot Actuator **does not expose all endpoints over HTTP by default**. Adding dependencies to register the endpoint bean and configuring exposure to publish the HTTP endpoint are two independent steps. Even after exposure, Spring Security, network policies, or gateways can still block requests. In production, expose only the required list of endpoints and protect architectural metadata from public access.

### 3.3. Using a Separate Management Port

~~~yaml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info,modulith,metrics
~~~

In this case, from the application's proper network environment, test **http://localhost:9090/actuator/modulith**. If using a different **management.endpoints.web.base-path**, managing under a separate context path, or going through a rewriting ingress, the actual URL will change accordingly. Do not assume the management port equals the business port 8080.

## 4. Reading Module Metadata JSON Correctly

Suppose there are three modules:

- **order** creates orders and publishes the **OrderPlaced** event.
- **payment** provides a public API to process payments.
- **notification** listens to the **OrderPlaced** event.

A reasonable dependency flow is:

~~~mermaid
flowchart LR
    O["order"] -->|"USES_COMPONENT"| P["payment"]
    N["notification"] -->|"EVENT_LISTENER"| O
~~~

The arrow direction is **source module depends on target module**. For event listeners, **notification** depends on the event contract published by **order**; **order** does not need to call directly into **notification**'s implementation.

Key fields of the response:

| JSONPath | Meaning |
| --- | --- |
| **$.{moduleName}** | Root object key, which is the module's technical name. |
| **$.{moduleName}.displayName** | Display name. |
| **$.{moduleName}.basePackage** | Recognized root package. |
| **$.{moduleName}.parent** | Parent module if nested modules exist. |
| **$.{moduleName}.nested** | List of nested modules if present. |
| **$.{moduleName}.dependencies[]** | Outgoing dependencies from the current module. |
| **dependencies[].target** | Target module name; references another module key. |
| **dependencies[].types[]** | Types **DEFAULT**, **USES_COMPONENT**, **EVENT_LISTENER**. |

**Illustrative** JSON example, not data from your own system:

~~~json
{
  "order": {
    "displayName": "Order",
    "basePackage": "com.example.shop.order",
    "dependencies": [
      { "target": "payment", "types": ["USES_COMPONENT"] }
    ]
  },
  "payment": {
    "displayName": "Payment",
    "basePackage": "com.example.shop.payment",
    "dependencies": []
  },
  "notification": {
    "displayName": "Notification",
    "basePackage": "com.example.shop.notification",
    "dependencies": [
      { "target": "order", "types": ["EVENT_LISTENER"] }
    ]
  }
}
~~~

Test by **field semantics**, not by matching the entire JSON string. Key ordering is not a meaningful contract; specific modules and relationships must reflect the project's actual design.

## 5. Manual HTTP Testing Procedure

### Step 1 — Verify Application Readiness

Example using management port 9090:

~~~bash
curl -i http://127.0.0.1:9090/actuator/health
~~~

A successful health check confirms an application is responding on the management route, yet **does not prove the Modulith endpoint is registered or exposed**.

### Step 2 — Check Actuator Discovery

~~~bash
curl -i http://127.0.0.1:9090/actuator
~~~

If Actuator discovery is enabled and the client has permission, the JSON may contain the **_links.modulith.href** link. The discovery page can be disabled by configuration; in that case continue checking the specific URL rather than concluding the endpoint does not exist.

### Step 3 — Call the Endpoint with HTTP GET

~~~bash
curl -i -H "Accept: application/json" \
  http://127.0.0.1:9090/actuator/modulith
~~~

Expectation: **HTTP 200**, body is a JSON object containing the expected modules. Content-Type may be **application/json** or an Actuator vendor media type depending on version and content negotiation; do not write tests checking only a single content-type string.

If the endpoint uses a Bearer token per the application's configuration:

~~~bash
# ACTUATOR_TOKEN is retrieved from a secret manager or secure environment.
curl --fail --silent --show-error \
  -H "Authorization: Bearer $ACTUATOR_TOKEN" \
  "https://management.internal.example/actuator/modulith"
~~~

The example above applies only when the system actually uses Bearer tokens. Systems using Basic Auth, mTLS, or sessions must supply the corresponding credentials; never log tokens in pipeline logs or source code.

### Step 4 — Inspect the JSON

With jq on Linux/macOS:

~~~bash
curl -fsS http://127.0.0.1:9090/actuator/modulith \
  | jq 'keys'

curl -fsS http://127.0.0.1:9090/actuator/modulith \
  | jq '.notification.dependencies'
~~~

With PowerShell:

~~~powershell
$data = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:9090/actuator/modulith'
$data.PSObject.Properties.Name
$data.notification.dependencies
~~~

If the endpoint requires authorization, add credentials appropriately; the unauthenticated commands above are only for labs or authorized internal management environments.

## 6. Automated Post-Deployment Smoke Test

A useful smoke test should verify **HTTP**, **JSON shape**, **core modules**, and **a few critical relationships**. Bash example assuming the internal endpoint allows unauthenticated reads (systems with auth must pass proper credentials):

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Example: export ACTUATOR_BASE=http://127.0.0.1:9090/actuator
: "$ACTUATOR_BASE"

response="$(curl --fail --silent --show-error \
  "$ACTUATOR_BASE/modulith")"

# JSON must be an object containing all three modules.
jq -e '
  type == "object"
  and has("order")
  and has("payment")
  and has("notification")
' <<< "$response" > /dev/null

# The order module must belong to the expected package.
jq -e '
  .order.basePackage
  | type == "string" and startswith("com.example.shop.order")
' <<< "$response" > /dev/null

# Notification depends on order's event contract.
jq -e '
  .notification.dependencies
  | any(.[]; .target == "order"
      and (.types | index("EVENT_LISTENER") != null))
' <<< "$response" > /dev/null

echo "PASS: Modulith endpoint matches expected module architecture"
~~~

This script is **for the example architecture**. When using it in a real project, replace module names and packages with your approved values. The script fails if curl does not receive HTTP 2xx, JSON is invalid, or an assertion fails, allowing it to halt the deployment pipeline at the smoke test step.

To verify **no reverse dependency** from order to notification:

~~~bash
printf '%s' "$response" | jq -e '
  .order.dependencies
  | all(.[]; .target != "notification")
' > /dev/null
~~~

Include only truly important constraints in smoke tests. A dependency is not an error by itself; the error lies in violating the architectural contract. Any intentional evolution in the module graph must be reviewed and have its assertions updated in sync.

## 7. Testing in Docker and Kubernetes

### Docker

Example container exposing business port 8080 and management port 9090:

~~~bash
docker run --rm \
  --name shop-modulith \
  -p 18080:8080 \
  -p 19090:9090 \
  shop-modulith:local

# Call from host via the published port.
curl -i http://127.0.0.1:19090/actuator/modulith
~~~

Image and ports are examples only. If the management listener binds to **127.0.0.1 inside the container**, the host-published port may not be reachable. Check **management.server.address**, container networking, port mappings, and firewalls. In production, only allow the management network to connect to this endpoint.

### Kubernetes

To test a specific Pod, use port-forward from an environment with cluster permissions:

~~~bash
# Replace <pod-name> with the actual Pod name.
kubectl -n shop port-forward pod/<pod-name> 19090:9090

# In another terminal:
curl -i http://127.0.0.1:19090/actuator/modulith
~~~

Verify the exact **Pod and revision** being evaluated. During a rolling deployment, accessing via a Service may load-balance to a Pod running the previous version. Port-forwarding does not bypass the application's HTTP authentication and does not replace infrastructure security policies.

When recording test evidence, save **namespace, Pod/instance, image digest/tag, environment/profile, timestamp, and management URL**. Valid JSON read from the wrong release does not validate the release under test.

## 8. Diagnosing HTTP and Security Issues

| Result | Causes to Consider | How to Diagnose |
| --- | --- | --- |
| **200 + valid JSON** | Endpoint works. | Proceed to check module list and dependencies. |
| **401 Unauthorized** | Missing/invalid credentials. | Check token, auth scheme, gateway policy. |
| **403 Forbidden** | Identity present but lacks permission or blocked by policy. | Check roles/authorities, Spring Security, gateway. |
| **404 Not Found** | Wrong path/port/endpoint ID, missing artifact or exposure; could also be from proxy. | Check discovery, dependencies, base-path, routes, and logs of the 404 source. |
| **502/503/504** | Gateway or upstream not ready. | Check ingress, Pod, readiness, and timeouts. |
| **Connection refused/timeout** | No listener / port unreachable. | Check process, port, bind address, firewall, container network. |
| **200 but missing module** | Wrong build/profile, package changed, custom detection. | Check artifact and application modules configuration. |
| **200 but wrong dependency** | API, bean reference, or listener contract changed. | Compare module graph, architecture tests, and code diff. |

**Do not infer a single cause from the status code alone.** An HTTP 404 can come from an ingress or reverse proxy before the request even reaches Spring Boot; inspect response headers/logs and test from an internal network closer to the application.

### Positive and Negative Security Tests

For environments with authorization policies:

1. **Unauthorized client:** the endpoint must be rejected (e.g., HTTP 401/403) or unreachable outside the management network, per deployment policy.
2. **Authorized client:** the endpoint returns 200 and valid JSON.

Example checking HTTP status without printing the body:

~~~bash
curl --silent --output /dev/null --write-out '%{http_code}\n' \
  "https://management.internal.example/actuator/modulith"
~~~

If the project defines a custom **SecurityFilterChain**, Spring Boot may yield control to that configuration. Do not assume the endpoint is secure merely because Spring Security is on the classpath. Architectural metadata can contain internal package names, so restrict exposure scope and read permissions.

## 9. Reconciling Runtime with Architectural Tests

| Tool | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| **Module graph / docs generated from code** | Structure and relationships of the source code used to generate the docs. | Whether the running build matches that exact artifact. |
| **ApplicationModules.verify()** | Tested source code complies with module boundary rules. | Whether the endpoint is exposed or properly secured. |
| **GET /actuator/modulith** | Which modules, packages, and dependencies the started build recognizes. | That an event listener completed, an event was durably delivered, or traces were exported. |

Example pre-deployment architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**ShopApplication** is a hypothetical main class. Run this test in the build pipeline, then run an HTTP smoke check on the exact deployed build. The two checks complement each other.

Changes in JSON to investigate: a module added or missing, an unexpected **basePackage** change, a **USES_COMPONENT** dependency from order to notification (in an event-driven design meant to avoid direct calls), or an **EVENT_LISTENER** no longer recognized. When differences appear, inspect source code and config before concluding it is a runtime bug.

## 10. Combining Module Actuator with Observability

**/actuator/modulith** answers **"which modules exist and how do they depend on one another?"** It does not show how a recent business flow executed. Complementary sources:

| Operational Question | Appropriate Source |
| --- | --- |
| Which module structure does the running build have? | Module Actuator JSON. |
| Is the application ready to serve traffic? | **/actuator/health**, readiness probes. |
| How many domain events were published? | Spring Modulith Micrometer event metrics, e.g., **module.events.published**. |
| Which module interaction is slow? | Module spans and tracing via Zipkin or OTLP/suitable backend. |
| Which async listener failed? | Structured logs, traces, outcome metrics when instrumented. |
| Which publications remain incomplete? | Event Publication Registry if configured with a backing store. |
| Did trace break across thread switches? | Check context propagation, executors, and correlation by eventId. |

Example: the notification module fails to send emails after order placement. Actuator can show that the **notification** module exists and has an **EVENT_LISTENER** relationship with **order**. To see whether **OrderPlaced** was published and how far the listener got, check publication metrics, logs with eventId, tracing, and publication status; HTTP 200 from the architectural endpoint is insufficient.

~~~mermaid
flowchart TD
    M["Module Actuator"] --> Arch["Module boundaries and relationships"]
    H["Health"] --> Ready["Service readiness"]
    E["Event metrics"] --> Count["Published event counts"]
    T["Tracing"] --> Calls["Paths and durations"]
    L["Logs + eventId"] --> Errors["Error details"]
    P["Publication Registry"] --> Pending["Incomplete items if any"]
    Arch --> Investigation["Reconcile architecture and runtime"]
    Ready --> Investigation
    Count --> Investigation
    Calls --> Investigation
    Errors --> Investigation
    Pending --> Investigation
~~~

## 11. Post-Deployment Testing Checklist

| Item | Pass Criteria |
| --- | --- |
| **Correct running build** | Image/revision, Pod/instance, and profile confirmed. |
| **Endpoint** | Correct management URL; authorized client receives HTTP 200. |
| **JSON** | Parseable; root object and mandatory modules present. |
| **Structure** | `basePackage` and target/types relationships match architecture. |
| **Forbidden dependencies** | No direct dependencies violating the contract. |
| **Authorization** | Unauthorized clients cannot read metadata. |
| **Consistency** | Replicas on the same revision return consistent metadata. |
| **Cross-check** | Architecture tests ran in the corresponding build. |
| **Investigation** | Supplementary metrics/logs/traces available when needed. |

Store evidence including **environment, timestamp, revision, instance, status, module list, and assertion results**; do not store tokens in CI logs. For multi-module systems, test contracts that carry business meaning rather than freezing every detail that does not affect architecture.

## 12. Self-Check Questions

1. Why can **/actuator/health** return 200 while **/actuator/modulith** still returns 404?
2. What does HTTP 200 from Module Actuator prove, and what does it leave unproven?
3. If notification receives an event published by order, which direction does the EVENT_LISTENER dependency point?
4. Why is localhost inside a container different from localhost on the host machine?
5. How does a runtime metadata smoke test differ from **ApplicationModules.verify()**?
6. In an async listener incident, why must Actuator be combined with metrics, tracing, and context propagation?

## 13. Official References

- **Spring Modulith — Production-ready Features:** https://docs.spring.io/spring-modulith/reference/production-ready.html — Insight starter, Module Actuator, metadata JSON, observability.
- **Spring Modulith — ApplicationModulesEndpoint API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/actuator/ApplicationModulesEndpoint.html — endpoint ID and role in publishing module metadata.
- **Spring Boot — Actuator Endpoints:** https://docs.spring.io/spring-boot/reference/actuator/endpoints.html — HTTP exposure, access, security, discovery.
- **Spring Boot — Monitoring and Management Over HTTP:** https://docs.spring.io/spring-boot/reference/actuator/monitoring.html — management port and paths.

## 14. Summary

Testing **Module Actuator in a live environment** checks four layers: **dependencies and exposure**, **host/port/path and authorization**, **HTTP and JSON schema**, and **modules/dependencies against the architectural contract**. Running this against the exact deployed build helps catch missing artifacts, wrong profiles, or unexpected architectural changes.

Combining endpoint results with the module graph, **ApplicationModules.verify()**, Actuator health, event metrics, tracing, and logs bridges **intended architecture** with **observed runtime behavior**. Each type of evidence answers a different question; using the right source makes verification and incident investigation far more reliable.
