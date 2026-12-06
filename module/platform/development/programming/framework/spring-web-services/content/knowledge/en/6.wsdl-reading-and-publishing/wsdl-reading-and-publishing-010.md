# Transforming WSDL Locations Behind Reverse Proxies and External Path Configuration

A SOAP service may work fine inside an internal network yet prevent partners from calling it when deployed behind a **reverse proxy**, **API gateway**, or **load balancer**. Typical symptom: partners download the WSDL from a public HTTPS address, yet `soap:address` inside the WSDL still points to `http://localhost:8080/ws` or `http://soap-app:8080/ws`. Clients generated from the WSDL then send requests to the internal address, causing DNS, connection, or TLS errors.

This lesson belongs to the **Reading and Publishing WSDL** chapter of module **SPRING_WEB_SERVICES**, focusing on identifying the URL clients actually see, how Spring Web Services (Spring-WS) transforms addresses when publishing WSDL, and scenarios requiring reverse proxy configuration. This knowledge ties directly into the **SOAP contract-first** workflow: XSD/WSDL is the integration contract, JAXB maps payloads, endpoints and SOAP clients execute the contract, and SOAP Faults, interceptors, XML security, WS-Security, and certificates must operate reliably over the external network path.

## 1. Three Distinct Addresses That Must Be Distinguished

Suppose Spring-WS runs in a container on port 8080 and is exposed through a TLS proxy:

| Role | Example URL | Meaning |
| --- | --- | --- |
| **Internal WSDL** | `http://soap-app:8080/ws/orders.wsdl` | Address where the application serves the document at the backend |
| **Public WSDL** | `https://api.example.org/gateway/ws/orders.wsdl` | URL partner systems are permitted to access to read the contract |
| **Public SOAP endpoint** | `https://api.example.org/gateway/ws` | URL clients send SOAP requests to per `soap:address` |

WSDL is the **service description document**; the SOAP endpoint is the **message destination**. In the example, the two public URLs differ only by `/orders.wsdl` at the end, yet do not generalize that string rule to every system: a WSDL may be hosted at a different path than the live endpoint.

WSDL 1.1 fragment critical for SOAP/HTTP clients:

~~~xml
<wsdl:service name="OrdersService"
              xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/">
  <wsdl:port name="OrdersSoap11Port" binding="tns:OrdersSoap11Binding">
    <soap:address location="https://api.example.org/gateway/ws"/>
  </wsdl:port>
</wsdl:service>
~~~

The snippet above is an **illustrative excerpt**, assuming `tns` and the binding are declared elsewhere in the document. `soap:address/@location` states the port's call target; it is not the URL for downloading the WSDL itself.

### Values Easily Confused with the Service URL

| Value | Should It Auto-Rewrite to the Public Host? | Why? |
| --- | --- | --- |
| `soap:address location` | **May be needed** | This is the address clients send SOAP messages to |
| URL to download `orders.wsdl` | **Must be publicly routable** | Clients need to download the WSDL and dependent documents |
| `schemaLocation` of XSD/WSDL imports | **Must be reachable when resolving** | Client code generation and schema validators need the schemas |
| `targetNamespace` of XSD/WSDL | **No** | This is the contract's QName identifier, not a network address |
| `soapAction` in SOAP 1.1 binding | **Do not infer from endpoint URL** | Action value determined by contract/binding |
| `wsdl:portType`, `wsdl:message`, and `wsdl:binding` | **No** | Describe interfaces/packaging, not proxy routes |

**Note:** A namespace URI can look like `https://...` while still being only a **logical identifier**. Never change a namespace from `http://example.org/orders/v1` to `https://api.example.org/gateway/ws` to fix a wrong published URL. That alters QNames and can break JAXB, WSDL, and endpoint mapping contracts.

## 2. Why Do Reverse Proxies Cause WSDLs to Publish Wrong Addresses?

A reverse proxy typically performs three tasks:

1. **TLS termination:** clients connect to `https://api.example.org`, and the proxy forwards requests to the backend over HTTP on a private network.
2. **Host/port translation:** externally `api.example.org:443`, internally `soap-app:8080`.
3. **Adding or stripping path prefixes:** externally `/gateway/ws`, internally handlers are mounted at `/ws`.

~~~mermaid
flowchart LR
    C["SOAP client<br/>https://api.example.org/gateway/ws"] -->|"HTTPS GET WSDL<br/>or POST SOAP"| P["Reverse proxy<br/>TLS + path mapping"]
    P -->|"HTTP /ws/*"| S["Spring-WS<br/>soap-app:8080"]
    S -->|"WSDL with soap:address"| P
    P -->|"Published WSDL"| C
~~~

If the application only sees the backend request `http://soap-app:8080/ws/orders.wsdl`, it may construct WSDL paths or `soap:address` with the internal scheme/host/port. However, clients have no access to `soap-app`, and external TLS may require a different domain name.

**Two transformations must align:**

- **Proxy forwarding requests inward:** `/gateway/ws/...` → `/ws/...`.
- **WSDL returning a client-usable address:** `http://soap-app:8080/ws` → `https://api.example.org/gateway/ws`.

Configuring proxy forwarding alone **does not automatically guarantee** the WSDL contains the right public SOAP address. Conversely, editing `soap:address` in the WSDL does not create the corresponding route on the proxy.

## 3. Spring-WS WSDL Publishing Mechanism

In standard Spring-WS setups, `MessageDispatcherServlet` publishes `WsdlDefinition` beans, such as `DefaultWsdl11Definition`, under `<bean-name>.wsdl` within the servlet's mapping. For example, a bean named `orders` and servlet mapping `/ws/*` normally yields `/ws/orders.wsdl`.

In **Spring Boot** or Java-configured Servlet apps, an illustrative configuration:

~~~java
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
public class OrdersSoapConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace("urn:example:orders:service:v1");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
~~~

Assuming `orders.xsd` defines request/response elements following the conventions `DefaultWsdl11Definition` uses to create operations. The code above is **not a complete application**: endpoints, JAXB classes, business logic, dependencies, and security config are omitted. If the project's Spring Boot setup **already auto-registers a SOAP servlet**, unify on one registration mechanism and path to avoid two overlapping servlets/mappings.

Two points to note:

- `setLocationUri("/ws")` defines the **service address** inside the generated WSDL as seen from the backend app; it is not the `orders.wsdl` file URL.
- `setTransformWsdlLocations(true)` instructs `MessageDispatcherServlet` to **transform service locations in the WSDL when serving the document based on the incoming request**. This helps advertise the effective request's host/scheme/port, but to build an **external prefix**, the app must also understand proxy forwarding info or be configured with an appropriate public address.

Specifically, WSDL transformation happens **when serving the document**; it does not mean Spring-WS changed its servlet mapping from `/ws/*` to `/gateway/ws/*`, nor does it create a reverse proxy.

### When Is WSDL Dynamically Generated vs. Static?

`DefaultWsdl11Definition` builds WSDL 1.1 from XSD and Java config; it fits when the service model is simple and XSD drives payload definitions. In integrations requiring an approved WSDL with specific operations, bindings, faults, or security policies, you can **publish a static WSDL** via `SimpleWsdl11Definition` or an equivalent mechanism.

Do not assume every way of serving WSDL supports URL rewriting identically. Transforming `soap:address` depends on **whether the WSDL is served through the configured adapter/servlet**. If the WSDL file sits on a static resource server, object storage, or a separate gateway, `MessageDispatcherServlet`'s flag **has no effect on documents that servlet does not serve**.

## 4. Passing Public Address Information via Forwarded Headers

Requests from a reverse proxy must carry enough information for the application to recognize the **external address**. Common headers:

| Header | Example | Purpose |
| --- | --- | --- |
| `Forwarded` (RFC 7239 standard) | `proto=https;host=api.example.org` | Describes scheme and host from a trusted proxy |
| `X-Forwarded-Proto` | `https` | Public scheme |
| `X-Forwarded-Host` | `api.example.org` | Public host |
| `X-Forwarded-Port` | `443` | Public port if needed |
| `X-Forwarded-Prefix` | `/gateway` | External path prefix stripped by proxy from backend URL |

`X-Forwarded-Prefix` is a widespread deployment convention, **not a standard field in RFC 7239**. Verify that both proxy and framework support it, and inspect exactly how the application receives the effective `contextPath`/`requestURI`.

In Spring Boot setups supporting forwarded header configuration, one option is:

~~~yaml
# application.yml
server:
  forward-headers-strategy: framework
~~~

The `framework` strategy uses Spring Servlet/Web-layer forwarded header handling, typically via `ForwardedHeaderFilter` in Servlet apps. In plain Spring apps without this auto-configuration, you can **register `ForwardedHeaderFilter` ahead of the servlet** per appropriate configuration.

Do not enable multiple forwarded-header handling mechanisms indiscriminately, as doing so can build wrong URLs or double-apply prefixes. `native` mode relies on the servlet container (e.g., Tomcat) to handle scheme/host/port, while `X-Forwarded-Prefix` support depends on container and configuration. When URL prefixes are needed, **test on your exact Spring Boot, Spring Framework, and servlet container versions**.

### Illustrative Configuration with Nginx

Assume Nginx is the **edge proxy directly terminating public HTTPS**, with the Spring-WS app running at `soap-app:8080`. The goal is stripping `/gateway/` externally while keeping `/ws/` on the backend:

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.org;

    # ssl_certificate / ssl_certificate_key config
    # and TLS policies live in production deployment config.

    location /gateway/ {
        proxy_pass http://soap-app:8080/;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
        proxy_set_header X-Forwarded-Prefix /gateway;
    }
}
~~~

With `location /gateway/` paired with `proxy_pass .../`, request `/gateway/ws/orders.wsdl` forwards to `/ws/orders.wsdl` on the backend. Likewise, POST `/gateway/ws` must forward to `/ws`. Test **trailing slash** behavior, query strings, and live routes during deployment; declaring `proxy_pass` with or without a trailing `/` changes how Nginx rewrites URIs.

In this setup, `$scheme` is `https` and `$server_port` is `443` because Nginx terminates TLS directly. With multi-hop proxies, inner hops may see `http` or different ports; agree on **a trusted edge source for public metadata**, never blindly copying client-supplied headers.

### Request Flow When All Layers Are Configured Correctly

~~~mermaid
sequenceDiagram
    participant Client as SOAP client
    participant Proxy as Reverse proxy
    participant App as Spring-WS
    Client->>Proxy: GET https://api.example.org/gateway/ws/orders.wsdl
    Proxy->>App: GET /ws/orders.wsdl + trusted forwarded headers
    App-->>Proxy: WSDL with transformed service location
    Proxy-->>Client: WSDL containing public soap:address URL
    Client->>Proxy: POST https://api.example.org/gateway/ws (SOAP)
    Proxy->>App: POST /ws (SOAP)
    App-->>Client: SOAP response / SOAP Fault via proxy
~~~

In the diagram, having transform handle both scheme/host and prefix properly is the **desired outcome to verify**, not a guarantee from setting one property name. If the emitted WSDL lacks `/gateway` or duplicates `/gateway`, inspect the effective request URI after forwarded-header processing and proxy rewrite rules.

## 5. Configuring External Paths When the Proxy Changes Prefixes

This is often the trickiest part because multiple "path" values coexist:

| Setting/Value | Example | Effect |
| --- | --- | --- |
| Application context path | `/` (default) | Base path used by the Servlet container |
| Spring-WS servlet mapping | `/ws/*` | Entry point on the backend |
| `DefaultWsdl11Definition.locationUri` | `/ws` | Initial SOAP service address described |
| Prefix added by proxy | `/gateway` | Public path segment not directly present on backend |
| Public WSDL path | `/gateway/ws/orders.wsdl` | Where clients download WSDL |
| Public SOAP path | `/gateway/ws` | Where clients POST SOAP |

Two common ways to organize this:

**Approach A — Proxy adds a prefix, backend keeps its mapping.** As in the Nginx example, the backend still uses `/ws/*`. Forwarded prefix must be processed properly when Spring builds the public address. Advantage: application code does not need to know each environment's gateway path; however, test thoroughly when multiple ingresses/proxies stack.

**Approach B — Application publishes a fixed per-environment external address.** If the service has a single approved hostname/endpoint, configure the WSDL/service address or static WSDL document with the concrete URL `https://api.example.org/gateway/ws`. This reduces reliance on dynamic rewriting, though it requires per-environment config across dev, staging, and production and ensuring no other rewriter overrides the fixed URL.

**Do not simply set `server.servlet.context-path` to `/gateway` when the proxy already strips the prefix.** If the backend uses context path `/gateway` while Nginx rewrites `/gateway/ws` to `/ws`, the servlet may return 404. Conversely, if both proxy and backend keep `/gateway`, the WSDL may emit a duplicated prefix. Pick **one consistent rule** across public routes, internal routes, and WSDL location.

### If Spring-WS Does Not Receive `X-Forwarded-Prefix`

There is no single path fix that works for every proxy. Verify step by step:

1. The proxy actually sends `X-Forwarded-Prefix: /gateway` to the app, and **overwrites** untrusted client headers.
2. Spring/Servlet container forwarded-header handling is enabled and runs **before** the WSDL is constructed.
3. `DefaultWsdl11Definition`'s `locationUri` accurately describes the backend endpoint, without confusing the SOAP path with the WSDL filename.
4. No extra ingress, API gateway, servlet context path, or rewrite rule is adding or stripping the prefix a second time.
5. If the environment does not support transforming as needed, switch to **publishing WSDLs adjusted per environment** and test with real clients.

Live testing beats assuming `transformWsdlLocations=true` handles every reverse proxy topology on its own.

## 6. WSDL Location Differs from `schemaLocation`: Check Dependencies Too

A WSDL with a right public `soap:address` can still be **unusable for client generation** if dependent XSDs are unreachable. Example snippet inside WSDL:

~~~xml
<wsdl:types
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:schema targetNamespace="urn:example:orders:service:v1">
    <xs:import namespace="urn:example:orders:data:v1"
               schemaLocation="orders.xsd"/>
  </xs:schema>
</wsdl:types>
~~~

If the document is downloaded from `https://api.example.org/gateway/ws/orders.wsdl`, the relative reference `orders.xsd` resolves against the base URL to `https://api.example.org/gateway/ws/orders.xsd`. **That address must actually exist**, or the WSDL must be structured to resolve dependencies in another client-compatible way.

For `xs:include` and `xs:import` inside dependent XSDs, clients must resolve those paths as well. Common scenarios:

- Public WSDL contains `schemaLocation="http://soap-app:8080/ws/common.xsd"`: external clients fail to download the XSD.
- WSDL points properly to `orders.xsd`, yet that XSD includes `types/common.xsd` and the gateway fails to forward `/gateway/ws/types/common.xsd`.
- Proxy rewrites host/scheme properly yet drops the path prefix on an import URL.
- WSDL/XSD is compressed, cached, or served via a CDN with a different base URL, breaking relative path resolution.

Distinguish clearly:

- **`soap:address`**: URL for sending SOAP requests; `transformWsdlLocations` targets this service address.
- **`schemaLocation`**: location hint for tools reading XSD. It is not necessarily rewritten by the same option; inspect how the WSDL/schemas are emitted and what schema-location transform mechanisms your Spring-WS version supports.
- **`targetNamespace`**: contract identifier; never alter it merely to fix a schema download error.

Some Spring-WS versions provide dedicated mechanisms for transforming **schema locations**. Check the API and behavior of your exact version before enabling it; regardless of config, verify every import/include URL with an external client. A more predictable solution is **publishing a complete verified WSDL/XSD bundle** fetchable from the same public path or using an agreed resolver/catalog.

## 7. Verify with Live Requests, Not Just Configuration

In the public example, first download the WSDL **through the external hostname**, not just by hitting the backend:

~~~bash
curl --fail --silent --show-error \
  https://api.example.org/gateway/ws/orders.wsdl \
  -o orders.wsdl
~~~

Then inspect the XML or parse it with an XML tool to check:

~~~xml
<!-- Expected result in the externally published WSDL -->
<soap:address location="https://api.example.org/gateway/ws"/>
~~~

Do not rely solely on HTTP 200. A 200 response can be a gateway login HTML page, redirect loop, a 404 page returned as 200 by a reverse proxy, or a WSDL containing internal URLs.

### Checklist for a Consumable WSDL

1. **GET WSDL:** downloads via public HTTPS, body is valid XML/WSDL, no redirect to internal addresses.
2. **Service location:** each expected port's `soap:address/@location` points to an external address accessible by partners, with the right scheme, hostname, port, and prefix.
3. **Schema dependencies:** every XSD `schemaLocation`, WSDL import, and include resolves; no `localhost`, container names, or internal ports exposed.
4. **SOAP POST:** send a live request to the `soap:address`, traversing the proxy and hitting the right `MessageDispatcherServlet` mapping.
5. **SOAP binding:** requests use the right SOAP 1.1/1.2 and `Content-Type`/`SOAPAction` per binding, without the gateway converting them to REST/JSON.
6. **TLS:** hostname matches the public certificate, trust chain is valid, and mTLS policies (if any) are enforced at the right layer.
7. **Fault:** SOAP errors return proper Envelope/Faults per contract, not replaced by proxy HTML error pages when the app emitted a valid Fault.
8. **Compatibility:** partner tools (Java, .NET, ESB, etc.) generate clients from the **public WSDL** and invoke live operations cleanly.

### Test Both Success and Error Flows

With a sample request:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:data:v1">
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

The SOAP client must POST to `https://api.example.org/gateway/ws` with contract-compliant headers. For error testing, intentionally send a schema-invalid or unauthenticated request: if the app emits a SOAP Fault, the proxy must forward it cleanly. Do not expect every proxy HTTP error to become a SOAP Fault: gateway errors (e.g., 502 when the backend is down) can be HTTP errors **with no SOAP Envelope**.

### Test from Multiple Network Perspectives

| Caller Origin | Target Checked | What It Can Reveal |
| --- | --- | --- |
| Dev machine | `http://localhost:8080/ws/orders.wsdl` | Backend servlet/WSDL works, says nothing about public status |
| Same-network container | `http://soap-app:8080/ws/orders.wsdl` | Internal DNS/service, backend mapping |
| External network client | `https://api.example.org/gateway/ws/orders.wsdl` | TLS, proxy headers, public prefix and location |
| Independent SOAP client | POST to actual `soap:address` | Binding, SOAPAction, JAXB/schema, security, and routing |

If you only test against `localhost`, you will miss issues partners actually encounter when fetching the WSDL externally.

## 8. Securing Forwarded Headers and Published Information

`Forwarded` and `X-Forwarded-*` headers **do not prove by themselves** they came from a trusted proxy. If the backend directly accepts headers supplied by Internet clients, an attacker can try to make the app generate a WSDL containing an attacker-chosen hostname.

Risk example:

~~~http
GET /ws/orders.wsdl HTTP/1.1
Host: api.example.org
X-Forwarded-Host: attacker.example.net
X-Forwarded-Proto: https
~~~

If the backend trusts those headers, the WSDL might return:

~~~xml
<soap:address location="https://attacker.example.net/gateway/ws"/>
~~~

This is a form of **host/header poisoning** that can cause clients to generate code with the wrong endpoint or poison caches with bad addresses. Therefore:

- Only allow the backend to accept traffic from **trusted reverse proxies** (network policy/firewall/ingress ACL).
- At the edge proxy, **strip or overwrite** client-supplied forwarded headers; pass only canonical values for controlled host/proto/port/prefix.
- Restrict **allowed hosts** and public address metadata the app is permitted to publish. For systems with a single fixed endpoint, consider static public address config rather than trusting arbitrary request hostnames.
- Across multi-proxy hops, standardize which proxy is authoritative to set headers and how multi-valued lists are handled; never pick arbitrary values from client-controlled strings.
- Avoid caching host/proto-transformed WSDLs in a shared cache unless the cache keys accurately on host/path/headers; consider disabling caching or using explicit cache keys and policies.

### TLS/mTLS and WS-Security Through a Reverse Proxy

In enterprise integrations, **TLS** protects the client–proxy leg; if the proxy terminates TLS and forwards HTTP to the backend, those are **two distinct connection hops**. Assess security policies on the proxy–backend leg and client identity forwarding if mTLS is required.

**WS-Security** operates at the SOAP message layer: signing/encrypting body/headers and using tokens, timestamps, or certificates per contract. Having a proxy rewrite WSDL URLs **does not alter existing SOAP signatures**, yet if a proxy or adapter modifies a **signed SOAP Body/Header**, signature verification can fail. WSS4J-based interceptors in Spring-WS still need matching policies and truststores.

SOAP Fault messages, `SOAPAction` headers, and payload namespaces must also remain intact per contract unless the gateway is intentionally designed as a SOAP-aware mediator. Avoid "rewriting SOAP XML strings on the proxy" as a band-aid for a mis-published WSDL address.

## 9. Diagnosing Common Errors

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| WSDL loads over HTTPS, yet `soap:address` is `http://soap-app:8080/ws` | WSDL transform disabled or forwarded headers unprocessed | `setTransformWsdlLocations`, strategy, effective request |
| `soap:address` has right host but lacks `/gateway` | Prefix stripped by proxy without framework awareness | `X-Forwarded-Prefix`, filter/container, and rewrite rules |
| `soap:address` has `/gateway/gateway/ws` | Prefix applied by both proxy and app/WSDL | Context path, `locationUri`, filter, and ingress |
| WSDL shows `https` yet port `8080` | Wrong public port or inconsistent header forwarding | `Forwarded`, `X-Forwarded-Port`, TLS termination |
| WSDL works on dev machine yet fails through gateway | Only backend tested or environment configs differ | Compare the same WSDL via internal/public URLs |
| Client codegen reports "schema not found" | `schemaLocation` points internally or import URL returns 404 | WSDL/XSD import graph, public routing |
| WSDL is right yet SOAP POST returns 404 | Gateway routes GET properly, POST goes to wrong URL or servlet mapping | `soap:address`, method/route/path, trailing slash |
| SOAP request arrives yet is rejected | Wrong SOAP version, QName, JAXB, auth, or signature | SOAP Envelope, interceptors, controlled server logs |
| SOAP client reports TLS certificate error | Wrong hostname/trust chain/mTLS on public endpoint | Edge certificate, SNI, and client truststore |
| WSDL changes randomly with Host/header | Trusting client headers or bad caching | Proxy header sanitization and caching |
| SOAP Fault turns into gateway HTML page | Proxy intercepts status/body instead of passing through | Proxy error interception, timeouts, body forwarding |

### Diagnosing in Order to Pinpoint the Failing Layer

~~~mermaid
flowchart TD
    A["GET WSDL via public URL"] --> B{"Can read WSDL?"}
    B -->|No| C["Fix DNS, TLS, GET route, proxy"]
    B -->|Yes| D{"soap:address matches public URL?"}
    D -->|No| E["Check locationUri,<br/>transformWsdlLocations,<br/>forwarded headers/prefix"]
    D -->|Yes| F{"WSDL/XSD imports resolve?"}
    F -->|No| G["Fix schemaLocation,<br/>published paths, resolver"]
    F -->|Yes| H{"SOAP POST to endpoint works?"}
    H -->|No| I["Check POST route,<br/>mapping, SOAP binding"]
    H -->|Yes| J["Check QName, JAXB,<br/>Fault, WS-Security, and business logic"]
~~~

This diagram prevents modifying XSD/WSDL namespaces or JAXB code when the real root cause is proxy rewriting and forwarded headers.

## 10. Choosing Address Publication Strategy by Environment Type

| Context | Approach to Consider | What Must Be Checked |
| --- | --- | --- |
| Local development without proxy | WSDL/endpoint at `localhost` and `/ws/*` mapping | Never use local results to claim public setup works |
| Single reverse proxy, single public domain | Transform WSDL per request + trusted forwarded headers | Actual scheme/host/port/prefix |
| Multiple proxies/different entry points | Consistent forwarded-header convention or fixed public endpoint | Host allowlist, multi-hop headers, cache |
| Partners require fixed contract, controlled releases | Static/versioned WSDL with per-environment managed service address | Stable artifacts and URLs, accompanying imports |
| Multi-tenant/multi-hostname service | Dynamic WSDL per allowed hostname | Never trust arbitrary hostnames; prevent cross-tenant cache poisoning |
| WSDL with multiple imports, multi-namespace XSD | Publish all dependencies via public URLs/resolver | External readability of schema graph |

Choosing dynamic or static WSDL depends on contract governance, infrastructure, and client tooling. **Contract-first** works with both: the priority is that **published WSDLs/XSDs are independently consumable**, with data and operations aligned to runtime.

## 11. End-to-End Deployment Walkthrough

To summarize the `OrdersService` example, verify these five components:

1. **Backend:** Spring-WS serves `/ws/orders.wsdl` and SOAP endpoint `/ws`.
2. **WSDL definition:** `DefaultWsdl11Definition` has `locationUri="/ws"`, valid schema, and namespace.
3. **Servlet:** `MessageDispatcherServlet` has `transformWsdlLocations=true` so service locations can be rewritten on publication.
4. **Proxy and forwarded headers:** public HTTPS `/gateway/ws/*` forwards cleanly to backend `/ws/*`; external scheme, host, port, and prefix reach Spring via a trusted mechanism.
5. **Verification from external client:** fetch `https://api.example.org/gateway/ws/orders.wsdl`, see `soap:address location="https://api.example.org/gateway/ws"`, resolve all XSDs, generate a SOAP client, and send a successful request.

If the WSDL is already right yet the SOAP client still fails, **do not tweak URLs blindly**. Continue diagnosing SOAP binding, QName/XSD, JAXB, Faults, interceptors, WS-Security, certificates, and business logic layer by layer.

## 12. Self-Check Practice Exercise

**Scenario:** A Spring-WS service initially runs at `http://orders:8080/ws/orders.wsdl` and is exposed through a gateway at `https://services.example.com/ext/soap/orders.wsdl`. The gateway forwards `/ext/soap/*` to backend `/ws/*`. After deployment, clients download the WSDL, yet `soap:address` inside still says `http://orders:8080/ws`.

1. Write down the **public WSDL URL**, **public SOAP endpoint URL**, **backend SOAP URL**, and identify the mismatch in the WSDL.
2. Propose configuration for `setTransformWsdlLocations` and forwarded headers; explain why fixing `Host` alone may still be insufficient if `/ext/soap` is missing.
3. Design proxy rewrite rules so both `GET /ext/soap/orders.wsdl` and `POST /ext/soap` reach the backend accurately.
4. If the WSDL imports `common.xsd`, predict which URL clients will try to download the schema from when the import uses a **relative path**. Which resource must be exposed on the gateway?
5. Construct a spoofed case with `X-Forwarded-Host: untrusted.example` and describe how the proxy/application must prevent the WSDL from transforming to that header.
6. Suppose the client already sends to the right SOAP URL yet receives a WS-Security signature verification error; explain why changing `soap:address` is not the solution and which layer to inspect.
7. Compare WSDLs across staging and production: list which values should differ (scheme/host/path/port) and which contract identifiers **must not change casually** (QName, target namespace, operation, binding).

**Conclusion:** The address published in WSDL must reflect **the path SOAP clients can actually reach**, while the proxy must route WSDL GETs, XSD GETs, and SOAP POSTs to the right backend. In Spring-WS, `transformWsdlLocations` paired with trusted forwarded headers can handle service address rewriting; cases adding/stripping path prefixes or publishing static WSDLs require explicit verification. Only when WSDL URL, `soap:address`, schema dependencies, SOAP binding, and security policies all align is a contract-first interface truly usable in enterprise production.
