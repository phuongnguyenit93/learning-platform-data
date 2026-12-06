# Embedded HTTP Servers and Choosing the Right Deployment Environment

A Spring Web Services service can run inside an **embedded HTTP server** packaged as an executable JAR; deploy as a WAR onto a platform-managed servlet container; or run an embedded server behind a **reverse proxy / ingress / load balancer**. All three models serve SOAP endpoints, yet differ in packaging, server lifecycle, TLS, routing, resource limits, scaling, patching, and operational ownership.

The **SPRING_WEB_SERVICES** module teaches **contract-first** SOAP development with XSD/WSDL, JAXB/OXM, endpoints, SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. Therefore, your HTTP server choice must preserve endpoint URLs, SOAP 1.1/1.2 bindings, HTTP methods/`Content-Type`/`SOAPAction`, WSDL/XSD publication, request limits, timeouts, and MIME/MTOM attachments.

Examples use Spring Boot 3.x / Spring Framework 6 / Spring-WS 4.x / Java 17+ as an illustrative baseline, not a claim about the latest version. Real projects must follow their chosen BOM and verify API compatibility — especially never mixing Boot 2 / `javax.servlet` with Boot 3 / `jakarta.servlet`.

> **Principle:** an embedded server is a packaging and operational choice. It does not replace Spring-WS message processing, SOAP security, TLS trust policies, XML parser hardening, or deployment architecture.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe the roles of the servlet container, embedded HTTP server, and `MessageDispatcherServlet`.
- Compare executable JARs, WAR/external containers, and embedded servers behind proxies.
- Choose Tomcat, Jetty, or a platform-supported servlet container based on real needs.
- Configure dependencies, servlet mappings, and SOAP endpoint paths.
- Distinguish Boot auto-configuration from manual dispatcher registration.
- Design TLS/mTLS, forwarded headers, and trust boundaries.
- Enforce limits on request size, MIME parts, connections, threads, and timeouts.
- Publish WSDL/XSD across context paths and reverse proxies.
- Design health checks, graceful shutdown, and rolling deployments.
- Test endpoints, WSDLs, Faults, TLS, and MTOM against a real HTTP server.

## 2. Path of a SOAP Request

Spring-WS processes SOAP contents inside the web application. The embedded servlet container receives the HTTP request, the filter chain applies transport policies, and `MessageDispatcherServlet` dispatches the SOAP payload to the endpoint.

~~~mermaid
flowchart TD
    A["SOAP client"] --> B["DNS / Load balancer / Reverse proxy"]
    B --> C["HTTP connector: Tomcat / Jetty"]
    C --> D["Servlet filters / Spring Security"]
    D --> E["MessageDispatcherServlet"]
    E --> F["SOAP / MIME MessageFactory"]
    F --> G["Endpoint mapping + interceptors"]
    G --> H["@Endpoint + JAXB/OXM"]
    H --> I["Application service / database"]
    I --> J["SOAP response / SOAP Fault"]
~~~

| Layer | Responsibility | Example error |
|---|---|---|
| Proxy/load balancer | Routing, TLS termination, headers, edge limits | 502/504, 413 |
| Embedded server | HTTP parsing, sockets, connectors, Servlet lifecycle | 400, reset, timeout |
| Servlet filters | HTTP authentication/authorization, tracing | 401/403 |
| `MessageDispatcherServlet` | Dispatches SOAP into Spring-WS | Endpoint not found |
| Message factory | Parses SOAP Envelope/MIME | Malformed XML/MIME |
| Interceptors | WS-Security, validation, auditing | Security/validation Fault |
| `@Endpoint` | SOAP operation mapping | Contract/business Fault |
| Application service | Business rules, DB, idempotency | Receiver Fault |

An HTTP 413 from a proxy can occur before the SOAP Envelope is ever parsed, leaving the endpoint no chance to build a SOAP Fault. Clients must handle transport errors alongside SOAP Faults.

## 3. What Is an Embedded Server — and What Is It Not?

An embedded servlet container is packaged directly inside the application runtime. When running an executable JAR, Spring Boot initializes the application context and server factory; the server opens a connector and serves the Servlet.

~~~text
java -jar payments-soap-service.jar
  -> Spring Boot ApplicationContext
  -> ServletWebServerFactory
  -> embedded Tomcat / Jetty
  -> Servlet filters
  -> MessageDispatcherServlet
  -> Spring-WS endpoints
~~~

An embedded server lets the service manage its own start/stop, port, context path, and connector configuration. However, it **does not automatically**:

- Generate XSD/WSDL contracts or verify payload compatibility.
- Authenticate `UsernameToken`, verify XML Signatures, or authorize tenants.
- Protect parsers against XXE if the message factory is unhardened.
- Convert HTTP 413/502 into SOAP Faults.
- Make endpoints stateless or idempotent.
- Horizontally scale itself or manage DB/outbound HTTP pools.

It is strictly the HTTP runtime layer in the SOAP architecture.

## 4. Three Deployment Models

~~~mermaid
flowchart TB
    subgraph A["A. Direct embedded"]
      A1["SOAP client"] --> A2["Java process + embedded server"]
      A2 --> A3["Spring-WS endpoint"]
    end
    subgraph B["B. External container"]
      B1["SOAP client"] --> B2["Tomcat/Jetty platform"]
      B2 --> B3["payments.war"]
      B3 --> B4["Spring-WS endpoint"]
    end
    subgraph C["C. Embedded behind proxy"]
      C1["SOAP client"] --> C2["Ingress / API gateway"]
      C2 --> C3["Java container + embedded server"]
      C3 --> C4["Spring-WS endpoint"]
    end
~~~

| Criterion | Direct embedded | WAR/external | Embedded behind proxy |
|---|---|---|---|
| Packaging | Executable JAR | WAR | JAR/container image |
| Server lifecycle | Application | Platform/container | Shared between app and proxy |
| Connector config | App properties/beans | Container admin | Proxy + app |
| TLS | Embedded connector or edge | Container/proxy | Usually ingress, optionally internal mTLS |
| Scaling | Process/orchestrator | Container cluster | Orchestrator/LB |
| Best suited for | Standalone services | Standardized app server fleets | Kubernetes/edge gateways |

No single option fits everywhere. Choose based on operational capability, patching ownership, certificate lifecycles, routing, and deployment platform.

## 5. Tomcat, Jetty, and Dependency Baseline

Spring Boot supports embedded servlet containers via dependencies and auto-configuration. Tomcat is the common default; Jetty may fit platforms standardized on Jetty. Choose based on support matrices/BOMs, Servlet APIs, tuning, observability, and integration tests — not generic benchmarks alone.

With Maven and Spring Boot dependency management, a baseline can include:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

This is a fragment; versions are managed by the BOM. To swap Tomcat for Jetty, follow the instructions for your exact Boot release: exclude the default starter and add the Jetty starter. Inspect the dependency tree to confirm only the intended container implementation is present with no Servlet/JAXB/SAAJ/WSS4J conflicts.

~~~bash
mvn dependency:tree
./gradlew dependencies --configuration runtimeClasspath
~~~

Run the command for your actual build tool. Never copy dependency snippets from a different Boot release without checking Jakarta Servlet versions and compatibility.

## 6. `MessageDispatcherServlet` and Endpoint Mapping

`MessageDispatcherServlet` is Spring-WS's central Servlet. Servlet mapping defines which HTTP paths dispatch into Spring-WS; endpoint mapping relies on SOAP payload QNames.

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class HealthEndpoint {
    private static final String NS = "urn:example:health:v1";

    @PayloadRoot(namespace = NS, localPart = "CheckStatusRequest")
    @ResponsePayload
    public CheckStatusResponse check(
            @RequestPayload CheckStatusRequest request) {
        return new CheckStatusResponse("UP");
    }
}
~~~

Generated JAXB classes `CheckStatusRequest` and `CheckStatusResponse` are created from XSD via contract-first design. SOAP endpoint mapping is based on the **payload root QName**, not the Java method name or URL path.

~~~text
Servlet mapping:       /ws/*
Endpoint URI:          /ws/payments
Context path:          /
WSDL publication URL:  depends on WsdlDefinition and servlet mapping
~~~

Never assume every app publishes WSDLs at a `.wsdl` suffix. Fetch the actual URL and verify `service`/`port`/`binding`/`operation` and XSD imports.

## 7. Boot Auto-Configuration or Manual Servlet Registration?

Pick **one clear strategy**. If the Boot starter already registers the Spring-WS servlet, use auto-configuration. If you need custom mapping/name/`load-on-startup` or multiple dispatchers, register manually and disable/adjust auto-config per your Boot version. Never configure both on the same path.

### 7.1. Boot Auto-Configuration

~~~yaml
server:
  port: 8080
  servlet:
    context-path: /

spring:
  webservices:
    path: /ws
~~~

Properties depend on the Boot version. Verify your project's configuration properties/BOM, startup logs, and integration tests to confirm the actual servlet mapping.

### 7.2. Manual Registration

~~~java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class SoapServletConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            soapServlet(ApplicationContext applicationContext) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);

        ServletRegistrationBean<MessageDispatcherServlet> bean =
            new ServletRegistrationBean<>(servlet, "/ws/*");
        bean.setName("soap");
        bean.setLoadOnStartup(1);
        return bean;
    }
}
~~~

This is an **alternative** to same-path auto-configuration. `setTransformWsdlLocations(true)` helps rewrite WSDL locations based on the request URL; behind a proxy, verify forwarded headers/public hosts. It does not replace a proxy trust policy.

### 7.3. Multiple Servlet Mappings

Multiple dispatchers can help separate contract families, URLs, or security chains. Ensure non-overlapping mappings, unique WSDL URLs, security covering all paths, and tests for both old and new routes. For a single contract family, a single dispatcher is usually simpler to operate.

## 8. Port, Context Path, and Profiles

An application commonly configures:

~~~yaml
server:
  port: 8080
  servlet:
    context-path: /

spring:
  webservices:
    path: /ws

management:
  server:
    port: 8081
~~~

A dedicated management port does not mean Actuator is safe to expose publicly. Protect network bindings, ingress, authentication, and endpoint exposure.

Production profiles can enable graceful shutdown:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

30 seconds is merely an example; size it around request deadlines and platform termination grace periods. Never store private keys, passwords, or truststore credentials in plaintext inside committed YAML. Use secret injection, mounted secrets, or a platform secret manager.

## 9. Executable JAR vs. WAR

| Characteristic | Executable JAR | WAR/external container |
|---|---|---|
| Startup | `SpringApplication.run` | Container deploys WAR |
| Server | Embedded in runtime | Provided by platform |
| Lifecycle | Managed by process/app | Managed by external container |
| Connector/TLS | App configuration | Container admin/proxy |
| Patching | Rebuild/redeploy app image | Platform patches container and app |
| Context path | App/server config | WAR/container config |
| Resources | Per process/container | Can share container resources |

Executable JAR entry point:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class PaymentsSoapApplication {
    public static void main(String[] args) {
        SpringApplication.run(PaymentsSoapApplication.class, args);
    }
}
~~~

External WARs typically need a Servlet initializer:

~~~java
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

public class PaymentsSoapWarInitializer
        extends SpringBootServletInitializer {
    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(PaymentsSoapApplication.class);
    }
}
~~~

Packaging and `provided` dependency scopes depend on your build plugin/BOM. In external deployments, do not simultaneously start another embedded connector unless the architecture deliberately requires it.

## 10. Reverse Proxies and Forwarded Headers

Production typically places an ingress/gateway in front of embedded servers for public TLS, routing, WAF, rate limits, and DNS.

~~~mermaid
flowchart LR
    C["SOAP partner"] --> L["Load balancer"]
    L --> P["Ingress / reverse proxy"]
    P --> S["Embedded server :8080"]
    S --> W["Spring-WS /ws/*"]
~~~

Check whether the proxy terminates TLS or passes through; whether backend traffic uses HTTP/HTTPS/mTLS; who writes `Host`/`X-Forwarded-Proto`/`X-Forwarded-Host`; whether the backend accepts traffic only from trusted proxies; whether the proxy rewrites HTTP statuses/SOAP Faults; and whether WSDL `soap:address` advertises the right public hostname.

If backend port 8080 is left wide open, callers can bypass WAF/rate limits by calling it directly. Use network policies/firewalls/service meshes to restrict sources. Trust forwarded headers only from proxies that strip/overwrite caller-supplied headers; otherwise WSDLs could leak internal hosts or suffer host-header injection.

## 11. TLS Termination and mTLS

**TLS at the embedded server:** the app owns the server certificate/private key; certificate lifecycles must be managed per service/replica.

**TLS at the proxy:** the edge owns the public certificate while the backend receives internal traffic. Evaluate TLS/mTLS from proxy to app to protect the internal trust boundary.

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/soap-server.p12
    key-store-type: PKCS12
    key-alias: soap-server
~~~

This example shows only the server keystore; passwords must be injected from a secret source. Client certificate authentication needs explicit truststore/client-auth policies and handshake tests.

mTLS authenticates the TLS connection peer; WS-Security `UsernameToken` authenticates message credentials; XML Signature protects signed XML elements. Do not assume a client certificate verified by the proxy automatically informs the Spring app of that identity. Use a trusted identity propagation channel or end-to-end mTLS.

## 12. Timeouts and Deadline Budgets

| Timeout | Meaning | Misconfiguration risk |
|---|---|---|
| Client connect | Connection establishment | Long hangs when server is down |
| Client read | Waiting for response | Client times out before valid processing finishes |
| Proxy upstream | Gateway waiting on backend | Gateway closes before app finishes |
| Server keep-alive/idle | Holding idle connections | Connection exhaustion |
| DB/downstream | Waiting on dependencies | Ties up request threads and pools |
| Graceful shutdown | Waiting on in-flight work | Kills process too early |

Do not set every timeout to the same value. Build a deadline budget across client→proxy→server→DB/downstream leaving headroom to return the response. For payments/uploads, a timeout **does not prove** the server did not commit; use idempotency/reconciliation.

## 13. Request Limits and MTOM Attachments

A SOAP request can be plain XML or `multipart/related`. Independently bound:

- HTTP request body bytes, including real chunked transfers.
- SOAP XML bytes, XML depth/nodes/text lengths.
- MIME part count, per-part bytes, and total attachment bytes.
- MIME headers/`Content-ID` lengths.
- Upload duration/read-idle timeouts.
- Temporary disk quotas and cleanup.
- Concurrent large uploads.

Never assume a single Spring Boot property governs every proxy, servlet connector, and MIME parser. Configure limits at ingress, container/message factory, and application attachment handling. For large files, stream to bounded storage; never copy whole payloads into `byte[]` by default.

Proxies may buffer entire bodies, return 413, or time out slow uploads. Integration tests must send MTOM payloads through the production-style ingress; in-process mocks do not prove ingress behavior. Never log raw SOAP Envelopes/attachments in production, as that leaks credentials/PII and creates heavy log I/O.

## 14. Thread Pools and Outbound Connection Pools

Synchronous endpoints typically occupy an HTTP request thread while JAXB, WS-Security, DB, and outbound SOAP calls execute. If downstream services slow down, the server can saturate even below 100% CPU.

| Metric | Meaning |
|---|---|
| Active/max request threads | Server concurrency |
| Queued/busy connections | Connector pressure |
| DB pool active/pending | Database bottleneck |
| Outbound HTTP pool leased/pending | SOAP client/downstream bottleneck |
| P95/P99 latency | Tail latency |
| Rejections/timeouts | Saturation/backpressure |
| Heap/GC | XML/DOM/JAXB/attachment allocations |

Never raise max threads to mask a slow DB. If the DB pool holds only 30 connections, 500 request threads will simply pile up waiting on the DB. Use bounded concurrency, rate limits, timeouts, and backpressure. Outbound `WebServiceTemplate` uses its own message sender/HTTP client; tuning inbound pools does not configure the outbound SOAP client.

Endpoint beans are typically singletons. Never store current usernames, tenants, request DTOs, or `SoapMessage` in instance fields. Keep request state in local variables; shared dependencies must be thread-safe.

## 15. WSDL/XSD Publication Across Context Paths and Proxies

WSDLs can contain `soap:address`, XSD imports/includes, and locations. Behind a proxy, ensure internal backend URLs like `http://payments:8080/ws` are never published to partners.

Verify canonical public URL/scheme; trusted forwarded headers; dispatcher WSDL location transformation; XSD imports resolving from client networks; management/debug endpoints excluded from public routes; and `soap:address` matching the public endpoint. Keep QNames/XSD/WSDL operations stable across environments and vary only the configured endpoint address. When changing paths, establish a versioning/deprecation plan.

A partner successfully downloading the WSDL does not prove SOAP operations, the database, or WS-Security work. Actuator health `UP` likewise does not prove WSDL publication or SOAP invocation works. Smoke test both.

## 16. Liveness, Readiness, and Graceful Shutdown

**Liveness** indicates the process is alive; **readiness** indicates whether the instance should receive new traffic. Health checks must never trigger side-effecting business operations. Never expose broad actuator diagnostics to the public Internet.

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Configuration depends on Boot version; expose only required endpoints and secure the management port/path.

Target rolling shutdown sequence:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant LB as Load balancer
    participant A as SOAP app
    P->>LB: Mark instance not-ready / drain
    LB-->>A: Stop new traffic
    P->>A: SIGTERM
    A->>A: Stop accepting requests
    A->>A: Finish bounded in-flight work
    A-->>P: Shutdown complete
~~~

Spring Boot supports graceful shutdown on compatible embedded servers. Readiness/draining must align with `timeout-per-shutdown-phase` and the platform grace period. Long-running SOAP uploads need deadlines, durable state, idempotency, and status/reconciliation rather than stretching shutdowns indefinitely.

## 17. Container Images, Orchestration, and Horizontal Scaling

~~~dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/payments-soap-service.jar app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Follow patching policies for base images; `EXPOSE` is metadata only and does not open firewalls/ports. Run non-root where compatible, provision temporary disk quotas, and never assign the entire container memory limit to the JVM heap.

Multiple replicas require externalizing replay/nonce caches, idempotency records, business data, file storage, quota state, and certificates/secrets. If the replay cache lives only in local JVM memory, the same token can hit another replica and bypass replay protection. If idempotency is purely in-memory, restarts can cause duplicate payments.

## 18. External Servlet Containers: Responsibilities and Risks

WARs fit organizations with centralized servlet-container fleets, patching, certificate lifecycles, and monitoring. Clarify who manages JDK/Servlet versions, connectors, TLS, request sizes, thread pools, graceful redeploys, and incident response.

Shared containers risk dependency/classloader conflicts across JAXB, SAAJ, XML Security, and WSS4J. JNDI `DataSource`/transactions may exist only in production. Run integration tests on the exact external container; local embedded tests alone do not prove WAR deployment compatibility.

## 19. Spring Security and Routing

The HTTP filter chain and Spring-WS `EndpointInterceptor` are two distinct layers:

~~~text
SOAP servlet path:  /ws/*
Management path:    /actuator/*
Internal admin:     /admin/* (if present)
~~~

If `UsernameToken` is the primary authentication mechanism, HTTP routes may allow requests to reach the SOAP dispatcher per policy while WSS4J enforces token validation and business authorization. `permitAll()` at the HTTP layer does not make SOAP operations public. Every dispatcher mapping must traverse the right filter/interceptor chain.

Verify HTTP methods, CSRF if browser cookies are used, CORS if browser use cases exist, context paths, and alternate routes. Never disable CSRF application-wide merely to let server-to-server SOAP clients work.

## 20. HTTP/2, Keep-Alive, and SOAP Interoperability

SOAP stacks commonly use HTTP/1.1; HTTP/2 support at the proxy does not require SOAP clients to speak HTTP/2. Check ALPN, TLS, gateway, and client stacks before enabling it.

Keep-alive/idle timeouts must align across client, proxy, and server. Release outbound HTTP connections properly; never let slow client uploads pin threads indefinitely. SOAP requests may use `Content-Length` or chunked transfer; enforce limits on actual stream bytes rather than trusting the `Content-Length` header alone. For MTOM multipart, test actual wire framing.

| HTTP result | Client behavior |
|---|---|
| 200 + SOAP response | Parse and verify QName/contract |
| 500 + SOAP Fault | Parse Fault per SOAP version |
| 401/403 | Transport authentication/authorization |
| 413 | Body too large; may contain no SOAP Envelope |
| 502/503/504 | Proxy/upstream failure; retry with idempotency |
| 400 | HTTP/parser/framing/content-type error |
| Connection timeout/reset | Outcome may be unknown; reconcile side effects |

Never assume every HTTP 500 is a SOAP Fault; proxies can return HTML. Inspect `Content-Type` and the SOAP Envelope before classifying.

## 21. Observability and Secret Management

Metadata-only log format example:

~~~text
event=soap_request_completed
service=payments-soap
operation=SubmitPayment
soapVersion=1.1
transport=https
result=SUCCESS
httpStatus=200
requestBytes=1840
responseBytes=920
durationMs=84
partnerId=partner-a
correlationId=corr-7f13
~~~

Never log raw SOAP Bodies, `PasswordText`, `UsernameToken`, private certificate material, XML Signature secrets/tokens, or PDFs. Metrics should cover request status, SOAP Fault categories, connector busy threads, connections/queues, attachment bytes/counts, WS-Security failures, DB/outbound pools, P95/P99 latency, heap/GC, readiness transitions, and shutdown duration.

Never use `requestId`/`accountId` as high-cardinality metric tags. Use normalized operation/route/partner tier; keep correlation details in access-controlled logs/audits.

Secrets (keystore/truststore passwords, WS-Security callbacks, DB passwords) must be injected from platform Secrets/Vault/KMS or protected file mounts. Clarify read permissions, rotation/reloading, auditing, dev/stage/prod separation, and diagnostic redaction. Never commit credentials into YAML or container images.

## 22. Testing Embedded Servers from Unit to Wire

| Test | What it proves |
|---|---|
| Endpoint/service unit test | Business behavior |
| `MockWebServiceClient` | Spring-WS server endpoints/interceptors in a mock context |
| `MockWebServiceServer` | Outbound `WebServiceTemplate` |
| `@SpringBootTest(RANDOM_PORT)` | Boot context and embedded HTTP routing |
| HTTP integration | Actual status codes, headers, `Content-Type`, POST, and SOAP envelopes |
| TLS integration | Certificates, hostnames, mTLS |
| Proxy integration | Public URLs, forwarded headers, limits/timeouts |
| Load/concurrency | Thread/DB pools, latency, resource budgets |
| Shutdown test | Readiness, draining, in-flight requests |

Random-port test skeleton:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.LocalServerPort;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class SoapHttpIntegrationTest {
    @LocalServerPort
    int port;

    @Test
    void soapEndpointIsReachable() {
        String endpoint = "http://localhost:" + port + "/ws/payments";
        // Send a synthetic SOAP Envelope with valid Content-Type/SOAPAction.
        // Assert response QName/status and no unexpected Fault.
    }
}
~~~

This is a skeleton; the endpoint URL must match your actual context path + servlet path. Test `GET` WSDL and verify definitions/bindings/operations/imports/public `soap:address`. Separately test SOAP POST, HTTP 500 Faults, SOAP 1.1/1.2, WS-Security, and MIME/MTOM. Never just `GET` the root path and conclude the SOAP service works.

## 23. Deployment and Rollback Workflow

1. Build immutable artifact/image tied to commit/version.
2. Verify dependency tree and Java/Servlet/JAXB/SAAJ/WSS4J compatibility.
3. Run unit, contract, security, HTTP, and TLS tests.
4. Verify public WSDL/XSD locations and `soap:address`.
5. Deploy canary and probe liveness/readiness.
6. Send a side-effect-free synthetic SOAP request or test transaction.
7. Watch connectors, DB/outbound pools, Fault rates, and latency.
8. Gradually shift traffic through the load balancer.
9. Drain old instances and await in-flight requests within the shutdown budget.
10. Verify attachment temporary files are cleaned up and no duplicate transactions occurred.

Rollback is not simply running an old image. If a new release changed WSDL/XSD, signed SOAP policies, or endpoint paths, clients may already have updated generated code, certificates, or configs. Account for contract versions, DB compatibility, idempotency records, partner rollouts, and address migrations.

## 24. Choosing a Deployment Environment: Decision Matrix

| Condition | Typically fitting option | Reason |
|---|---|---|
| Standalone microservice/container | Embedded JAR behind ingress | Self-contained artifact, per-service rollout |
| Standardized app-server fleet | WAR/external | Centralized connector/runtime management |
| Needs shared WAF, public TLS, rate limits | Embedded behind proxy | Centralized edge policies |
| Needs mTLS down to the process | Embedded TLS or mTLS proxy→backend | Accurate trust boundary |
| Uses legacy JNDI/shared resources | WAR/external | Leverages platform-managed resources |
| Large MTOM files | Either can work | Streaming/limits/tests decide |
| Multiple contract families | Intentional multiple dispatchers | Separates routing/security |

The decision must clarify who owns patching, TLS, scaling, routing, limits, WSDL publication, restarts, and incident response — never choose by container name alone.

## 25. Common Troubleshooting

| Symptom | Likely cause | Where to check |
|---|---|---|
| App starts, `/ws` returns 404 | Wrong/missing servlet mapping | Boot auto-config vs. custom bean |
| Two servlets on same path | Auto-config + manual registration | Pick one strategy |
| WSDL address exposes internal hostname | Misconfigured forwarded headers/transform | Trusted proxy/public URL |
| Endpoint not found | Mismatched QName/namespace | `PayloadRoot` and XSD |
| SOAP 1.2 unsupported media type | Server bound to SOAP 1.1 | Envelope namespace/`Content-Type`/binding |
| HTTP 413 before endpoint | Proxy/connector limit | Check every layer |
| MTOM upload OOM | Buffering/`byte[]`/raw logging | Streaming/storage quotas |
| Thread saturation | Slow DB/downstream | Bounded pools/backpressure |
| Direct TLS works, proxy fails | Termination/forwarding/trust issue | Proxy→backend TLS and host |
| Shutdown breaks requests | Mismatched readiness/drain/timeouts | Graceful shutdown sequence |
| Client WSDL imports fail | Relative paths/rewrites | Resolve locations via public route |
| HTTP 500 returns HTML | Gateway error page | `Content-Type`/Envelope |
| Duplicate request after timeout | Non-atomic idempotency | `requestId` + reconciliation |
| WAR fails while JAR passes | Classloader/dependency/JNDI issue | Test on external container |
| Health UP yet SOAP fails | Health probe too shallow | SOAP contract smoke test |

## 26. Practice Lab: Packaging a SOAP Service as an Executable JAR

**Context:** A documents service exposes `/ws/documents` and `/ws/partners`, using contract-first JAXB, WS-Security `UsernameToken`, XML Signature, and MTOM for large files. The platform deploys container images behind an HTTPS ingress; the embedded server listens only on the internal network.

### Tasks

1. Choose a Boot BOM/Java/Jakarta baseline compatible with Spring-WS/WSS4J.
2. Pick an embedded container supported by the BOM/platform.
3. Choose either auto-config or a custom dispatcher — never register both.
4. Configure servlet paths, endpoint URLs, and WSDL/XSD publication.
5. Verify public `soap:address` behind ingress.
6. Set HTTP/MIME limits, timeouts, and pools.
7. Choose TLS termination at ingress or end-to-end/mTLS.
8. Trust forwarded headers only from controlled ingress.
9. Lock down actuator/management network access.
10. Define readiness, liveness, graceful shutdown, and draining.
11. Manage keystores/truststores via secrets.
12. Use a durable replay cache and idempotency across replicas.
13. Build a non-root container image with resource limits.
14. Test SOAP 1.1/1.2, Faults, WSDL, WS-Security, and MTOM.
15. Test through ingress with HTTP 413/502/504 scenarios.
16. Load test uploads, concurrency, and shutdowns.
17. Canary deploy, observe metrics, and plan rollback by contract version.
18. Write runbooks for certificate rotation and endpoint path migration.

### Self-Check Questions

1. How does an embedded server differ from `MessageDispatcherServlet`?
2. What problems can two servlets registered on the same path cause?
3. Why does `GET` WSDL not prove SOAP `POST` works?
4. Why do forwarded headers require trusting the proxy?
5. Does TLS termination at the proxy mean the backend authenticated the partner certificate?
6. Does HTTP 413 always produce a SOAP Fault?
7. Why can raising max threads overload the database?
8. Does the inbound server pool automatically configure outbound `WebServiceTemplate`?
9. How does an incorrect WSDL public address affect clients?
10. How does liveness differ from readiness?
11. Which shutdown step must draining precede?
12. At which layers does an MTOM upload need quotas?
13. Why does an embedded JAR still need a `NetworkPolicy`?
14. What classloader conflicts can a WAR encounter?
15. Does health `UP` prove WS-Security works?
16. Does a timeout after `SubmitPayment` prove it did not commit?
17. What must be checked when a SOAP 1.2 client calls a SOAP 1.1 endpoint?
18. Why should raw SOAP Envelopes never be logged in production?

### Reference Answers

| Question | Answer |
|---|---|
| 1 | The embedded server handles HTTP/Servlets; the dispatcher routes SOAP inside Spring-WS. |
| 2 | Duplicate/ambiguous registration and unclear endpoint paths. |
| 3 | The WSDL route checks metadata only, not runtime `POST` or security. |
| 4 | Callers can spoof headers unless the proxy strips/rewrites them. |
| 5 | No; TLS at the proxy authenticates the proxy's peer. |
| 6 | No; requests may be rejected before SOAP parsing. |
| 7 | More concurrent requests wait on DB connections, inflating queues and memory. |
| 8 | No; the outbound message sender maintains its own pool. |
| 9 | Clients call private hosts/wrong URLs or fail to resolve WSDLs. |
| 10 | Liveness checks whether the process is alive; readiness checks whether it can accept traffic. |
| 11 | Mark not-ready/drain before stopping the connector. |
| 12 | Ingress, connector, MIME parser, attachment storage, and application quotas. |
| 13 | Allows only required dependencies/ingress and blocks port bypass. |
| 14 | JAXB/SAAJ/XML Security/WSS4J version conflicts and JNDI assumptions. |
| 15 | No; probes typically bypass SOAP endpoints and security interceptors. |
| 16 | No; the response may be lost after commit. Use idempotency/reconciliation. |
| 17 | Envelope namespace, `Content-Type`, WSDL binding, and message factory. |
| 18 | Exposes credentials/PII/binaries and spikes log I/O and storage. |

## 27. Pre-Selection Environment Checklist

- [ ] Decided between JAR, WAR, or embedded server behind a proxy.
- [ ] Boot/Framework/Spring-WS/JAXB/SAAJ/WSS4J/Servlet APIs are compatible.
- [ ] Single dispatcher registration strategy per path.
- [ ] Endpoints, context path, WSDL/XSD imports, and public `soap:address` tested.
- [ ] Container selected via BOM/support/integration tests.
- [ ] HTTP methods, `Content-Type`, `SOAPAction`, and SOAP versions accurate.
- [ ] TLS/mTLS, hostname validation, truststores, and proxy trust boundaries clear.
- [ ] Forwarded headers trusted only from controlled proxies.
- [ ] Body/MIME/XML depth/timeouts/temp storage bounded.
- [ ] Inbound, outbound SOAP client, and DB pools tuned independently.
- [ ] Thread counts never increased without measuring downstream capacity.
- [ ] HTTP filters and WSS4J interceptors protect all SOAP paths.
- [ ] WSDL publication isolated from management/debug routes.
- [ ] Liveness/readiness probes cause no business side effects.
- [ ] Graceful shutdown/drain aligned with platform grace periods.
- [ ] Non-root image, patched base image, and right-sized JVM memory budget.
- [ ] Secrets/certificates injected and rotated with auditing.
- [ ] Replay cache/idempotency consistent across replicas.
- [ ] Logs/metrics metadata-only, with no raw SOAP/tokens/attachments.
- [ ] Unit, mock, random-port HTTP, TLS, proxy, and load tests in place.
- [ ] Rollback, contract versioning, and deployment runbooks tested.

## 28. Summary

An embedded HTTP server lets a SOAP service be packaged and operated as an independent application: an executable JAR starts the servlet container, the server handles HTTP, and `MessageDispatcherServlet` dispatches SOAP into Spring-WS endpoints and interceptors. This fits many microservices and container platforms well. **WARs on external servlet containers** still fit organizations managing app servers centrally; **embedded servers behind reverse proxies** fit setups needing centralized routing, public TLS, WAF, rate limits, and edge governance.

Never pick based on Tomcat/Jetty names or isolated benchmarks. Decide who owns lifecycle, patching, connectors/TLS, WSDL publication, scaling, and incident response. Verify the entire SOAP path: **endpoint mapping, SOAP 1.1/1.2 `Content-Type`, public WSDL/XSD URLs, `UsernameToken`/Signature validation, MIME/MTOM limits, SOAP Faults, and retry semantics**. A reverse proxy does not replace XML/WS-Security; a health probe does not replace a SOAP smoke test; a timeout does not prove a transaction never committed.

A stable production environment combines a **supported container**, **one clear servlet registration strategy**, **accurate TLS/trust boundaries**, **request/thread/connection limits**, **graceful shutdown/readiness**, **shared idempotency/replay state across replicas**, and **integration tests running through the actual ingress**. When responsibilities across the application, servlet container, proxy, and platform are clearly divided, a Spring Web Services service can deploy independently while preserving its SOAP contract and consistent operational security.
