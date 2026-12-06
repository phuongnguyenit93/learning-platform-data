# Reverse Proxies, Load Balancing, and Externally Published WSDL Addresses

In production, SOAP services typically run behind one or more infrastructure layers: load balancers, ingress controllers, reverse proxies, API gateways, and WAFs ahead of the servlet container. Clients see a public HTTPS address, while the Spring-WS application may listen on plain HTTP on an internal port with a different context path and servlet mapping. If the WSDL publishes the wrong address, partners can download the contract yet their SOAP clients end up calling an internal hostname, wrong scheme/port, or nonexistent path. If proxies forward missing or wrong metadata, the application may generate an invalid `soap:address`, build broken redirects, handle TLS/mTLS identity unexpectedly, or log the wrong request origin.

The lesson **"Reverse Proxies, Load Balancing, and Externally Published WSDL Addresses"** belongs to the **Performance and Operations** chapter of the `SPRING_WEB_SERVICES` module. The module focuses on contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB mapping, endpoints, and SOAP clients, along with handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in enterprise systems.

The goal is designing the SOAP request path through proxies/load balancers, publishing the right public endpoint in the WSDL, handling forwarded headers safely, configuring Spring-WS/Servlet mappings accurately, and testing production topologies. Examples target Spring-WS 4.x and Spring Boot 3.x on the Servlet stack; specific properties vary across versions, frameworks, and containers. Verify against your actual dependencies and container before applying. Domains, hostnames, ports, and paths are illustrative.

`SPECIAL_NOTE` for this lesson was passed empty.

## 1. Production SOAP Service Topology

A typical B2B setup has multiple external clients calling a single public endpoint. Load balancers distribute connections across proxies or application nodes; internal components only see private network addresses.

~~~mermaid
flowchart LR
    A["Partner SOAP Client A"] --> P["Public DNS / WAF"]
    B["Partner SOAP Client B"] --> P
    P --> L["Load Balancer"]
    L --> R1["Reverse Proxy / Ingress 1"]
    L --> R2["Reverse Proxy / Ingress 2"]
    R1 --> N1["Spring-WS Node 1"]
    R1 --> N2["Spring-WS Node 2"]
    R2 --> N2
    R2 --> N3["Spring-WS Node 3"]
    N1 --> S["Shared application services"]
    N2 --> S
    N3 --> S
~~~

Example addresses:

~~~text
Public endpoint:
  https://soap.example.com/integration/orders/v1

Internal proxy -> application:
  http://orders-soap.internal:8080/orders-soap/ws/*

Spring servlet:
  context path     = /orders-soap
  servlet mapping  = /ws/*
  request path     = /orders-soap/ws
~~~

Clients must use the published, partner-authorized **public endpoint**. The application may see `http://orders-soap.internal:8080/orders-soap/ws`, which is an internal address and must never appear in WSDLs served to external partners.

### 1.1. Role of Each Layer

| Component | Responsibility | Never Assume |
| --- | --- | --- |
| DNS | Resolves public hostname to frontend address. | DNS hostname matches backend hostname. |
| WAF / API gateway | Edge policy, allowlists, rate limits, request screening, sometimes authentication. | Gateway parses/validates the entire SOAP contract instead of the app. |
| Load balancer | Picks proxy/backend nodes, runs health checks, terminates or passes through TLS. | Subsequent requests from one client always hit the same node. |
| Reverse proxy / Ingress | Forwards HTTP, rewrites paths, injects forwarded metadata, enforces payload/timeout caps. | Proxy knows the public WSDL address automatically without config. |
| Servlet container | Receives requests, resolves context/servlet paths, manages connections. | Host/port seen by the Servlet equals public host/port. |
| Spring-WS | Dispatches SOAP messages, endpoint mappings, marshalling, interceptors. | Spring-WS infers all proxy details accurately on its own. |
| Application service | Executes use cases and business rules. | A request passing the proxy is automatically business-valid. |

The key invariant is that **the client-facing address, the proxy-forwarded address, and the application bind address** can all differ. Manage them as distinct values.

### 1.2. Where Does TLS Terminate?

There are three common patterns:

**TLS termination at load balancer/proxy**

~~~text
Partner -- HTTPS --> Load Balancer -- HTTP --> Spring-WS
~~~

The proxy decrypts TLS and forwards HTTP inside a trusted network. This is common, yet the proxy-to-application hop still requires network segmentation, private networking, or internal TLS per threat model. The application must learn the public scheme/host from trusted forwarded metadata when constructing URLs.

**TLS passthrough**

~~~text
Partner -- TLS passthrough --> TCP load balancer --> Spring-WS TLS
~~~

The load balancer distributes TCP/TLS connections and the backend terminates TLS itself. The application sees real TLS connections, though a Layer-4 proxy cannot inject HTTP forwarded headers because it never decrypts HTTP.

**TLS re-encryption**

~~~text
Partner -- HTTPS --> Proxy -- HTTPS --> Spring-WS
~~~

The proxy terminates public TLS and opens a new TLS connection to the backend. You must manage two trust boundaries: public partner-facing certificates and internal proxy-to-application certificates/trust. With internal mTLS, the application verifies proxy or workload identity per policy.

No single model fits every case. Choose based on security requirements, compliance, network topology, and certificate operations capability.

## 2. Public Endpoints vs. Internal Endpoints

A SOAP service may involve several addresses:

| Concept | Example | Used By |
| --- | --- | --- |
| Public base URL | `https://soap.example.com/integration/orders` | External partners and clients. |
| Public SOAP address | `https://soap.example.com/integration/orders/v1` | SOAP clients invoking operations. |
| Public WSDL URL | `https://soap.example.com/integration/orders/v1/orders.wsdl` | Clients fetching the contract. |
| Internal service address | `http://orders-soap:8080/orders-soap/ws` | Internal proxies/service mesh. |
| Container bind address | `0.0.0.0:8080` | Process/container network listener. |
| Health endpoint | `http://orders-soap:8080/actuator/health/readiness` | Internal orchestrator/LB, protected. |

The public WSDL address must match DNS, the TLS certificate, port, gateway route, and partner firewalls. Never publish service discovery addresses or container hostnames.

### 2.1. Two Easily Confused Addresses in WSDL

WSDL 1.1 example:

~~~xml
<wsdl:service name="OrdersService">
  <wsdl:port name="OrdersSoap11Port"
             binding="tns:OrdersSoap11Binding">
    <soap:address
      location="https://soap.example.com/integration/orders/v1"/>
  </wsdl:port>
</wsdl:service>
~~~

- The URL partners use to download the WSDL is the **contract retrieval location**.
- The `soap:address/@location` value is the **SOAP invocation endpoint**.

Both URLs may share a host/path prefix, though they are not required to be identical. Client generators or runtimes typically read `soap:address` to set the default service URL. If that field holds an internal hostname, partners may generate stubs fine yet fail on live calls over the network.

### 2.2. Public URL and Servlet Mapping Must Align

Suppose:

~~~text
Public URL:
  https://soap.example.com/integration/orders/v1

Proxy rewrite:
  /integration/orders/v1  -> /orders-soap/ws

Servlet context path:
  /orders-soap

MessageDispatcherServlet mapping:
  /ws/*
~~~

The application receives the request at the container-resolved servlet path after the proxy rewrote the prefix. If the WSDL generator derives the URL from the incoming request when forwarded metadata or proxy settings are wrong, it may emit `soap:address` as:

~~~text
http://orders-soap:8080/orders-soap/ws
~~~

That URL is reachable inside the cluster, not from the public Internet. Either configure an explicit public base URL or process forwarded headers accurately.

## 3. Reverse Proxy Headers: Host, Scheme, Port, and Forwarded Path

To inform the backend of the original public request, proxies can forward metadata:

~~~http
Forwarded: proto=https;host=soap.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: soap.example.com
X-Forwarded-Port: 443
X-Forwarded-Prefix: /integration
X-Forwarded-For: 198.51.100.25
~~~

`Forwarded` is standardized in RFC 7239; the `X-Forwarded-*` headers are widespread conventions without a single unified standard. Proxy stacks and frameworks support differing subsets.

### 3.1. Meaning of Each Header

| Header | Meaning | Watch Out For |
| --- | --- | --- |
| `Forwarded` | Standardized metadata with `for`, `by`, `host`, `proto`. | May carry multiple proxy hops. Parse per RFC; never split naively. |
| `X-Forwarded-For` | List of upstream client/proxy addresses. | Selecting client IP depends on trust boundaries and proxy chains; never trust raw Internet values. |
| `X-Forwarded-Host` | Public host called by the client. | Must restrict to valid hosts to prevent Host header injection. |
| `X-Forwarded-Proto` | Public scheme (`http`/`https`). | Essential when TLS terminates at the proxy. |
| `X-Forwarded-Port` | Public port. | Can be inferred from scheme/default port, though consistency helps. |
| `X-Forwarded-Prefix` | Path prefix added or rewritten by the proxy. | Not a standard Servlet API header across all stacks; framework support varies by version. |

The proxy must **overwrite or strip client-supplied forwarded headers**, then insert values it determined itself. If a proxy blindly appends without sanitizing, an attacker can send `X-Forwarded-Host: evil.example` and trick the backend into emitting WSDLs/redirects/links pointing to a spoofed host.

### 3.2. Trust Forwarded Headers Only from Controlled Proxies

Safe flow:

1. Public edge receives the request.
2. Edge strips untrusted inbound `Forwarded`/`X-Forwarded-*` headers from the client.
3. Edge records metadata from the actual connection and routing rules.
4. Network policy restricts the backend to accept traffic only from approved proxies/load balancers.
5. Backend honors forwarded metadata only when the request genuinely arrives from a trusted proxy.
6. Logging preserves both public request context and internal routing per policy.

**Never enable forwarded-header processing blindly** if the backend is also reachable directly from the Internet or untrusted networks. If direct callers can forge headers, the backend may trust unverified hosts or schemes.

### 3.3. Host Header Injection and WSDL Poisoning

Dynamic WSDLs sometimes construct `soap:address` from the inbound request's host/scheme. If the app trusts arbitrary `Host` or forwarded host headers, an attacker can make the WSDL return:

~~~xml
<soap:address
  location="https://attacker.example/collect-soap"/>
~~~

When clients fetch the WSDL from an affected endpoint, client generators or runtimes can start sending SOAP traffic to the attacker's address. That is why public hosts must be allowlisted and proxies must sanitize metadata.

Controls:

- Prefer statically configured public hostnames per environment wherever possible.
- If dynamic hosts are required, allowlist hostnames and schemes; reject arbitrary hosts.
- Have proxies forward only sanitized headers.
- Block direct backend access outside the network boundary.
- Test WSDL responses from real public hostnames.
- Never log or echo untrusted headers without encoding/normalization.

### 3.4. Forwarded Path Prefixes and Rewrites

Some gateways prepend a public prefix:

~~~text
External:
  /integration/orders/v1

Internal:
  /orders-soap/ws
~~~

`X-Forwarded-Prefix` can inform the framework of the external prefix, yet not every component honors it when building URLs. Spring Framework's `ForwardedHeaderFilter`, native container support, and Spring Boot's forwarded-header strategy have version-specific behaviors. Always verify the proxy's actual path rewrite, context path, and servlet mapping.

**Never rewrite the path at the proxy and also prepend a prefix on the backend without testing**, as it can produce duplicated paths:

~~~text
/integration/integration/orders/v1
~~~

## 4. Publishing WSDL in Spring-WS

Spring-WS can publish WSDL from contract/schema resources via `DefaultWsdl11Definition`, or serve static artifact-managed WSDL files. Your choice directly impacts `soap:address`.

### 4.1. `DefaultWsdl11Definition` and `locationUri`

A typical contract-first configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrdersWsdlConfig {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("contracts/orders-v1.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition =
            new DefaultWsdl11Definition();

        definition.setPortTypeName("OrdersPort");
        definition.setLocationUri(
            "https://soap.example.com/integration/orders/v1");
        definition.setTargetNamespace(
            "urn:example:orders:v1");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
~~~

In Spring-WS, a bean named `orders` is typically exposed by `MessageDispatcherServlet` at a URL like `/ws/orders.wsdl` when configured to serve WSDLs. `setLocationUri` supplies the location placed in the generated WSDL's SOAP address. This example uses a **static public address** for one environment; never copy production hostnames into development or staging.

Advantages of static addresses:

- Independent of per-request `Host`/`Forwarded` headers.
- Prevents WSDLs from changing based on caller-supplied headers.
- Easy to checksum-verify and test as a contract artifact.
- Mitigates host header injection when WSDL is fetched across multiple hostnames.

The drawback is managing environment-specific properties and updating them if the public endpoint changes. Externalize it via configuration properties/bean factories or per-environment WSDL artifacts; never hardcode the same production URL across all deployments.

### 4.2. Transforming WSDL Locations per Request

`MessageDispatcherServlet` offers an option to transform WSDL locations. When enabled, Spring-WS rewrites locations inside the WSDL based on the incoming request URL so the WSDL mirrors where it was accessed.

Servlet configuration example:

~~~java
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.web.WebApplicationInitializer;

public class SoapWebApplicationInitializer
        implements WebApplicationInitializer {

    @Override
    public void onStartup(
            jakarta.servlet.ServletContext servletContext) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();

        servlet.setTransformWsdlLocations(true);

        var registration = servletContext.addServlet(
            "messageDispatcher", servlet);
        registration.setLoadOnStartup(1);
        registration.addMapping("/ws/*");
    }
}
~~~

This illustrates servlet mapping on Jakarta Servlet. Spring Boot auto-configuration may already register a servlet; **do not register a duplicate second servlet** if Boot already configures `MessageDispatcherServlet`. Inspect your real application configuration and enable transformation only on the servlet actually publishing WSDLs.

Per-request transformation helps when one deployment is reached through multiple public hostnames or proxy environments. However, **it depends on the request metadata seen by the backend**. If the backend sees scheme `http`, host `orders-soap:8080`, and an internal path, the transformed WSDL will still be wrong. Before enabling it, configure proxy headers and test WSDL responses through the public route.

### 4.3. Static Address vs. Dynamic Transform?

| Criterion | Static `locationUri` | Per-Request Transform |
| --- | --- | --- |
| Fixed public host | **Well suited.** | Usable, but requires accurate proxy configuration. |
| Multiple public hosts/tenant domains | Requires per-host config or WSDL. | Convenient if hosts are allowlisted and forwarded headers trusted. |
| Host header injection risk | Lower, since address is not derived from requests. | Higher if request host/forwarded headers are unsanitized. |
| Reproducible contract artifact | Easy to keep content identical. | WSDL varies per host/request. |
| Multi-environment | Requires per-environment property. | Can infer public address from inbound request. |
| Testing | Assert one expected address. | Test every public route/host/proxy path. |

There is no universal winner for every deployment. For B2B partners expecting one stable hostname, **per-environment static addresses are usually simpler and safer**. With multiple managed domain aliases, dynamic transformation fits if host allowlists and forwarded headers are locked down.

### 4.4. Do Not Confuse WSDL Generation with WSDL Publication

Spring-WS can generate WSDL from XSD and conventions, whereas some contract-first systems require **pre-approved immutable WSDL/XSD artifacts**. In those cases, serve static WSDLs or manage contract artifacts separately. Either way, ensure:

- WSDL `soap:address` points to the right public SOAP endpoint.
- All XSD imports/includes resolve or are distributed properly.
- WSDL served from the public route uses the right SOAP 1.1/1.2 binding.
- Clients never receive internal URLs or another environment's endpoints.
- Address changes never accidentally alter schemas, QNames, or policies.

## 5. Spring Boot and Forwarded Header Strategies

Modern Spring Boot versions support configuring forwarded headers via `server.forward-headers-strategy`. Common values:

| Value | General Meaning | When to Use |
| --- | --- | --- |
| `NONE` | Disables Boot's forwarded-header strategy processing. | Backend does not need public request metadata or proxy handles it differently. |
| `NATIVE` | Lets the embedded server/container handle forwarded metadata. | Container provides native support such as Tomcat's Remote IP Valve or equivalent. |
| `FRAMEWORK` | Uses Spring Framework forwarded-header support, typically via `ForwardedHeaderFilter`. | You want request view normalization at the framework layer. |

Check exact property names, supported values, and behavior against your **specific Spring Boot version**. Pick one primary mechanism. Never enable native container rewriting and add a framework filter on top without understanding ordering and outcomes; headers can get rewritten twice or yield wrong schemes/hosts.

### 5.1. Configuration Examples

~~~yaml
server:
  forward-headers-strategy: framework
~~~

This illustrates a topology with a trusted proxy normalizing headers and a backend unreachable directly from the Internet. `FRAMEWORK` **does not validate proxy origin** or replace network ACLs. If untrusted callers can hit the backend directly, attackers can forge forwarded headers.

In another production setup, you might use:

~~~yaml
server:
  forward-headers-strategy: native
~~~

Pick `NATIVE` when container-native support is properly configured, such as Tomcat remote IP handling and trusted/internal proxy CIDR ranges. Exact Tomcat properties depend on your Spring Boot/container version. Verify real `server.tomcat.remoteip.*` options for your version rather than copying generic snippets.

### 5.2. Avoid Double-Processing Forwarded Headers

A classic bug:

1. Embedded Tomcat reads `X-Forwarded-Proto` and updates request scheme.
2. `ForwardedHeaderFilter` reads the same headers again.
3. Proxy prefixes also get prepended twice.
4. WSDLs/redirects emit malformed hosts/paths or wrong client IPs get logged.

Inspect a diagnostic request in tests (never exposed publicly in production), recording:

~~~text
request.getScheme()
request.isSecure()
request.getServerName()
request.getServerPort()
request.getContextPath()
request.getServletPath()
request.getPathInfo()
request.getRequestURI()
~~~

These are values **after container/filter processing**, not raw network packet bytes. Compare them against your topology's expected public/internal mapping. Test over both internal HTTP and the public HTTPS proxy to catch double handling.

### 5.3. Trusted Proxy CIDRs and Direct Access

When using Tomcat native remote IP handling, configure the internal/trusted proxy list accurately. Avoid overly broad ranges like all of RFC1918 if untrusted workloads share the network and can reach the backend. Depending on configuration, the container may only honor headers from trusted proxies; test requests from:

- Trusted reverse proxies.
- Approved load balancer ranges.
- Unauthorized pods/workloads.
- Direct clients sending forged `X-Forwarded-Host`/`Proto`.
- Clients sending multiple conflicting forwarded headers.

Results must prove the backend honors forwarded metadata solely from the defined trust boundary. Network policies/firewalls should block direct access whenever unnecessary.

## 6. Proxy Path Rewrites and Spring-WS Servlet Mapping

A request may undergo several path transformations:

~~~text
Partner path:
  /integration/orders/v1

Ingress rewrite:
  /internal/orders/v1

Servlet context:
  /orders-soap

MessageDispatcherServlet:
  /ws/*
~~~

Public path, post-proxy path, context path, and servlet path are distinct concepts. `getRequestURI()`, `getContextPath()`, `getServletPath()`, and `getPathInfo()` are not interchangeable.

### 6.1. Managing Servlet Mapping Explicitly

In Spring-WS, `MessageDispatcherServlet` is typically mapped to a prefix such as `/ws/*`. Endpoint methods use `@PayloadRoot` to match payload QNames; the servlet path routes the request into the dispatcher, while namespace/local part selects the endpoint. Proxy path rewrites do not alter SOAP Body QNames.

Verify at minimum:

- Does the servlet mapping match the public route after proxy rewrite?
- Does the WSDL URL fall inside the servlet mapping?
- Is WSDL `soap:address` the actual invocation URL clients call?
- Are v1/v2 endpoints properly distinguished by path, namespace, or action?
- Do trailing slashes and URL-encoded paths behave consistently?
- Does the proxy strip prefixes exactly once?
- Are error/redirect paths ever generated from internal request URIs?

### 6.2. Example NGINX Location and Proxy Headers

Illustrative configuration:

~~~nginx
server {
    listen 443 ssl;
    server_name soap.example.com;

    location /integration/orders/v1/ {
        proxy_pass http://orders_soap_backend/ws/;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_connect_timeout 5s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
}
~~~

This is an **illustrative example** omitting TLS certificate directives, body limits, upstream health, WSDL routes, and other production rules. In NGINX, trailing slashes on `location` and `proxy_pass` govern URI replacement; test the exact mapping. If you want public path `/integration/orders/v1` mapped to `/ws`, verify the resulting backend URI with real requests.

`$proxy_add_x_forwarded_for` appends the client address to any existing chain; use it only if the edge already sanitized inbound headers or the topology defines a trusted chain. Otherwise, clients can spoof the start of the IP list. Choose set vs. append according to the edge's role and upstream proxies.

### 6.3. Do Not Blindly Forward Every Header

Proxies should forward only headers required for SOAP and approved policies. Specifically:

- Preserve `Content-Type`, SOAP 1.1 `SOAPAction`, and required SOAP/WS-Addressing headers.
- Preserve HTTP `Authorization` if the application handles authentication and policy permits it.
- When a gateway terminates mTLS, never trust a client-sent `X-Client-Cert`; the gateway must strip inbound values and inject verified metadata, while the backend trusts only the gateway.
- Never forward `Connection`, hop-by-hop headers, or arbitrary invalid headers.
- Support MTOM attachments if contracts use multipart; do not force every SOAP payload to plain text XML.
- Never strip WS-Security SOAP Headers; they live inside the XML Envelope stream, not HTTP headers.

## 7. Load Balancing Across Multiple Spring-WS Nodes

SOAP request-response over HTTP is normally self-contained: the client sends an Envelope, the server processes it and returns an Envelope. If an application stores session state in node memory, the load balancer may route the next request to another node and lose state. The standard operational target is **stateless application nodes**, or explicit shared state where justified.

### 7.1. Stateless Fits B2B SOAP Well

A three-node cluster:

~~~text
                    Public Load Balancer
                     /       |       \
                   Node A  Node B  Node C
                     \       |       /
                     Shared dependencies
                       ├─ Database
                       ├─ Message broker
                       ├─ Shared cache (if needed)
                       └─ Centralized secrets/key service
~~~

Every node should handle any valid request without relying on prior requests landing on that same node. Avoid keeping in local memory:

- Conversation state needed by subsequent operations.
- Idempotency records or duplicate request state.
- Authentication state existing solely on one node.
- File upload/MTOM temporary data needed by another request.
- Unpersisted workflow transaction state.

If multi-step or session state is needed, store it in shared persistence or design explicit correlation/persistence into the protocol. Sticky sessions reduce the chance of switching nodes, yet never replace persistence or failover.

### 7.2. Are Sticky Sessions Always Needed?

| Model | When Appropriate | Risks |
| --- | --- | --- |
| Non-sticky, stateless | B2B SOAP request-response with per-request auth tokens/certs. | Every node needs identical contracts/configs/security trust and shared dependencies. |
| Cookie-based sticky | Browser sessions or stateful flows genuinely needing affinity. | Failover drops sessions, load imbalance, cookie dependency. |
| Consistent routing by partner/tenant | Locality or cache affinity required. | One large partner can hot-spot a single node; routing key must be trustworthy. |
| Shared session/state store | State must span nodes. | Adds latency/availability dependency; requires TTL/consistency management. |

Machine-to-machine SOAP clients rarely need session affinity when each request carries full identity/security metadata and the backend avoids local state. When WSS4J uses replay cache/nonce/timestamp validation, ensure replay state is shared or coordinated cluster-wide; **node-local replay caches fail to catch the same message replayed to a different node**.

### 7.3. Synchronizing Security Configuration

Nodes running the same service version must stay uniform across:

- WSDL/XSD contract releases and endpoint addresses.
- SOAP 1.1/1.2 bindings, action mappings, and interceptors.
- WS-Security trust anchors, accepted signer certificates, and recipient private keys per policy.
- TLS truststores/key material and trusted proxy ranges.
- JWT issuers/audiences/keys if using HTTP bearer auth.
- Clock synchronization for WS-Security timestamp validation.
- Replay cache/nonce state if cluster-wide replay protection is required.

During certificate rotation or v2 rollouts, rolling node by node creates a window where only some nodes accept the new key/contract. Use controlled rollout overlaps or compatibility windows. Metrics should break down by version/node to spot single misconfigured backend nodes.

## 8. Timeouts, Request Sizes, and MTOM Through Proxies

SOAP payloads vary from tiny to massive. A few-KB XML request differs completely from an operation carrying hundreds of MB in MTOM attachments. Every layer needs consistent limits and aligned timeouts.

### 8.1. Design Timeouts Across the Whole Pipeline

A request traverses layered timeouts:

~~~text
Partner client connection/read timeout
    ↓
Public load balancer idle/request timeout
    ↓
WAF/API gateway request timeout
    ↓
Reverse proxy connect/send/read timeout
    ↓
Servlet/container connection and async timeout
    ↓
Application/database/broker timeout
~~~

If the app needs 45 seconds while the proxy cuts off at 30 seconds, the client errors before the server finishes. If the client times out at 20 seconds while the server takes 40 seconds, the client may retry and trigger duplicate side effects.

Principles:

- Configure connect timeouts separately from response/read timeouts.
- Outer-layer timeouts must align with inner layers; never let proxies abort before approved business budgets expire.
- Bound total request duration rather than raising timeouts endlessly.
- Database/broker/remote call timeouts must fit inside the overall request budget.
- Design idempotency/correlation before retrying side-effecting operations.
- Watch p50/p95/p99 latency, not averages alone.

### 8.2. Proxy Buffering and Streaming

Reverse proxies may buffer request bodies before forwarding to backends. Buffering stabilizes connection handling and shields backends, at the cost of memory/disk usage and initial latency on large payloads. Streaming reduces buffering, but feeds data to backends sooner and requires proper backpressure and partial-transfer handling.

With MTOM SOAP, proxies must preserve multipart MIME, boundaries, content length/chunked transfer, and size bounds. Never assume NGINX/gateways permit large attachments by default; check body size limits, buffering, temp paths, disk capacity, and timeouts.

### 8.3. Multi-Layer Payload Limits

Illustrative policy table:

| Layer | Illustrative Limit | Reason |
| --- | --- | --- |
| WAF/gateway | 20 MiB request body | Block oversized payloads at the edge. |
| Reverse proxy | 20 MiB `client_max_body_size` | Reject bodies exceeding policy. |
| Servlet/container | Connector/container request limits | Protect memory, threads, and connections. |
| Spring-WS message factory | Max payload / in-memory attachment policy | Control XML and attachment parsing. |
| Application | Business-specific field/file limits | Block transport-valid yet business-absurd payloads. |

Numbers are illustrative only. Pick limits based on contracts, MTOM usage, memory budgets, concurrent requests, and partner needs. If the proxy allows 20 MiB while the application only permits 5 MiB, document error behavior clearly and avoid uploading the entire body before rejecting.

### 8.4. SOAP XML and Attachments Need Separate Policies

**XML Envelopes** require depth/node limits plus XXE, external entity, and XML bomb defenses. **MTOM attachments** require size, count, content type, temp storage, and cleanup limits. A tiny Envelope can reference a massive attachment, so capping XML size alone is insufficient.

If a proxy/WAF parses the entire body for pattern matching, verify it does not break multipart boundaries or canonicalized/signed messages. WS-Security signature verification must run at the SOAP layer over the exact message bytes/infoset processed by the framework, untouched by proxy body rewrites.

### 8.5. Retrying After Timeouts Must Be Safe

Example:

~~~text
Client sends CreatePayment
Server records payment, but proxy times out returning response
Client does not know whether transaction succeeded
Client retries the same operation
~~~

Without an idempotency key or business uniqueness constraint, two payments may occur. Contracts should carry a semantic client request ID/idempotency key, with the server storing results and replaying the stored outcome on valid retries. Never rely on TCP connections or SOAP `MessageID` alone to ensure once-only business execution; WS-Addressing `MessageID` and idempotency semantics are separate mechanisms.

## 9. Health Checks, Readiness, and Draining

Load balancers need to know whether a node should accept new traffic. A SOAP process can be alive yet unready to serve contract or security traffic.

### 9.1. Liveness and Readiness Differ

- **Liveness:** is the process running, or deadlocked/hung enough to require a restart?
- **Readiness:** has the node loaded configs, contracts, security material, and essential dependencies to serve requests?
- **Startup probe:** gives slow-starting apps extra time before liveness probes restart them.

Never put all remote partner services into liveness checks; one flaky dependency could trigger Kubernetes to restart every node. Readiness should reflect essential prerequisites for processing SOAP requests safely.

### 9.2. Readiness for Spring-WS

A node may be unready when:

- Keystore/truststore has not loaded or certificates violate policy.
- WSDL/XSD contract artifacts have not loaded.
- JAXB marshallers/contexts have not initialized.
- Essential databases/brokers are unreachable per availability policy.
- Security config lacks key aliases or cannot reach the HSM.
- Migrations/startup tasks have not completed.
- The node is draining for shutdown.

Health indicators should avoid executing live business SOAP calls or printing sensitive data. Never expose detailed Actuator health endpoints to the public Internet; if a public health endpoint exists, expose minimal status only.

### 9.3. Graceful Shutdown and Connection Draining

During rolling deployments:

1. Mark the node unready so load balancers stop routing new requests.
2. Give in-flight requests time to complete within the grace period.
3. Close connections and worker threads via container lifecycle.
4. Terminate only after draining finishes or the deadline expires.
5. Track active requests and shutdown-related errors.

SOAP calls can run long due to partner batches or large attachments. Killing a node mid-deploy gives clients connection resets that trigger retries. Align termination grace periods with max request processing times and client retry policies.

### 9.4. Keep Health Endpoints Separate from SOAP Endpoints

Separate paths cleanly:

~~~text
SOAP:
  /ws/orders.wsdl  (GET contract)
  /ws             (POST SOAP)

Operations:
  /actuator/health/liveness
  /actuator/health/readiness
  /actuator/metrics
~~~

Protect Actuator paths via network policies and authentication. Never let public WAFs accidentally expose detailed health/metrics, environment variables, build metadata, or certificate details. Load balancer probes must target the right health path with agreed readiness semantics.

## 10. Observability: Tracking Proxies, SOAP Endpoints, and Individual Nodes

When a partner reports a SOAP error, the first questions are whether the request reached the application, which node handled it, which WSDL the partner used, and whether the error came from HTTP, Spring-WS, or business logic. Logging only application exceptions without cross-layer request correlation makes it hard to tell a proxy rewrite error from a backend SOAP Fault.

### 10.1. Correlation IDs Across Proxies and Applications

Use a gateway-generated request ID, or an application-generated one if inbound IDs are untrusted. Policy:

- Gateway generates/overwrites correlation IDs using a validated format.
- Proxies forward that ID to the backend.
- Application attaches the ID to MDC/log context and response headers if policy permits.
- Clients may send their own business correlation ID in a SOAP Header; keep it distinct from the HTTP request ID.
- Never use correlation IDs as authentication tokens or idempotency keys unless explicitly defined by the contract.

Sample log entry:

~~~text
timestamp=2026-11-27T10:00:00+07:00
requestId=gw-8f123
partnerId=partner-a
contractVersion=v2
publicHost=soap.example.com
publicProto=https
backendNode=orders-soap-2
method=POST
servletPath=/ws
httpStatus=200
soapOperation=CreateOrder
durationMs=84
~~~

These values are illustrative. Log only necessary, permitted metadata; never log full SOAP Bodies, bearer tokens, WS-Security UsernameTokens, private certificate material, or personal data.

### 10.2. Metrics to Monitor

| Metric | Useful Labels | Issues Detectable |
| --- | --- | --- |
| Request count | contract version, operation, partner, node, status | Traffic spikes or a node receiving zero traffic. |
| HTTP status count | route, status, gateway/backend | Rising 404/413/502/503/504. |
| SOAP Fault count | Fault code/category, operation, version | Validation/security/business error spikes. |
| Latency p50/p95/p99 | operation, node, version | Timeouts and tail latency. |
| Payload/attachment bytes | operation, partner, version | Abnormal MTOM volume or oversized payloads. |
| Active requests/connections | node, listener | Thread/connection saturation. |
| Queue/database latency | dependency | Downstream slowdowns stretching SOAP requests. |
| WSDL retrieval/version count | contract version, environment | Partners still fetching old contracts or stale caches. |
| Certificate expiry/rotation status | alias purpose, partner | Upcoming expirations or rotation issues. |
| Replay/duplicate detection | partner, version | Abnormal retries or replay attempts. |

Watch **cardinality**: never put every request ID, raw user ID, or full `SOAPAction` into Prometheus labels if it explodes time series. Keep high-cardinality identifiers in logs/traces and bounded enums in metric labels.

### 10.3. Distinguishing Edge Failures from Application Failures

| HTTP Response | Likely Origin | Evidence to Check |
| --- | --- | --- |
| 400 / 415 | Gateway, proxy, or SOAP HTTP binding | `Content-Type`, SOAP 1.1/1.2, body limits. |
| 401 / 403 | WAF, gateway, Spring Security | AuthN/AuthZ, mTLS mapping, request IDs, and filter logs. |
| 404 | Ingress route, context path, servlet mapping | Public/backend URIs, rewrite rules. |
| 413 | WAF/reverse proxy/container | Body size, MTOM limits, multipart handling. |
| 502 | Proxy failed to connect or backend closed connection | Upstream health, DNS, port, internal TLS. |
| 503 | Load balancer has no healthy nodes or app unavailable | Readiness, deployment status, capacity. |
| 504 | Gateway/proxy upstream timeout | Timeout budgets, server duration, retries. |
| 500 SOAP Fault | Application/Spring-WS processing | Fault code/detail, endpoint exception mapping. |

An HTTP status alone does not identify the failing layer. Correlate request IDs across gateway, proxy, and backend logs at the exact timestamp.

### 10.4. Cross-Layer Tracing

~~~text
partner request
  └─ edge / gateway
      └─ load balancer / ingress
          └─ Spring servlet filter chain
              └─ Spring-WS message dispatch
                  └─ endpoint / WSS4J / JAXB
                      └─ application service
                          ├─ database
                          └─ downstream service
~~~

Not every load balancer emits OpenTelemetry spans. You may only have traces at the gateway and application. Ensure `traceparent` and correlation headers are allowlisted and sanitized; never treat caller-supplied trace IDs as authenticated identity.

## 11. TLS, mTLS, and Certificate Identity Through Proxies

TLS termination shapes how the backend identifies peers and how the SOAP service authenticates partners.

### 11.1. Client Certificate Termination at the Gateway

When a gateway terminates mTLS:

~~~text
Partner -- mTLS --> Gateway -- HTTP/TLS --> Spring-WS
~~~

The backend **no longer sees the partner's TLS peer certificate** on its direct socket; it sees only the proxy's certificate if proxy-to-backend also uses mTLS. To pass partner identity to the backend, the gateway must:

- Validate client certificate chain, validity, revocation, and policy before forwarding.
- Strip any caller-supplied inbound headers with the same names.
- Inject identity metadata in an agreed format.
- Protect gateway-to-backend hops with authenticated channels and network controls.
- Have the backend trust metadata strictly from the authenticated gateway, never from direct requests.
- Maintain an audit trail linking gateway-verified partner identity and request ID.

Headers like `X-Client-Cert` or `X-SSL-Client-DN` are **never inherently trustworthy** by name. Trust depends on gateway stripping/setting, authenticated hops, and access controls. If the backend must verify the mTLS peer itself, use TLS passthrough or re-encryption with a vetted client-certificate forwarding design; never confuse the gateway's certificate with the partner's.

### 11.2. WSS4J Message Signatures Are Independent of TLS Peers

A partner may sign the SOAP Body using a WS-Security certificate while the gateway terminates mTLS. These two identities can differ and serve distinct purposes:

- TLS client certificates prove transport-connection peer identity.
- WS-Security signatures prove the message was signed by the private key matching the signer certificate and signed parts are intact.

Never skip WSS4J signature verification simply because the gateway verified mTLS; conversely, never treat a SOAP Signature as proof of a secure TLS link. Authorization can bind both identities per policy.

### 11.3. Preserve Host and SNI

TLS handshakes use SNI to pick endpoint certificates. After TLS termination, the proxy must pass the right `Host`/authority to the backend per routing policy. Keep public host consistent across:

- The DNS hostname partners connect to.
- TLS certificate SANs.
- HTTP `Host`/`:authority`.
- Forwarded host used by the backend to render WSDLs.
- Hostname appearing in WSDL `soap:address`.

With multiple public domains, test each hostname because ingress may select different certificates or routes per SNI/`Host`.

## 12. Testing Public Endpoint Topology and WSDL

Unit testing `DefaultWsdl11Definition` does not prove external partners see the right address. Test through the production-like path.

### 12.1. Test WSDL from the Public Hostname

Download the WSDL via the public entry point:

~~~bash
curl --fail --silent --show-error \
  'https://soap.example.com/integration/orders/v1/orders.wsdl' \
  -o orders-public.wsdl
~~~

Inspect `soap:address`:

~~~bash
grep -n 'soap:address' orders-public.wsdl
~~~

Expectation: the URL uses `https://soap.example.com/...` with the exact public path, containing no `orders-soap.internal`, `localhost`, private IPs, or unintended HTTP schemes.

For SOAP 1.2, the WSDL uses the SOAP 1.2 extension namespace/address element. Verify every published port and binding rather than grepping one address and stopping.

### 12.2. Integration Test Matrix

| Case | Request Path / Topology | Expected Result |
| --- | --- | --- |
| Public happy path | Partner → HTTPS LB → proxy → node | Contract-compliant SOAP response. |
| WSDL retrieval | Public GET WSDL | `soap:address` matches public hostname/path/scheme. |
| Direct backend blocked | External caller tries backend host/port | Connection blocked/unreachable. |
| Forged forwarded host | Client sends `X-Forwarded-Host: attacker.example` | Edge strips/overwrites; WSDL does not reflect forged host. |
| Forged forwarded proto | Client sends `X-Forwarded-Proto: http` | Edge normalizes from TLS connection; backend sees right scheme. |
| Path rewrite | Public prefix → internal servlet path | Dispatcher routes request; WSDL still publishes public URL. |
| SOAP 1.1 | `text/xml` + `SOAPAction` per binding | Hits SOAP 1.1 endpoint/binding cleanly. |
| SOAP 1.2 | `application/soap+xml` | Hits SOAP 1.2 binding without proxy 415. |
| MTOM | Multipart request per contract | Boundaries/attachments intact; size policy enforced. |
| Large body | Body exceeds limit | 413 or contracted fault; node does not OOM. |
| Long operation | Request within timeout budget | Not cut short by LB/proxy. |
| Upstream node failure | Node unhealthy | LB stops routing to it; healthy nodes serve traffic. |
| Rolling deployment | Node draining | Active requests drain; new requests hit ready nodes. |
| WS-Security | Signature/timestamp per policy | Signed SOAP parts unmodified by proxy. |
| mTLS | Valid/invalid client cert | Gateway/backend enforce trust policy cleanly. |
| Response URLs | Redirects/faults/errors | Contain no internal hostnames or paths. |

### 12.3. Testing Forged Headers Outside the Proxy

In staging, send a request with forged headers:

~~~bash
curl --include \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  'https://soap.example.com/integration/orders/v1/orders.wsdl'
~~~

The public endpoint must still return WSDL with `soap.example.com` and HTTPS. Run this test only against authorized domains/environments. If the WSDL switches to the attacker host, proxy or backend trust configuration is insecure.

### 12.4. Testing Multi-Node Behavior and Failover

Send a batch of requests through the public load balancer and observe which nodes handle them (via internal logs/traces). Verify:

- Every node publishes identical contracts, addresses, and policies.
- No node holds stale truststores or outdated WSDLs.
- Taking down one node routes new requests to healthy nodes.
- In-flight requests drain according to policy.
- Retries never create duplicate business side effects.
- Replay protection and idempotency work across the cluster.

Never leak internal backend hostnames/identities in public responses to reveal which node handled a request. Use internal telemetry or staging-only debug headers.

## 13. Troubleshooting Reverse Proxies and WSDL Addresses

| Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| WSDL contains `http://` despite public HTTPS | TLS terminates at proxy, but forwarded proto is unhandled or overwritten. | Forwarded headers, Boot strategy, container request scheme. |
| WSDL contains internal hostname | `locationUri` unconfigured or transform uses internal request host. | Inspect `soap:address`; verify public address and proxy metadata. |
| WSDL contains internal port `8080` | Backend derives address from internal server port. | `X-Forwarded-Port`, forwarded strategy, static `locationUri`. |
| WSDL path duplicates prefix | Proxy rewrite and forwarded prefix both applied twice. | Pre/post-rewrite paths, context path, servlet mapping. |
| Partner fetches WSDL fine, POST gives 404 | WSDL GET route differs from SOAP POST route or address is wrong. | Test `soap:address` and POST via public path. |
| 502 Bad Gateway | Wrong upstream DNS/port/TLS or backend dropped connection. | Proxy upstream logs, health, network/DNS, internal TLS. |
| 503 Service Unavailable | No healthy backends left or readiness false. | LB health checks, node startup, dependency readiness. |
| 504 Gateway Timeout | Proxy/LB timeout shorter than processing time. | Per-layer timeout budgets, p95/p99, downstream calls. |
| 413 Request Entity Too Large | Body/MTOM exceeded gateway/proxy/container limits. | Synchronized body limits, attachment policy, WAF. |
| SOAP 1.1 works, SOAP 1.2 gives 415 | Proxy/content-type rules or binding lacks support. | `Content-Type`, SOAP 1.2 media type, WSDL binding. |
| WS-Security signature fails through proxy | Proxy/WAF modified body/headers or MIME payload. | Capture messages on both sides, compression/normalization, MTOM. |
| Client IP is always the proxy IP | Remote address unhandled or logs read the wrong field. | Trusted proxy config, `X-Forwarded-For` chain. |
| Client IP shows attacker-supplied value | Backend trusts forwarded headers from untrusted source. | Edge strip/overwrite, backend ACLs, direct access. |
| Backend sees gateway cert for mTLS | TLS terminates at gateway. | Define trust boundaries; build authenticated identity forwarding. |
| WSDL returns varying hosts per fetch | Dynamic transform trusts unsanitized `Host`/forwarded headers. | Host allowlist, proxy sanitization, static `locationUri`. |
| One node serves a different WSDL | Artifact/config drift across nodes. | Contract checksums, config versions, rollout state. |
| Failover creates duplicate transactions | Client retries on timeout/reset on non-idempotent operation. | Idempotency keys, request ledgers, retry contracts. |

### 13.1. Step-by-Step Investigation Procedure

~~~text
1. Fetch the WSDL from the public URL and save it verbatim.
2. Inspect every soap:address/service port/binding, not just one endpoint.
3. Send a SOAP POST to the exact address published in the WSDL.
4. Trace public URL, proxy route, internal URI, and backend node.
5. Compare forwarded host/proto/port/prefix against trusted proxy settings.
6. Inspect servlet context path, servlet path, pathInfo, and request URI after filters.
7. Examine response status/body to distinguish gateway, HTTP security, and SOAP Fault.
8. Check TLS/SNI/SAN, mTLS identity, WSS4J policy, and signed message parts.
9. Compare timeout/size limits against operation latency and MTOM sizes.
10. Re-test across failover and verify direct/forged-header access is blocked.
~~~

Never change proxy rewrites, forwarded strategies, WSDL `locationUri`, and servlet mappings simultaneously without isolated tests. Change one layer at a time, capture before/after WSDLs, and verify client behavior.

## 14. Scenario Exercises with Suggested Answers

### Scenario A — WSDL Publishes an Internal Hostname

A partner downloads the WSDL, but `soap:address` says `http://orders-soap:8080/ws`. The partner cannot resolve the hostname.

**Answer:** That is an internal service address. Set a per-environment public `locationUri`, or enable WSDL transformation only after trusted forwarded host/proto/path are configured. Always test the WSDL via the public route, never directly against a node.

### Scenario B — Public HTTPS Yet WSDL Emits HTTP

The load balancer terminates TLS and forwards HTTP to Spring-WS. The app sees scheme HTTP.

**Answer:** Configure the proxy to set forwarded proto, enable the right Spring Boot forwarded-header strategy or native container support, and trust only approved proxies. Verify `request.isSecure()`/`getScheme()` after processing. For a single stable public host, a static `locationUri` is the simplest fix.

### Scenario C — Attacker Spoofs `X-Forwarded-Host`

The backend exposes its internal port to both the proxy and an untrusted network. A caller sends `X-Forwarded-Host: attacker.example` and the WSDL returns the attacker's address.

**Answer:** The edge must strip/overwrite inbound forwarded headers; block direct backend access with firewalls/network policies; restrict trusted proxies. Where appropriate, configure a static public hostname or host allowlist.

### Scenario D — SOAP POST Returns 404 After Rewrite

The WSDL publishes `/integration/orders/v1`, the proxy rewrites to `/orders-soap/ws`, yet the servlet is mapped to `/soap/*`.

**Answer:** Mappings do not match. Reconcile public path, proxy rewrite, context path, and servlet mapping. Fix the mismatched side per the intended topology, then test both WSDL GET and SOAP POST against the public URL.

### Scenario E — Rolling Deployment Drops Requests

The load balancer sends a request to a shutting-down node; the client gets a reset and retries, creating the order twice.

**Answer:** Readiness must remove the node from traffic before shutdown; use connection/request draining and an adequate termination grace period. The contract needs an idempotency key or uniqueness constraint so retries do not create duplicates.

### Scenario F — WSS4J Replay Protection Desyncs Across Nodes

Nodes A and B maintain separate local replay caches. An attacker replays a signed SOAP message and the retry lands on the other node.

**Answer:** Sticky sessions are not reliable replay protection. Use a shared/distributed replay cache or cluster-wide replay detection mechanism, synchronize clocks, and test replaying the same message across multiple nodes.

### Scenario G — MTOM Fails with 413 at the Proxy

The XML Envelope is tiny, yet a 30 MiB attachment gets rejected with 413 by the proxy before reaching the application.

**Answer:** Inspect body-size limits across WAF, load balancer, reverse proxy, container, and Spring-WS message factory. Align limits with the contract, verify multipart handling/temp storage, and keep resource-protecting bounds in place.

### Scenario H — mTLS at Gateway, Backend Cannot See Partner Cert

The gateway terminates mTLS and opens an internal HTTP connection to Spring-WS. The app only sees the gateway's address.

**Answer:** The backend no longer has the partner's original peer certificate. If identity is needed, the gateway must validate the cert and forward sanitized metadata over an authenticated hop; the backend trusts only the gateway. Never treat client-supplied headers as cert proof.

### Scenario I — Proxy Returns 504 While Server Still Completes

The client retries after 504 and creates duplicate side effects.

**Answer:** Align timeout budgets with real latency and configure an appropriate proxy timeout. Design idempotency for lost responses after business commits. Monitor server completions occurring after client timeouts.

### Scenario J — WSDL Differs Across Nodes

Node 1 publishes `/v1` while Node 2 changed `soap:address` to `/v2`; the load balancer causes partners to fetch two different contract addresses randomly.

**Answer:** Keep contract artifacts and configs uniform across all nodes in a pool. Never mix v1/v2 deployments under one pool without routing/version boundaries. Use contract checksums/internal health metadata to detect drift.

## 15. Production Deployment Checklist

| Item | Pass Criteria |
| --- | --- |
| Public DNS/hostname | Partners resolve the hostname cleanly and TLS SANs match. |
| Public WSDL URL | Fetchable via public route without leaking internal hostnames. |
| `soap:address` | Accurate scheme/host/port/path; clients invoke the published address. |
| WSDL bindings | Every SOAP 1.1/1.2 port/binding carries a valid address. |
| XSD imports | Resolve artifacts properly without internal URLs or mutable schemas. |
| TLS termination model | Explicit choice of terminate, passthrough, or re-encryption with clear trust boundaries. |
| Forwarded headers | Edge strips/overwrites inbound values and injects verified metadata. |
| Trusted proxy ranges | Backend trusts only explicitly identified proxies/load balancers. |
| Forwarded strategy | `NONE`/`NATIVE`/`FRAMEWORK` matches version without double processing. |
| Host allowlist | WSDLs/redirects never derived from untrusted `Host` headers. |
| Path rewrites | Public prefix, proxy URI, context path, and servlet mapping tested end-to-end. |
| `SOAPAction`/content type | SOAP 1.1/1.2 headers preserved per binding. |
| MTOM/body limits | Consistent limits across WAF, proxy, container, and app. |
| Timeout budgets | Client/LB/proxy/app/dependency timeouts align with p95/p99 and idempotency. |
| Load balancing | Stateless nodes or explicit shared state; no sticky sessions unless justified. |
| Replay protection | Cache/nonce/timestamp policy operates cluster-wide. |
| Security config | Truststores, keys, WSS4J policies, JWT/mTLS configs identical across nodes. |
| Health/readiness | LB routes only to ready nodes; Actuator endpoints protected. |
| Graceful shutdown | Active requests drain before termination; grace period matches operation durations. |
| Observability | Request IDs, partner/version/operation/node metrics, and safe logs. |
| Failover | Node loss does not drop service; retries create no duplicates. |
| Public integration tests | WSDL GET, SOAP POST, forged headers, TLS, MTOM, and failover verified. |
| Change management | WSDL/config/proxy changes reviewed with planned rollout and rollback. |

### 15.1. Pre-Onboarding Runbook for New Partners

1. Fetch the WSDL from the target environment's public hostname.
2. Verify all `soap:address` elements, ports, bindings, and XSD imports.
3. Generate a client stub from that artifact in a partner-compatible environment.
4. Call a safe or sandbox SOAP operation.
5. Trace the request ID across gateway, proxy, and application.
6. Confirm partner certificate/authentication identity maps accurately.
7. Test SOAP Fault handling with a controlled invalid payload.
8. Trigger node failover and verify request retries/idempotency.
9. Archive the contract checksum, endpoint, certificate fingerprint, and certification results.
10. Enable production traffic only after partner owner and service owner sign off.

## 16. References and Usage Guidance

- **IETF — [RFC 7239: Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)**: standardizes proxy metadata such as `for`, `by`, `host`, `proto`.
- **Spring Boot — [How-to: Use Behind a Proxy Server](https://docs.spring.io/spring-boot/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server)**: forwarded headers, native/framework strategies, and embedded server behavior.
- **Spring Framework — [ForwardedHeaderFilter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html)**: Servlet-layer forwarded header handling and trust boundary notes.
- **Spring Web Services — [Reference Documentation 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)**: `MessageDispatcherServlet`, WSDL publication, and transforming WSDL locations.
- **Spring Web Services — [DefaultWsdl11Definition API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/wsdl/wsdl11/DefaultWsdl11Definition.html)**: WSDL definition, schemas, target namespace, and location URI.
- **NGINX — [Reverse Proxy Guide](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/)**: `proxy_pass`, headers, and upstream routing.
- **NGINX — [HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html)** and **[Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)**: URI mapping, body limits, buffering, timeouts, and proxy headers.
- **Kubernetes — [Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)**: startup, liveness, and readiness semantics.
- **OpenTelemetry — [Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)**: propagating trace context across services via headers.

Spring Boot property names, servlet/container integration, and NGINX directives can change across versions. Verify docs/Javadocs for your exact deployed versions, especially forwarded-header strategies and path rewriting. Configuration snippets in this lesson are starting points to validate in your real topology, not turnkey production files.

### Key Takeaways

- **Public SOAP addresses differ from internal backend addresses.** WSDLs must publish the endpoint partners actually reach, never internal hostnames or container ports.
- `soap:address` can be set statically via `DefaultWsdl11Definition.setLocationUri` or transformed per request via `MessageDispatcherServlet.setTransformWsdlLocations(true)`. Dynamic transformation is safe only when forwarded host/proto/path come from a trusted proxy.
- **Forwarded headers are security-sensitive routing data.** Edges must strip/overwrite caller values; backends must allowlist trusted proxies and block unwanted direct access.
- Pick one forwarded-header mechanism (`NONE`, `NATIVE`, `FRAMEWORK` per your Spring Boot version); avoid double processing and verify scheme/host/port/path after filters/containers.
- Load balancing works best when SOAP nodes are stateless or use explicit shared state. Replay caches, security configs, WSDLs/XSDs, and certificate trust must stay consistent across the cluster.
- Timeouts, body sizes, and MTOM limits must align across client, LB, proxy, servlet, and application. Retrying after timeouts requires idempotency to avoid duplicate side effects.
- Readiness probes and graceful draining prevent deployments/failovers from routing new requests to unready or shutting-down nodes.
- **Testing from the public route is mandatory:** fetch the WSDL, verify every `soap:address`, send SOAP POSTs, test forged forwarded headers, and test SOAP 1.1/1.2, MTOM, mTLS, and node failover.
