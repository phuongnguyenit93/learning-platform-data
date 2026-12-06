# Deploying Behind a Reverse Proxy and Diagnosing a Connection or Contract Error

In enterprise SOAP projects, getting an endpoint to return valid XML directly on a developer's laptop is only the first step. Once a Spring Web Services (Spring-WS) application sits behind Nginx, an API Gateway, or a load balancer, clients traverse DNS, TLS, reverse proxies, servlets, operation routing, JAXB, and interceptors. A single mismatch in path, scheme, headers, or namespace can prevent clients from calling the service even though business code has not changed.

This lab belongs to the **Integrated Practice** chapter of the **SPRING_WEB_SERVICES** module: developing *contract-first* SOAP services with XSD/WSDL, JAXB, endpoints, and SOAP clients, while applying SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. We deploy an order status lookup service behind a reverse proxy, inspect the WSDL externally, and then **reproduce and diagnose a contract error caused by a wrong SOAP Body namespace**. The final sections provide a systematic workflow for separating connection failures from contract errors in real environments.

> Domain names like `soap.example.test`, `orders.xsd`, order numbers, and certificates in this lesson are illustrative data. Only execute commands, target endpoints, and use certificates belonging to authorized test environments. Examples use Jakarta-based Spring Boot/Spring-WS; when working on another project, verify dependencies and APIs against your actual version.

## 1. Problem Statement, Architecture, and Acceptance Criteria

**Context:** An internal system exposes the `GetOrderStatus` operation. Enterprise clients send SOAP 1.1 requests to `https://soap.example.test/ws/`. Nginx terminates HTTPS and forwards HTTP to the Spring-WS application on `127.0.0.1:8080`. The WSDL must advertise the public HTTPS address so clients generated from the WSDL connect back accurately.

```mermaid
flowchart LR
    C["SOAP client<br/>JAXB / WebServiceTemplate"] -->|"HTTPS :443<br/>SOAP 1.1"| P["Reverse proxy<br/>Nginx"]
    P -->|"HTTP :8080<br/>/ws/"| S["MessageDispatcherServlet"]
    S --> F["SOAP message factory<br/>+ interceptor"]
    F --> E["GetOrderStatus endpoint"]
    E --> X["JAXB + XSD contract"]
    P -. "GET /ws/orders.wsdl" .-> W["Public WSDL"]
```

**Critical path:** the client uses DNS and TLS to reach the reverse proxy; the proxy routes the request to the servlet; the message factory parses the SOAP Envelope; interceptors enforce configured checks; Spring-WS locates the endpoint by the QName of the SOAP Body's root element; JAXB binds the payload to Java objects; and the endpoint processes and returns the response. WSDL/XSD governs valid payload structure.

**Acceptance criteria:**

| ID | Acceptance Condition | Evidence to Collect |
|---|---|---|
| AC-01 | Access WSDL via public domain and valid certificate | HTTPS GET returns WSDL; `soap:address` points to `https://soap.example.test/ws/` |
| AC-02 | Contract-valid SOAP 1.1 request passes through reverse proxy | HTTP response contains SOAP Body with `GetOrderStatusResponse` and valid namespace |
| AC-03 | Contract remains unchanged behind the proxy | XSD, operation, QName, WSDL binding, and SOAPAction/action match baseline |
| AC-04 | Wrong-namespace request reproduced and root cause identified | Bad request fails; logs identify sent QName; reconciled against WSDL/XSD |
| AC-05 | Fixing the request per contract resolves the error | Re-test succeeds over the exact same URL, proxy, and runtime config |
| AC-06 | TLS, transport, and SOAP Fault test plan verified safely | Redacted logs/traces, negative tests, and documented configuration limits |

## 2. Environment Setup and Separation of Responsibilities

This deployment pattern requires a Java/Spring Boot application with Spring-WS and JAXB, Nginx acting as a reverse proxy, and a client using `curl` or `WebServiceTemplate`. Keep component versions aligned:

- Spring Boot, Spring Framework, and Spring-WS from a single compatible release train using the platform's Web Services starter.
- Compatible JAXB API and runtime (the Java snippets use `jakarta.xml.bind.annotation`).
- Dynamic WSDL 1.1 support via `DefaultWsdl11Definition`, plus the WSDL4J dependency if required by your dependency set.
- Nginx configured with a TLS certificate and private key; on an isolated lab network, use a test CA trusted by the client.
- HTTP port 8080 bound exclusively to loopback/private network; only the reverse proxy is allowed to reach it.
- Domain `soap.example.test` pointed to the proxy's IP in the lab environment. Configure hosts/DNS, network routing, and truststores properly before testing.

**Role separation:**

| Component | Responsibility | Live Verification |
|---|---|---|
| Nginx | TLS, hostname, proxy path, headers, timeouts, body size | Access/error logs and HTTP requests to upstream |
| Spring servlet | Receives `/ws/*` requests and serves WSDL | Servlet mapping, `orders.wsdl` |
| Spring-WS | Parses Envelope, selects operation, applies interceptors/Fault resolvers | SOAP Body QName, SOAP Fault, endpoint mapping |
| JAXB/XSD | Java/XML binding per contract | XML payload valid against schema |
| Client | URL, SOAP version, SOAPAction, certificates, timeouts | Raw request/response and client exceptions |

In production topologies, TLS termination may happen at a load balancer in front of Nginx rather than directly at Nginx as in this lab. Adjust paths and forwarded-header trust settings according to the **trusted proxy closest to the application**; never copy example header values blindly.

## 3. Defining the XSD Contract Before Writing the Endpoint

Create the illustrative schema at `src/main/resources/orders.xsd` in the lab application:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

  <xs:element name="GetOrderStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

The contract locks three invariants that must not change arbitrarily: the request QName is `{urn:example:orders:v1}GetOrderStatusRequest`; the response QName is `{urn:example:orders:v1}GetOrderStatusResponse`; and child elements `orderId` and `status` belong to the same namespace due to `elementFormDefault="qualified"`.

XML prefixes like `ord` or `m` are only aliases. When checking endpoint mappings and schema validation, compare **namespace URI + local name (QName)** rather than string prefixes.

In real contract-first projects, Java classes are typically generated from the XSD using JAXB tooling matching the project's Java/Jakarta version. To make the mapping between QNames and classes crystal clear for learners, the next section shows hand-written classes. Never maintain duplicate generated and hand-written classes with the same names in production applications.

## 4. Declaring the Servlet, WSDL, and Spring-WS Endpoint

### 4.1. Dynamic WSDL Configuration

Example using Jakarta-based Spring Boot and Spring-WS. Under `src/main/java/example/soap/`, create the configuration class:

```java
package example.soap;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
public class WsConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> messageDispatcherServlet(
            ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(new ClassPathResource("orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition = new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setLocationUri("/ws/");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
```

The `orders` bean name exposes the WSDL at `/ws/orders.wsdl` when the servlet mapping and application are configured as shown. `DefaultWsdl11Definition` derives operations from XSD elements ending in `Request`/`Response`. In production systems, inspect the emitted WSDL to ensure operation names, SOAP bindings, and actions match the approved contract. If your organization mandates a static WSDL, prefer publishing that exact WSDL rather than generating a different binding at runtime.

`setTransformWsdlLocations(true)` allows Spring-WS to rewrite the WSDL's location address based on the request seen by the servlet. However, **for that location to advertise the public HTTPS scheme and host**, the application still must receive and honor proper forwarded headers from a trusted reverse proxy.

### 4.2. JAXB Classes for Request and Response

Place each public class in its matching Java file. For the request:

```java
package example.soap.contract;

import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;

@XmlRootElement(
    name = "GetOrderStatusRequest",
    namespace = "urn:example:orders:v1")
@XmlAccessorType(XmlAccessType.FIELD)
public class GetOrderStatusRequest {

    @XmlElement(namespace = "urn:example:orders:v1", required = true)
    private String orderId;

    public GetOrderStatusRequest() {}

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }
}
```

For the response:

```java
package example.soap.contract;

import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;

@XmlRootElement(
    name = "GetOrderStatusResponse",
    namespace = "urn:example:orders:v1")
@XmlAccessorType(XmlAccessType.FIELD)
public class GetOrderStatusResponse {

    @XmlElement(namespace = "urn:example:orders:v1", required = true)
    private String orderId;

    @XmlElement(namespace = "urn:example:orders:v1", required = true)
    private String status;

    public GetOrderStatusResponse() {}

    public String getOrderId() { return orderId; }
    public void setOrderId(String orderId) { this.orderId = orderId; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

These annotations lock the QNames to match the XSD. In production, add an independent schema validation step to catch missing required fields, invalid types, and subtle payload drift. JAXB annotations do not fully replace XSD validation.

### 4.3. Sample Status Endpoint

```java
package example.soap;

import example.soap.contract.GetOrderStatusRequest;
import example.soap.contract.GetOrderStatusResponse;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderStatusRequest")
    @ResponsePayload
    public GetOrderStatusResponse getOrderStatus(
            @RequestPayload GetOrderStatusRequest request) {
        GetOrderStatusResponse response = new GetOrderStatusResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus("PROCESSING");
        return response;
    }
}
```

In this example, `PROCESSING` is a fixed status used to test the transport path. In real integrations, the endpoint invokes an application service and handles business errors; never add database queries or authentication shortcuts directly in the transport layer just to work around a reverse proxy issue.

Place the entry-point class in the base package so Spring scans both configuration and endpoint:

```java
package example.soap;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SoapApplication {
    public static void main(String[] args) {
        SpringApplication.run(SoapApplication.class, args);
    }
}
```

### 4.4. Spring Boot Configuration Behind a Proxy

Illustrative `src/main/resources/application.yml`:

```yaml
server:
  port: 8080
  address: 127.0.0.1
  forward-headers-strategy: framework

logging:
  level:
    org.springframework.ws: INFO
```

`server.forward-headers-strategy: framework` is the option in Spring Boot versions supporting this property: it lets the framework interpret forwarding headers through its built-in mechanism. In non-Boot applications or different versions, verify how `ForwardedHeaderFilter` or native server forwarding is registered. Never inadvertently register two mechanisms processing the same headers.

Even more important than the property is the **trust boundary**: the application must accept requests only from organization-controlled proxies, and the proxy must overwrite or strip forwarded headers supplied by external Internet clients. If an application trusts spoofed headers, WSDL URLs, redirects, or audit trails can be manipulated via caller-supplied hostnames.

## 5. Configuring Nginx: Preserving Paths and Public HTTPS

Example Nginx configuration terminating TLS with a certificate for `soap.example.test`. Both public and upstream paths use the `/ws` prefix to avoid path-rewriting ambiguity:

```nginx
server {
    listen 443 ssl;
    server_name soap.example.test;

    ssl_certificate     /etc/nginx/tls/soap.example.test.crt;
    ssl_certificate_key /etc/nginx/tls/soap.example.test.key;

    client_max_body_size 10m;

    location /ws {
        proxy_pass http://127.0.0.1:8080;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Request-ID $request_id;

        # Strip Forwarded headers from untrusted sources.
        proxy_set_header Forwarded "";

        proxy_connect_timeout 5s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

Things to understand before applying this:

1. **No trailing `/` in `proxy_pass http://127.0.0.1:8080`**: with this syntax, Nginx forwards the original request URI without replacing the matched `location` prefix. Thus `GET /ws/orders.wsdl` arrives upstream as `/ws/orders.wsdl`. Adding a trailing slash or altering prefixes requires re-evaluating Nginx's URI rewrite rules.
2. `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Forwarded-Port` help the application reconstruct the public address. The example uses `$scheme` because Nginx terminates HTTPS directly; configuration differs when TLS terminates at an upstream load balancer.
3. The proxy should enforce upload size and timeout limits matched to real payloads. For large MTOM attachments, evaluate size, buffering, and transfer duration rather than raising limits blindly.
4. `X-Forwarded-For` here records the direct client IP seen by Nginx. With multiple trusted proxy hops, configure IP propagation per your topology; never trust caller-supplied IP lists as authoritative.
5. `/ws` is a service-specific prefix here. In multi-application gateways, write tight location matches and access control rules so out-of-scope URLs are never accidentally proxied.
6. Nginx must actually be able to reach `127.0.0.1:8080` on the same host or network namespace. When running Nginx and the Java app in separate containers, `127.0.0.1` inside the Nginx container is **not** the Java container; use the service name and internal network instead.

After editing configuration, validate and reload Nginx using your environment's workflow, such as running `nginx -t` before reloading. Avoid full platform restarts when safe configuration reloads are available.

## 6. Verifying from the Outside In

### 6.1. Checking the WSDL from the Public URL

First call directly from a client machine traversing real DNS, TLS, and the reverse proxy:

```bash
curl -i --connect-timeout 5 --max-time 20 \
  https://soap.example.test/ws/orders.wsdl
```

If the certificate comes from a private lab CA, pass `--cacert /path/to/trusted-lab-ca.pem` on the client; never disable TLS verification. Inspect the HTTP status, `Content-Type`, WSDL XML, and `soap:address location="..."`.

An **expected** WSDL fragment (excerpt) looks like:

```xml
<wsdl:service name="OrdersPortService">
  <wsdl:port name="OrdersPortSoap11" binding="tns:OrdersPortSoap11">
    <soap:address location="https://soap.example.test/ws/"/>
  </wsdl:port>
</wsdl:service>
```

Actual service, port, and binding names depend on the WSDL definition and framework; do not hardcode this illustrative snippet as a brittle string assertion. The essential requirement is that the public SOAP address points to an **HTTPS scheme, host, and path reachable by clients**. If `http://127.0.0.1:8080/ws/` or an internal hostname appears, inspect forwarded headers, Spring Boot header-forwarding settings, and `setTransformWsdlLocations(true)`.

Also verify that WSDL schema imports/XSDs are served at client-reachable URLs. A WSDL that loads while pointing `schemaLocation` at an internal-only address will still break client code generation.

### 6.2. Sending a Contract-Valid SOAP 1.1 Request

Save the following locally as `request-ok.xml` in the lab environment:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:GetOrderStatusRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

Invoke the public endpoint through the reverse proxy:

```bash
curl -i --connect-timeout 5 --max-time 20 \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: ""' \
  -H 'X-Request-ID: lab-orders-001' \
  --data-binary @request-ok.xml \
  https://soap.example.test/ws/
```

`SOAPAction: ""` is used for this minimal example. In production integrations, take the action from the **WSDL binding and partner agreement** rather than assuming every operation accepts an empty action. In SOAP 1.2, the Envelope and `Content-Type` differ (typically `application/soap+xml`); never switch versions by tweaking a single header in isolation.

A successful response contains the matching SOAP Body, for example:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:GetOrderStatusResponse>
      <ord:orderId>ORD-1001</ord:orderId>
      <ord:status>PROCESSING</ord:status>
    </ord:GetOrderStatusResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

This is semantically illustrative; prefixes, namespace declaration order, and XML formatting may vary. Verify HTTP status, QNames, and XML contents against the XSD. If the endpoint enforces WS-Security, test requests must carry the required signature/token headers; a plain XML request will intentionally be rejected.

### 6.3. Probing Upstream Directly to Isolate the Proxy

When isolating an issue with authorized access to the application host/container, probe internally from the host itself:

```bash
curl -i --connect-timeout 3 --max-time 10 \
  http://127.0.0.1:8080/ws/orders.wsdl
```

Compare the same resource across both paths:

| Public Result | Upstream Result | Investigation Lead |
|---|---|---|
| Connection/TLS failure | Upstream OK | DNS, firewall, certificate, proxy TLS listener |
| HTTP 502/504 | Upstream OK from proxy host | Upstream address/port, container network, proxy timeout, ACL |
| HTTP 404 | Upstream 200 | Proxy URI rewrite, servlet prefix, gateway routing |
| HTTP 200 yet WSDL shows internal URL | Upstream shows internal URL | Forwarded headers and WSDL location transformation |
| Identical SOAP error | Identical SOAP error | Contract, JAXB, endpoint, interceptor, or business logic |
| Public succeeds yet specific client fails | Upstream succeeds | Client request, SOAPAction, auth/certs, SOAP version, or policy |

Probing internal HTTP upstream is solely for fault isolation. **Never** switch enterprise clients to an internal HTTP URL to bypass TLS or security policies.

## 7. Hands-On Failure Case: WSDL Loads Yet Operation Is Not Found

This is the **contract error** diagnosed throughout this lab. Assumed post-deployment symptoms:

- `GET https://soap.example.test/ws/orders.wsdl` succeeds, publishing the public HTTPS address.
- `request-ok.xml` from section 6 traverses the proxy and returns a normal response.
- An older SOAP client sends a different request and fails. Depending on Spring-WS version, endpoint mapping, and exception resolvers, the client may observe an HTTP error, a SOAP Fault, or a client-library error; **do not treat a single fixed HTTP status code as the sole signature**.

### 7.1. Reproducing with a Wrong-Namespace Request

Create `request-bad.xml`. Keep the entire body identical except change the namespace URI from `v1` to `v2`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v2">
  <soapenv:Body>
    <ord:GetOrderStatusRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

Use **the exact same endpoint, TLS, and proxy**, changing only the payload:

```bash
curl -i --connect-timeout 5 --max-time 20 \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: ""' \
  -H 'X-Request-ID: lab-orders-002' \
  --data-binary @request-bad.xml \
  https://soap.example.test/ws/
```

Compare the two QNames:

| Source | QName of First Element in SOAP Body |
|---|---|
| XSD contract and `@PayloadRoot` | `{urn:example:orders:v1}GetOrderStatusRequest` |
| Failing request | `{urn:example:orders:v2}GetOrderStatusRequest` |

These two QNames are **distinct** even though both share local name `GetOrderStatusRequest`. Spring-WS matches `@PayloadRoot` by namespace plus localPart; an endpoint registered for `v1` does not match a `v2` request.

### 7.2. Gathering Evidence and Isolating the Cause

1. **Document the working path:** the public WSDL succeeds, and the valid request through the public URL succeeds. This demonstrates DNS, TLS, the proxy, and the servlet **can** deliver valid requests along this path (though it does not rule out transport failures under all load conditions).
2. **Compare the actual request:** record HTTP status, `Content-Type`, and a redacted SOAP Envelope/Body. Read the QName of the Body's first element rather than looking only at Java method names or `SOAPAction`.
3. **Check XSD/WSDL:** open the published contract; verify `targetNamespace` is `urn:example:orders:v1` and the WSDL binding matches the request's SOAP version.
4. **Check the endpoint:** verify `@PayloadRoot(namespace=..., localPart=...)` uses `v1`, the endpoint class is scanned into the Spring application context, and no interceptor blocked the request before mapping.
5. **Inspect logs safely:** if needed, increase Spring-WS routing log verbosity in a test environment. Logs typically show no endpoint mapping found for the QName (exact wording varies by version). Never enable full SOAP Body or credential/token/signature logging in production.
6. **Change one variable:** switch the namespace back to `v1` while keeping the public URL, SOAP version, headers, and certificates unchanged to confirm cause and effect.

Example of an **illustrative** investigation note (not a real log):

```text
Request ID: lab-orders-002
Public WSDL: 200 OK, address uses https://soap.example.test/ws/
TLS + proxy route: request reaches Spring-WS
Expected payload root: {urn:example:orders:v1}GetOrderStatusRequest
Observed payload root: {urn:example:orders:v2}GetOrderStatusRequest
Diagnosis: no matching @PayloadRoot mapping for observed QName
Action: restore client's QName to contract v1, regenerate client if needed
```

### 7.3. Fixing the Root Cause Without Breaking the Contract

Change the namespace in the JAXB payload/client back to `urn:example:orders:v1`. If the wrong request came from Java code generated against an outdated WSDL or wrong environment, update the **client's WSDL/XSD source** and regenerate classes; check namespace annotations and package bindings. Never flip `@PayloadRoot` to `v2` merely to accommodate a misconfigured client when the official contract remains `v1`.

If business requirements genuinely call for migrating to contract `v2`, treat it as a public interface change: design versioning, notify partners, publish a new WSDL/XSD, and test both client groups per your transition policy. A reverse proxy can route by URL version, but cannot make two incompatible XML QNames match.

### 7.4. Verifying the Fix

Re-run both tests over the **public HTTPS URL**:

- The valid `v1` request returns the expected SOAP response with no endpoint-mapping errors.
- The `v2` request remains properly rejected per the contract in the test environment (negative test), confirming the system does not silently accept out-of-contract payloads.
- The public WSDL continues advertising the right host/path; other endpoints and WS-Security policies remain unaffected.
- Record results alongside the request ID, environment, application build, contract version, timestamp, and sign-off if required by deployment procedures.

**Incident conclusion:** the request traversed the proxy cleanly yet failed to match the QName Spring-WS uses for operation routing. This is a **SOAP contract error**, not a reason to alter upstream routing or disable TLS.

## 8. Quick Diagnostic Flowchart: Connection Error or Contract Error?

```mermaid
flowchart TD
    A["SOAP client reports failure"] --> B{"Can GET public WSDL<br/>over HTTPS?"}
    B -- "No" --> C["Check DNS, TLS,<br/>proxy routing, upstream"]
    B -- "Yes" --> D{"Does contract-valid request<br/>succeed over public URL?"}
    D -- "Yes" --> E["Diff failing request vs. valid sample:<br/>QName, SOAP version, action, auth"]
    D -- "No" --> F{"Does request reach<br/>Spring-WS?"}
    F -- "No" --> G["Check proxy access/error logs,<br/>path, ACL, body/timeouts"]
    F -- "Yes" --> H["Check SOAP Envelope,<br/>interceptors, JAXB, endpoint mapping"]
    E --> I["Fix root cause and run<br/>positive + negative tests"]
    H --> I
    G --> I
    C --> I
```

Common diagnostic clues:

| Observation | Check First | Avoid Jumping To |
|---|---|---|
| `curl: (6) Could not resolve host` | DNS/hosts and public domain name | Not a SOAP Fault |
| TLS certificate verify failed | CA chain, hostname/SNI, expiration, truststore | Never "fix" by disabling TLS verification |
| HTTP 502 | Upstream IP/port, container network, backend process, proxy logs | Insufficient evidence of an XSD error |
| HTTP 504 | Timeouts or slow upstream; queuing/network | Not every 504 means the backend crashed |
| HTTP 404 on public WSDL | Nginx location, URI rewrite, servlet mapping | Do not infer an invalid XSD |
| WSDL 200 yet `soap:address` shows HTTP/internal host | Forwarded headers and `transformWsdlLocations` | Do not change the SOAP namespace |
| HTTP 415 | SOAP `Content-Type`/1.1-vs-1.2, gateway media filter | May be blocked before reaching the endpoint |
| No `@PayloadRoot` found | Request QName, endpoint scanning, contract namespace | Do not tweak proxy if payloads reach the app |
| HTTP 500 with SOAP Fault | Fault code/reason/detail, exception resolver, business logic | Not identical to a connection failure |
| HTTP 401/403 | Gateway auth, HTTP auth, WS-Security policy | Identify which layer rejected the call |
| HTTP 413 | Proxy/servlet body size cap | Payload may still be 100% XSD-valid |

When troubleshooting across the network, walk the layers in order: **DNS → TCP → TLS → HTTP reverse proxy → servlet → SOAP Envelope → WS-Security → JAXB/XSD → endpoint**. Isolating layer by layer lets you pick the right tool: DNS/certificate/network probes, Nginx logs, application traces, or schema validation.

## 9. Verifying a Spring-WS SOAP Client from the Integration Side

Beyond `curl`, many systems call SOAP via `WebServiceTemplate` with JAXB:

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

// Sketch using the JAXB classes from section 4:
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setClassesToBeBound(
        example.soap.contract.GetOrderStatusRequest.class,
        example.soap.contract.GetOrderStatusResponse.class);
marshaller.afterPropertiesSet();

SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
factory.afterPropertiesSet();

WebServiceTemplate template = new WebServiceTemplate(factory);
template.setMarshaller(marshaller);
template.setUnmarshaller(marshaller);

var request = new example.soap.contract.GetOrderStatusRequest();
request.setOrderId("ORD-1001");

Object result = template.marshalSendAndReceive(
        "https://soap.example.test/ws/", request);
```

This illustrates the JAXB → SOAP factory → client pipeline; production calls must configure a sender, TLS truststore/mTLS, timeouts, `SOAPAction`, and appropriate interceptors. Normally you pass a `SoapActionCallback` when bindings require a non-empty action; never assume the `curl` example covers every partner requirement.

To avoid misdiagnosing failures, compare the **raw XML emitted by `WebServiceTemplate`** against the working `curl` request, checking the SOAP Body namespace and SOAP version in particular. Use Spring-WS mocks to verify client-side XML structure, then run integration tests through the proxy to validate real networking; mocks do not test TLS, timeouts, or Nginx routing.

## 10. TLS, Certificates, WS-Security, and XML Security in Production

This lab focuses on requests and contracts, yet an enterprise integration is not production-ready on HTTP 200 alone:

- **HTTPS and mTLS:** distinguish server certificates (client verifies server) from client certificates (proxy/server verifies client in mTLS). If TLS terminates at Nginx, explicitly design how verified identity forwards to the app; never treat a caller-supplied header as proof of mTLS.
- **Truststores:** Java clients often use a different truststore than OS `curl`. A passing `curl` call does not guarantee the JVM trusts the server's certificate chain; verify the Java truststore and SNI/hostname checks separately.
- **WS-Security:** signatures, timestamps, UsernameTokens, encryption, and policies operate inside the SOAP Header. A gateway forwarding HTTPS does not automatically verify SOAP signatures. With `Wss4jSecurityInterceptor` or equivalents, test both valid requests and tampered/expired ones.
- **SOAP Faults:** configure exception resolvers to return compliant SOAP Faults for business/policy errors. Never expose stack traces, keys, or sensitive data inside `detail`. Gateway 502/504 errors from the proxy usually lack a SOAP Envelope and must be distinguished by the client.
- **XML safety:** parsers and interceptors must enforce policies blocking untrusted external entities/DTDs, and cap message size, XML depth, and decoding resources. Never set unbounded body sizes just to make MTOM pass.
- **Observability:** propagate request IDs across proxy and application through a trusted mechanism; log only essential metadata such as duration, operation, status, and fault category. Mask tokens, passwords, document/order payloads, and personal data.

When diagnosing failures that occur only under mTLS, check each hop separately: client ↔ proxy, proxy ↔ upstream, and the authentication attributes received by the application. Internal policies may require HTTPS on both hops; that topology requires separate certificate and trust configurations on each segment.

## 11. Compatibility and Operational Testing Before Sign-Off

Expand this lab into a structured regression suite:

| Case | Input or Action | Expected Outcome |
|---|---|---|
| WSDL-public | GET `/ws/orders.wsdl` over HTTPS | WSDL readable; external `soap:address` accurate |
| SOAP-valid | `GetOrderStatusRequest` with v1 namespace | Response matches `GetOrderStatusResponse` and schema |
| SOAP-invalid-ns | Same request switched to v2 namespace | Rejected/unmapped; zero side effects |
| SOAP-invalid-version | Send SOAP 1.2 to a SOAP 1.1-only endpoint | Rejected cleanly with categorized logs |
| SOAP-fault | Trigger a defined business fault | Valid SOAP Fault; no internal details leaked |
| TLS-invalid | Untrusted certificate or hostname mismatch | Client aborts handshake; verification not bypassed |
| Auth-invalid | Missing token/signature or client cert (if used) | Rejected per policy |
| Proxy-bad-route | Wrong external path in test environment | Distinguishes proxy 404 from servlet 404 |
| Proxy-backend-down | Stop upstream in test environment | Proxy reports configured error; alerts fire |
| Timeout | Simulate slow upstream | Bounded timeout triggers; client handles cleanly |
| MTOM/large XML | Realistic threshold file/XML (if used) | No size/buffering errors; checksum and resources within bounds |
| Concurrency | Multiple concurrent valid requests | No connection/thread leaks; throughput targets met |

For contract-first SOAP, run XML schema validation on both requests and responses, check QNames with an XML parser rather than byte matching, and archive tested WSDL/XSD versions. If the proxy applies URL rewrites or auth, run at least one test from outside the application network over a production-like path.

In operations, track **proxy**, **TLS**, **business SOAP Fault**, **validation**, and **endpoint mapping** errors separately. Grouping every HTTP 500 under "backend crashed" hides intentional contract-defined SOAP Faults.

## 12. Sample Incident Diagnosis Report

After completing the lab, record a concise report like the following (illustrative data):

| Field | Value |
|---|---|
| Service | `SPRING_WEB_SERVICES` / `GetOrderStatus` |
| Public URL | `https://soap.example.test/ws/` |
| Contract | `orders.xsd` — namespace `urn:example:orders:v1` |
| Failure scope | One SOAP client sending namespace `v2` |
| WSDL check | Public access succeeded, HTTPS location |
| Valid request check | Succeeded through the same proxy |
| Failing request check | Did not map to `@PayloadRoot` v1 endpoint |
| Root cause | SOAP Body QName violated contract, not DNS/TLS/proxy |
| Remediation | Fix/regenerate client from approved v1 XSD/WSDL |
| Verification tests | Positive v1 PASS, negative v2 rejected, WSDL-public PASS |
| Lesson learned | Always compare raw SOAP XML against contract QNames before changing infrastructure |

Real incident reports should add software versions, commit/deployment IDs, redacted request IDs, timestamps, and links to test artifacts. Never include passwords, private keys, or sensitive raw SOAP payloads in reports.

## 13. Self-Practice Exercises

1. **Wrong scheme in WSDL:** Simulate `soap:address` outputting `http://127.0.0.1:8080/ws/` even though clients connect over HTTPS. Identify three places to check before touching endpoint code.
2. **Wrong path during rewrite:** Modify `proxy_pass` in a test environment so upstream mistakenly receives `/` instead of `/ws/`. Observe the difference between `GET WSDL` and `POST SOAP`, then fix it per Nginx URI rules.
3. **Wrong QName:** Keep local name `GetOrderStatusRequest` and change the request namespace URI. Explain why renaming prefix `ord` to `x` does not cause the same failure when the URI stays unchanged.
4. **Certificate failure:** Point a Java client at a truststore missing the test CA. Compare the handshake failure against an `@PayloadRoot` error and explain why the request never reaches the Spring endpoint.
5. **Fault vs. transport:** Trigger a business error returning a SOAP Fault, then stop upstream to trigger a gateway error in a test environment. Design how the client should handle those two distinct cases.

**Key answer pointers:** WSDL location ties to proxy headers, how Spring sees the request, and WSDL location transformation; QName errors come from namespace URI and local name; TLS errors occur before Spring-WS ever parses the SOAP Body.

## 14. Handoff Checklist

- [ ] Official WSDL/XSD is frozen, versioned, and advertises the right public endpoint URL.
- [ ] Spring-WS servlet, factory, JAXB, and endpoint handle requests by XSD QName.
- [ ] Reverse proxy preserves or intentionally rewrites URIs and enforces forwarded-header trust boundaries.
- [ ] Clients invoke HTTPS with normal certificate verification; mTLS/WS-Security tested if required by contract.
- [ ] Evidence exists showing valid requests succeed and wrong-namespace requests are rejected over the same network path.
- [ ] DNS/TLS/HTTP proxy errors are distinguished from SOAP Fault/endpoint mapping errors.
- [ ] Timeouts, body size limits, logging, request IDs, and XML protections match integration requirements.
- [ ] Regression/contract test results, monitoring criteria, and proxy/deployment rollback plan are documented.

Completing this lab means you can **deploy contract-first SOAP services behind a reverse proxy, verify with live client requests, pinpoint which layer caused a failure, and fix root causes based on evidence**. This is the foundation for preserving XSD/WSDL, JAXB, SOAP Fault, WS-Security, and certificate compatibility when integrating Spring Web Services in enterprise systems.
