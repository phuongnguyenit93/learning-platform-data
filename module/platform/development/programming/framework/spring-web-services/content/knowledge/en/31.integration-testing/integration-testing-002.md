# Verifying WSDL URLs, XSD Imports, and Service Addresses After Deployment

## 1. Why a Working Endpoint Does Not Prove the WSDL Is Published Correctly

In the **SPRING_WEB_SERVICES** module, SOAP services are built contract-first: XSD defines data structures, WSDL describes operations/messages/bindings/service ports, JAXB maps XML–Java, and Spring-WS implements the endpoint/client. When deploying to an application server, container, reverse proxy, or ingress, the public URL that consumers need to use may differ from the internal URL the application listens on.

An endpoint might return SOAP responses when called directly inside the cluster while the public WSDL still contains a localhost address, HTTP instead of HTTPS, a missing context path, or the wrong host or port. The root WSDL might download successfully while an XSD imported via a relative path returns 404. A schema import might resolve in the dev environment but fail after deployment because the base URL, proxy rewrite, or resource packaging differs.

This lesson focuses on three interconnected checks:

1. **WSDL publication URL:** consumers can access the WSDL via its official published address.
2. **XSD import/include closure:** all schema dependencies resolve and contain valid content.
3. **Service endpoint address:** `soap:address`/`wsa:Address` in the contract points to an address that is actually callable after deployment.

Do not stop at an HTTP 200 on the WSDL. Download the entire dependency graph, validate the contract, read the endpoint address, and execute a SOAP smoke test over the actual public network path.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the WSDL retrieval URL from the SOAP service endpoint URL.
2. Analyze WSDL service/port/binding and `soap:address`.
3. Detect localhost, private hosts, wrong scheme, port, context path, and proxy prefix.
4. Fully resolve WSDL imports, XSD import/include/redefine, and relative locations.
5. Understand base URI and relative URL resolution rules.
6. Configure Spring-WS WSDL publication and verify URLs after deployment.
7. Check the impact of reverse proxies, ingress, and forwarded headers.
8. Use an XML catalog/offline artifacts when building or testing without network access.
9. Build deployment smoke tests for WSDL, XSD, and SOAP operations.
10. Diagnose DNS, TLS, routing, content type, schema, and environment drift errors.

## 2. Distinguishing Three Types of URLs

A deployment may involve at least three different addresses:

| URL | Role | Illustrative Example |
|---|---|---|
| WSDL retrieval URL | Download the contract XML | https://api.example.test/soap/orders.wsdl |
| XSD dependency URL | Download imported/included schemas | https://api.example.test/soap/schemas/orders.xsd |
| SOAP endpoint URL | Send SOAP POST | https://api.example.test/soap/orders |

These URLs may share a host/path prefix, but they are not necessarily identical. The WSDL URL is typically a GET address for consumers to fetch the contract; the SOAP endpoint is the POST address declared in the service port/binding.

### 2.1. The WSDL URL Is Not Necessarily the Endpoint URL

A consumer might download the WSDL from:

~~~text
https://gateway.example.test/contracts/orders?wsdl
~~~

but send SOAP requests to:

~~~text
https://gateway.example.test/services/orders
~~~

This is a valid pattern if the WSDL `soap:address` points to the SOAP endpoint. Do not configure the client to POST to the WSDL URL just because both belong to the same service.

### 2.2. Endpoint URL in the WSDL

WSDL 1.1 can declare the HTTP address in the service port section:

~~~xml
<wsdl:service name="OrdersService">
  <wsdl:port name="OrdersSoap11" binding="tns:OrdersSoap11Binding">
    <soap:address
        location="https://api.example.test/soap/orders"/>
  </wsdl:port>
</wsdl:service>
~~~

For SOAP 1.2, the binding can use `soap12:address`. Consumers generated from the WSDL typically use this address as the default endpoint, although many clients allow overriding it via configuration.

### 2.3. Public URL and Internal URL

Example deployment behind a reverse proxy:

~~~text
Consumer
  -> https://partner.example.com/integration/soap/orders
  -> Reverse proxy / ingress
  -> http://orders-service:8080/soap/orders
  -> Spring-WS MessageDispatcherServlet
~~~

The public WSDL must expose a URL reachable by the consumer, whereas the upstream address is an internal detail. Do not let the public contract accidentally leak internal service DNS or container hostnames.

## 3. Reading the WSDL to Identify the Service Address

WSDL 1.1 typically has the following components:

- `types`: schema definitions or XSD imports.
- `message`: input/output/fault data.
- `portType`: abstract operations.
- `binding`: SOAP version, style/use, `SOAPAction`, and wire protocol.
- `service`: one or more ports.
- `port`: concrete binding and endpoint address.

### 3.1. A Simplified WSDL

~~~xml
<definitions
    xmlns="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1">

  <service name="OrdersService">
    <port name="OrdersSoap11" binding="tns:OrdersSoap11Binding">
      <soap:address
          location="https://api.example.test/soap/orders"/>
    </port>
  </service>
</definitions>
~~~

This is only an illustrative fragment; a WSDL can have multiple services/ports/bindings. The consumer must select the right port matching the supported SOAP version and policy.

### 3.2. Multiple Ports

A service may publish both SOAP 1.1 and SOAP 1.2 ports, or multiple endpoint addresses for different bindings. A smoke test should not merely search for the first element with local name `address`. Select the exact QName:

- `{http://schemas.xmlsoap.org/wsdl/soap/}address` for SOAP 1.1.
- `{http://schemas.xmlsoap.org/wsdl/soap12/}address` for SOAP 1.2.

### 3.3. soap:address and WSDL Retrieval Location Differ

The WSDL retrieval URL is the URL for downloading the document. The `soap:address` location is the endpoint that receives SOAP messages. The WSDL may be hosted in a contract registry/CDN while the endpoint sits on a different gateway.

### 3.4. Address Must Match the Binding

If a port uses a SOAP 1.2 binding, a consumer calling the endpoint configured only for SOAP 1.1 will not be compatible merely because the URL is the same. Verify the binding QName, address, SOAP version, and HTTP `Content-Type`.

## 4. How Spring-WS Publishes WSDL

Spring-WS typically publishes WSDL via servlet mapping and endpoint definitions. In a contract-first setup, the application can use `DefaultWsdl11Definition` and `XsdSchema` to expose the WSDL from XSD resources.

Simplified Java configuration example:

~~~java
@Bean(name = "orders")
public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
    DefaultWsdl11Definition definition =
        new DefaultWsdl11Definition();

    definition.setPortTypeName("OrdersPort");
    definition.setLocationUri("/soap/orders");
    definition.setTargetNamespace("urn:example:orders:v1");
    definition.setSchema(ordersSchema);

    return definition;
}

@Bean
public XsdSchema ordersSchema() {
    return new SimpleXsdSchema(
        new ClassPathResource("xsd/orders.xsd")
    );
}
~~~

With an appropriate servlet mapping, the resource can be published at a WSDL URL following Spring-WS conventions, such as the servlet path plus the bean name and WSDL suffix. Conventions depend on version/configuration; verify with an HTTP request in the deployed environment rather than inferring from the bean name.

### 4.1. What Is locationUri?

`locationUri` is typically the URI path used to generate `soap:address` in the generated/published WSDL. It does not necessarily have to be a full URL with scheme/host. In a deployment behind a proxy, the path must match public routing and how Spring-WS constructs the service address.

### 4.2. DefaultWsdl11Definition and XSD Schema

The generated WSDL may depend on how Spring-WS infers operations/messages from schema element names and naming conventions. When changing schema/bean settings, inspect the actual published WSDL instead of only reviewing the Java configuration.

### 4.3. Static WSDL and Generated WSDL

You can publish a static WSDL file or a generated WSDL. Static artifacts provide strong control over contract identity, though addresses/imports must be updated per environment or managed with a policy/catalog/placeholder strategy. Generated WSDLs are more flexible, though they can depend on the request context and proxy headers. Choose a clear management approach and version the contract.

## 5. Context Path, Servlet Mapping, and Application Base Path

An internal endpoint might live at:

~~~text
http://orders-service:8080/soap/orders
~~~

while the public path is:

~~~text
https://partner.example.com/platform/integration/soap/orders
~~~

Contributing factors include:

- Servlet mapping of `MessageDispatcherServlet`.
- Application context path.
- Reverse proxy path prefix/rewrite.
- Ingress route.
- API gateway base path.
- Container port mapping.
- Deployment environment profile.

### 5.1. Servlet Mapping

If `MessageDispatcherServlet` is mapped to `/soap/*`, the endpoint URL will differ when the app has context path `/orders-app`. Check the full path after deployment, not just the servlet mapping in isolation.

### 5.2. Proxy Path Rewrite

A proxy might receive `/integration/soap` and forward `/soap`. If the WSDL generates an address based on internal info or the forwarded path is not handled properly, consumers will see a URL missing `/integration` or containing an internal path.

### 5.3. Trailing Slash

URLs ending with a slash versus without a slash may be routed differently depending on the proxy/server. Relative imports can also resolve differently when the base URI is a directory versus a file URL. Standardize the convention and test the exact production path.

## 6. Reverse Proxy, Ingress, and Forwarded Headers

When an application runs behind a TLS-terminating reverse proxy, the app may see only internal HTTP while callers use public HTTPS. If the WSDL is generated from the request context, incorrect forwarded headers can produce a `soap:address` with the wrong scheme/host/port.

Common forwarded metadata:

- `Forwarded`: RFC 7239 standardized header.
- `X-Forwarded-Proto`: external scheme.
- `X-Forwarded-Host`: external host.
- `X-Forwarded-Port`: external port.
- `X-Forwarded-Prefix`: prefix used by some proxy conventions.

These headers are trustworthy only when stripped/overwritten by a trusted proxy. Never let a client send an arbitrary `X-Forwarded-Host` to dictate the published URL; if the app trusts unvalidated headers, it can enable host injection or link poisoning.

### 6.1. Checking the Proxy Chain

Verify:

1. The proxy strips client-supplied forwarded headers.
2. The proxy sets values based on the received request.
3. The app only trusts configured proxy hops/addresses.
4. Host/scheme/port/prefix are preserved accurately through the chain.
5. The public WSDL does not return a private host, internal port, or HTTP downgrade.

### 6.2. Do Not Fix URLs with Arbitrary String Replacement

Replacing hostnames or schemes in the WSDL after generation can break XML escaping, port selection, SOAP 1.2 addresses, or imported links. If rewriting is needed, use a configuration/framework-aware strategy or an explicit public base URL.

### 6.3. Testing Host Injection

Send a request with a spoofed `Host`/`X-Forwarded-Host` from a test environment. The WSDL must not publish an address using an arbitrary host if the request did not pass through a trusted proxy. Do not run this test against a public production service without an approved test plan.

## 7. WSDL Import and XSD Import/Include: Dependency Closure

A WSDL/XSD does not have to be a single file. A WSDL can import another WSDL; WSDL `types` can import XSDs; an XSD can import, include, or redefine other schemas.

WSDL example:

~~~xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:v1">

  <wsdl:types>
    <xs:schema>
      <xs:import
          namespace="urn:example:common:v1"
          schemaLocation="schemas/common.xsd"/>
      <xs:import
          namespace="urn:example:orders:v1"
          schemaLocation="schemas/orders.xsd"/>
    </xs:schema>
  </wsdl:types>
</wsdl:definitions>
~~~

### 7.1. import and include

- `xs:import` is used to reference a schema with a different target namespace (or a no-namespace schema per rules).
- `xs:include` merges a schema with the same target namespace or a chameleon schema per XSD rules.
- `xs:redefine` has advanced semantics and can affect type/group definitions.
- `wsdl:import` references other WSDL definitions, typically with a matching namespace.

Do not replace `import` with `include` just because a URL downloads; the namespace/schema composition relationship must be valid.

### 7.2. Relative schemaLocation

If the WSDL is downloaded from:

~~~text
https://api.example.test/contracts/orders.wsdl
~~~

and `schemaLocation` is:

~~~text
schemas/orders.xsd
~~~

then the relative URL is resolved against the base URI of the document containing the reference, typically resolving to:

~~~text
https://api.example.test/contracts/schemas/orders.xsd
~~~

If the WSDL is fetched via another URL or a proxy rewrites the path, the resolved URL can change.

### 7.3. Query Strings and Redirects

When a WSDL URL has a query string like `?wsdl` or redirects to a canonical URL, the base URI used to resolve relative imports must be verified according to the actual URI after redirects/parser behavior. Do not assume relative links will resolve against the SOAP endpoint URL.

### 7.4. Nested Imports

`orders.xsd` can import `common.xsd`; `common.xsd` can import `money.xsd`. You must recursively fetch/resolve the entire dependency closure, not just one level.

## 8. URI Resolution Rules and Common Pitfalls

Several location forms:

| schemaLocation | Base URI | General Result |
|---|---|---|
| `schemas/orders.xsd` | `https://host/contracts/orders.wsdl` | `/contracts/schemas/orders.xsd` |
| `../shared/common.xsd` | `https://host/contracts/orders.wsdl` | `/shared/common.xsd` |
| `/schemas/common.xsd` | `https://host/contracts/orders.wsdl` | `/schemas/common.xsd` |
| `https://schema.example.test/common.xsd` | Any | Absolute URL kept as-is |
| `file:/.../common.xsd` | Local file base | Local resource, requires policy permission |

These illustrate URI resolution; exact handling follows RFC 3986/XML parser/catalog and the final document base URI.

### 8.1. Case Sensitivity

URL paths on many web servers are case-sensitive. `orders.xsd` differs from `Orders.xsd`. Run tests on Linux/containers because a Windows development filesystem may miss this difference.

### 8.2. File Not Packaged

An XSD may exist in the source tree but be omitted from the JAR/WAR or placed on the wrong classpath. A passing local build does not prove the deployed artifact contains the resource. Inspect the artifact and make public requests after deployment.

### 8.3. Internal Import URLs

The WSDL might expose `http://orders-service:8080/internal/common.xsd`. External consumers cannot resolve private DNS. Replace with relative public resources or versioned contract hosting/catalog.

### 8.4. Import Namespace Mismatch

The imported XSD's namespace and the namespace declared in `xs:import` must match the actual schema. An HTTP 200 download does not prove valid schema composition.

## 9. Static Contract Artifacts and XML Catalog

A stable approach is to manage WSDL/XSD as versioned artifacts and serve them in a predictable layout.

~~~text
contracts/
  orders/
    v1/
      orders.wsdl
      schemas/
        orders.xsd
        common.xsd
        money.xsd
      policy/
        ws-security-policy.xml
~~~

### 9.1. XML Catalog

An XML Catalog maps public/system identifiers or URIs to local files. This is useful when codegen/tests need reproducible builds without depending on external schema URLs.

Simple catalog example:

~~~xml
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
  <uri
      name="https://contracts.example.test/orders/v1/schemas/common.xsd"
      uri="schemas/common.xsd"/>
</catalog>
~~~

Catalog resolver configuration depends on JAXB/XJC/XML parser/toolchain. The catalog must be pinned alongside the contract release and tested to ensure it does not silently resolve to an outdated schema.

### 9.2. Offline Builds

CI can validate/codegen from immutable local artifacts to avoid network flakiness. However, the deployment smoke test step still needs to verify the published public URLs and live dependency links.

### 9.3. Do Not Use a Catalog to Mask Deployment Errors

A local catalog makes build tests pass even when the public XSD URL returns 404. Keep two separate verification layers: offline contract validation and online publication smoke tests.

## 10. Spring-WS Endpoint Publication Test

A publication test must verify the URL in a real servlet/application context. Steps can include:

1. Start the application with the matching profile/container.
2. Perform an HTTP GET on the WSDL publication URL.
3. Check status, content type, and XML parsing.
4. Inspect WSDL service/port/binding/`soap:address`.
5. Download the entire WSDL/XSD dependency closure.
6. Compile/validate the schemas.
7. POST a synthetic SOAP request to the endpoint from the WSDL.
8. Verify response/Fault matches the contract.
9. Record contract version/checksum and deployment identity.

### 10.1. Do Not Only Assert HTTP 200

A proxy can return an HTML login page or a generic SPA fallback with status 200. Check `Content-Type`, XML root QName, WSDL `definitions` namespace, and document validity.

### 10.2. WSDL Publication URL Convention

Spring-WS has conventions for exposing WSDL resources via servlet mapping and bean name. Changing the context path or servlet mapping can alter the URL. Do not hardcode a convention without verifying it on the Spring-WS version in use.

### 10.3. Test Every Port/Binding

If the WSDL has multiple ports, assert the address and SOAP version for each supported binding. Do not skip a port just because testing the first port passed.

## 11. Downloading and Validating the Dependency Closure

A validator should perform:

- Fetch the root WSDL and keep the final URL after redirects.
- Parse XML in namespace-aware mode, disabling unsafe external entities.
- Locate `wsdl:import`, `xs:import`, `xs:include`, `xs:redefine`.
- Resolve locations relative to the base URI of the document containing the reference.
- Fetch dependencies under an allowlist/safe scheme policy.
- Track visited URIs to prevent loops.
- Verify status/content type/size and XML root QName.
- Verify `targetNamespace` against import/include declarations.
- Continue recursively.
- Compile the schema graph using an XML Schema processor.
- Report errors with both the source URI and referenced location.

### 11.1. Cycles and Duplicate Imports

A schema graph can have shared dependencies or valid cycles depending on dependency semantics/tool handling. Use a visited set keyed by canonicalized URI to avoid infinite downloads; do not simply flag duplicates as errors if the XML Schema processor permits them.

### 11.2. Redirect Policy

Limit redirect count and follow only approved schemes/hosts. Avoid letting a WSDL URL lead the validator to localhost, link-local metadata endpoints, or internal network resources. Contract URLs are untrusted input in CI.

### 11.3. Content Validation

Status 200 is not enough. Verify the actual media/content is the expected XML, parses with the right root `definitions`/`schema`, has a reasonable size, and has the right namespace. Watch out for proxies returning login HTML/maintenance pages.

## 12. Service Addresses and Multiple Deployment Environments

A contract may be used in dev, test, staging, and production. Addresses must be managed per environment, whereas contract schema/namespace/version typically must remain consistent if it is the same contract release.

| Environment | Public WSDL URL | Expected SOAP Address |
|---|---|---|
| Dev | https://dev.example.test/contracts/orders.wsdl | https://dev.example.test/soap/orders |
| Test | https://test.example.test/contracts/orders.wsdl | https://test.example.test/soap/orders |
| Staging | https://staging.example.test/contracts/orders.wsdl | https://staging.example.test/soap/orders |
| Production | https://api.example.com/contracts/orders.wsdl | https://api.example.com/soap/orders |

These are illustrative data. Do not embed production addresses into test artifacts if consumer tests require an independent endpoint.

### 12.1. Avoiding Environment Drift

Do not allow a staging WSDL to contain a production endpoint or a production WSDL to point to a test schema host. Enforce a domain allowlist policy per environment and test the exact address.

### 12.2. Base URL Configuration

If the application generates addresses dynamically, configure the public base URL from deployment values rather than inferring it from an untrusted `Host` header. Validate scheme/host/path before publishing the WSDL.

### 12.3. Immutable Contract, Configurable Address

Some organizations manage WSDL/XSD as immutable artifacts, while the endpoint address is overridden via client config/service registry. This reduces artifact differences across environments, though consumers must know not to treat the address in the WSDL as the sole source of truth. Clearly document the endpoint discovery contract.

## 13. TLS, DNS, and Network Path

Once the URLs in the WSDL are syntactically correct, you must still verify the network path.

### 13.1. DNS

Verify that the public hostname resolves to the expected gateway/load balancer in each environment. Inside a cluster, internal DNS may resolve differently from public DNS. Do not hardcode an IP instead of a hostname if TLS certificates/virtual hosting rely on the hostname.

### 13.2. TLS Certificate

Verify:

- Certificate SAN matches the public hostname.
- The chain has an appropriate trust anchor.
- The certificate is within its validity period.
- TLS protocol/cipher policy satisfies the client stack.
- Reverse proxy terminates TLS and upstream scheme is handled properly.
- SNI/hostname verification is not disabled.

### 13.3. mTLS

If the endpoint requires a client certificate, GET WSDL may be public while SOAP POST requires mTLS, or both may be protected. Check the actual policy per URL/resource; do not assume a public WSDL means the service operation is public.

### 13.4. Connectivity and Firewall

Distinguish DNS failure, TCP connection refused, timeout, TLS handshake failure, HTTP 404/401/403/502, and SOAP Faults. Each layer has a different debugging path.

## 14. Reverse Proxy Path and Forwarded Headers in Smoke Tests

A post-deployment test should call through the URL consumers actually use, rather than only calling the service from inside a pod/container.

~~~text
Public client
  -> DNS
  -> TLS gateway
  -> ingress route
  -> service load balancer
  -> servlet context
  -> Spring-WS endpoint
~~~

Verify the WSDL at the public path, every imported schema via the public path, and that `soap:address` points to the public SOAP endpoint. Then send a SOAP POST to that exact address.

### 14.1. Checking X-Forwarded Behavior

Use a normal test request through the trusted proxy and check the address. In a separate security test, send spoofed forwarding headers from the client side to verify the edge proxy overwrites/strips them. Do not weaken public routes or trust settings just to make a WSDL test pass.

### 14.2. Redirects

If the WSDL URL redirects, generated clients may not follow redirects the way a browser does. Publish a canonical stable URL; test the behavior of supported HTTP clients/tooling.

### 14.3. Compression and Charset

Verify gzip/deflate, XML encoding declarations, response charsets, and proxy transformations. Do not allow middleware to alter bytes/encoding in a way that breaks the XML parser.

## 15. SOAP Smoke Test Using the WSDL Service Address

After downloading the WSDL and resolving schemas, the test executes a safe operation or dedicated health operation.

### 15.1. Choosing an Operation

Prefer a read-only operation with a synthetic/non-sensitive ID or a dedicated health operation. Do not send real `SubmitOrder`/`ChargePayment`/`CancelOrder` requests just to probe the endpoint. If a write test is necessary, use an isolated tenant and cleanup/idempotency fixtures per test environment policy.

### 15.2. Extracting the Address from the Right Port

The test parses the WSDL, finds the desired service/port and binding QName, extracts `soap:address`/`soap12:address`, and sends the corresponding request. Do not hardcode the URL and claim to have tested the address in the WSDL.

### 15.3. Checking the Response

Assert SOAP version, operation response QName, schema validity, expected business code, and correlation ID. Ensure the request travels over the public route rather than bypassing via an internal service hostname.

### 15.4. Security

Use dedicated test credentials/certificates. If WS-Security is enabled, sign the proper parts, Timestamp, and Action per policy. Do not disable TLS hostname verification or trust-all certificates in smoke tests.

## 16. Automated URL and Contract Verification

A deployment check can be broken down into assertions:

| Check | Assertion |
|---|---|
| WSDL GET | Public URL returns status 200 and valid WSDL XML |
| Root document | Root QName is `wsdl:definitions` |
| Binding | Expected SOAP 1.1/1.2 binding is present |
| Service port | Port name/binding is correct |
| Address scheme | HTTPS if required by policy |
| Address host | Host is in the environment allowlist |
| Address path | Prefix/context path is correct |
| XSD imports | All dependencies resolve |
| Schema compile | XML Schema processor compiles successfully |
| No internal leakage | No localhost/private hostname/internal port |
| SOAP POST | Operation returns a valid response via the public address |
| TLS | Certificate/hostname/chain are valid |
| Security | Authentication/WS-Security policy is enforced |

### 16.1. URL Checker Pseudocode

~~~text
fetch root WSDL
parse WSDL namespace-aware
assert root = wsdl:definitions

for each service port:
    resolve port binding QName
    identify SOAP 1.1 or SOAP 1.2 address
    assert address host/scheme/path matches environment policy

for each WSDL/XSD import or include:
    resolve location against current document URI
    fetch dependency safely
    parse expected XML root and namespace
    recursively inspect dependencies

compile schema closure
send a safe SOAP request to selected public service address
assert response QName and contract behavior
~~~

This is a conceptual algorithm; the implementation requires a secure XML parser, URI allowlist, redirect limits, size/time limits, and cycle detection.

### 16.2. No Internal Address Leakage

Detect disallowed host patterns: `localhost`, `127.0.0.1`, `0.0.0.0`, internal service DNS names, private IP ranges, container ports, or internal domains. Do not rely solely on plain text grep if XML encoding/URI escaping is present; parse URI fields from the WSDL.

### 16.3. Environment Allowlist

Maintain allowed scheme/host/path prefixes per environment. Tests should check not only whether the host matches expectations, but also port, path, context root, and binding.

## 17. Example Integration Test for WSDL Publication

An HTTP-level test can use a Spring Boot test with a random port and HTTP client:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class WsdlPublicationIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void publishesOrdersWsdl() throws Exception {
        URI wsdlUri = URI.create(
            "http://localhost:" + port + "/soap/orders.wsdl"
        );

        HttpRequest request = HttpRequest.newBuilder(wsdlUri)
            .GET()
            .build();

        HttpResponse<String> response =
            HttpClient.newHttpClient().send(
                request, HttpResponse.BodyHandlers.ofString()
            );

        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains("definitions"));
    }
}
~~~

This is an illustrative skeleton. In tests running behind a reverse proxy, call the public test URL and assert the XML root QName/namespace rather than just `contains("definitions")`. A random-port localhost test only verifies the local application publication path, and does not prove the public proxy address is right.

### 17.1. Checking the Address in XML

Parse the WSDL using namespace-aware DOM/XPath and assert the SOAP port address. Do not use a regex to search for an arbitrary substring because the WSDL may have multiple ports or schemas containing other URLs.

### 17.2. Checking Content Type and XML

Assert the media type/XML parsing and root QName. A proxy can return HTTP 200 HTML; `body.contains("definitions")` is insufficient.

## 18. Testing XSD Imports Recursively

An integration test or deployment checker needs to trace the origin of each resource:

| Requested from | Reference | Resolved URL | Expected |
|---|---|---|---|
| orders.wsdl | schemas/orders.xsd | /contracts/schemas/orders.xsd | 200 + xs:schema |
| orders.xsd | common.xsd | /contracts/schemas/common.xsd | 200 + targetNamespace common |
| common.xsd | money.xsd | /contracts/schemas/money.xsd | 200 + correct schema |
| orders.wsdl | common.wsdl | /contracts/common.wsdl | 200 + wsdl:definitions |

Table illustrating the dependency graph.

### 18.1. Checking Resolution Base URI

Each import must resolve relative to the URI of the document containing it, not rigidly relative to the root WSDL. A nested schema import takes its base from the nested schema URL.

### 18.2. Checking Namespaces

Assert that the imported XSD's `targetNamespace` matches the namespace of `xs:import`; included schemas satisfy include rules. HTTP 200 returning an XML schema with a different namespace is still a contract error.

### 18.3. Checking Duplicates/Loops

Use a canonical URL/visited set to avoid repeated fetches. Report the dependency graph with shared nodes, missing nodes, and resolution failures so operators know exactly which resource is unavailable.

## 19. Contract Address and Schema Security

WSDL/XSD are XML documents that can contain external references. A validator running in CI/deployment must restrict outbound fetches.

### 19.1. SSRF Risk

If the checker fetches every `schemaLocation` from arbitrary input, an attacker could make it access localhost, internal services, or metadata endpoints. Only allow approved schemes/hosts/paths and block private/link-local destinations via network policy.

### 19.2. XML Parser Hardening

Disable external general/parameter entities and external DTD loading via the parser API; limit entity expansion, document size, and nesting. Do not use an unhardened default parser on untrusted WSDL/XSD.

### 19.3. Redirects and DNS Rebinding

Validate URLs both before and after redirects; disallow redirects to hosts outside the allowlist. In sensitive environments, check the resolved destination/address against policy to prevent SSRF via DNS rebinding.

### 19.4. Offline Catalog

When immutable contract artifacts exist, use a catalog/local resolver for compile tests. The deployment checker must still test public import links to verify publication.

## 20. Deployment Environments and Configuration Precedence

Published URLs can come from application config, environment variables, deployment charts, servlet context, gateway routes, or request headers. You must know which source is authoritative.

A configuration might declare:

~~~yaml
soap:
  public-base-url: https://api.example.test
  orders-path: /soap/orders
  wsdl-path: /contracts/orders.wsdl
~~~

This is an illustrative structure, not default Spring-WS properties. The application requires its own binding/validation.

### 20.1. Fail Fast on Misconfiguration

Validate the public base URL at startup/deployment:
- Scheme is in the allowlist (`https` in production per policy).
- Host is not localhost/a private service hostname.
- Path prefix matches the environment.
- No userinfo/credentials in the URL.
- WSDL/endpoint paths are absolute or joined with clear rules.

### 20.2. Config Does Not Equal Deployed Behavior

A config value can be right while a proxy rewrite is wrong, leaving the public WSDL broken. Conversely, internal config using HTTP while the public gateway uses HTTPS can be valid if address generation knows the trusted external scheme. Always verify via the public path.

### 20.3. Do Not Hardcode Production URLs in Generated WSDL Fixture Tests

Use environment-specific expected URLs or check host/path invariants. Avoid tests that only pass on a developer workstation.

## 21. Troubleshooting by Symptom

| Symptom | Common Cause | How to Check |
|---|---|---|
| WSDL 404 | Wrong servlet mapping/context path | GET the exact public path |
| WSDL 200 but HTML | Gateway login/fallback page | Content-Type and root QName |
| `soap:address` is localhost | Wrong proxy/external base URL | Parse the port address |
| Address uses HTTP | TLS termination/forwarded scheme unrecognized | Trusted proxy config |
| Missing context prefix | Ingress rewrite/forwarded prefix | Compare public path |
| XSD import 404 | Wrong relative path/base URI or missing resource | Resolve nested URL |
| XSD import 200 but compile fails | Namespace/type/dependency mismatch | Schema processor |
| Browser opens WSDL but codegen fails | Redirect/auth/relative imports/parser behavior | Use real client/toolchain |
| Internal host leaked | WSDL generated from upstream request | Public base URL strategy |
| SOAP POST 404 | `soap:address` path does not route | Call endpoint from WSDL |
| SOAP POST 415 | SOAP version/content type mismatch | Binding and message factory |
| TLS handshake fails | SAN/chain/protocol/mTLS | TLS diagnostics |
| Public WSDL OK, internal SOAP OK, public SOAP fails | Gateway auth/routing/header stripping | End-to-end public test |

## 22. Layered Diagnostic Runbook

When a deployment smoke test fails, proceed in order:

1. Resolve DNS of the WSDL host.
2. Open TCP/TLS to `host:port`.
3. Verify certificate chain, SAN, and TLS protocol.
4. GET the WSDL using a consumer-equivalent client.
5. Inspect redirects, status, content type, and root QName.
6. Parse services/ports/bindings/`soap:address`.
7. Resolve each import/include according to base URI and redirects.
8. Compile the entire schema closure.
9. Check address URLs against the environment allowlist.
10. POST a safe SOAP request to the address extracted from the WSDL.
11. Inspect HTTP status/content type/SOAP Fault.
12. Verify security policy and response QName.
13. Compare against the released contract version/checksum.

Separate DNS/TLS/HTTP/XML/WSDL/XSD/SOAP/security/application errors instead of merely logging "integration failed".

## 23. Deployment Checklist

- Public WSDL retrieval URL is right and returns WSDL XML.
- WSDL root QName/namespace is valid.
- Service/port/binding matches the SOAP version.
- `soap:address`/`soap12:address` uses HTTPS and the public hostname per policy.
- Address path includes the right context path/proxy prefix.
- No localhost, private IP, internal DNS, or container port leakage.
- Every `wsdl:import` and XSD import/include/redefine resolves.
- Relative locations resolve according to the proper document base URI.
- Nested dependencies are fetched recursively and compile.
- `Content-Type`/root QName/schema namespaces are valid, not just HTTP 200.
- Catalog/offline builds do not mask public publication errors.
- Trusted forwarded headers are properly overwritten/stripped by the proxy.
- WSDL is protected against host injection via untrusted `Host`/`X-Forwarded` headers.
- DNS/TLS/SAN/chain/mTLS are verified per policy.
- SOAP smoke test calls the address extracted from the WSDL via the public route.
- SOAP version, Action, security policy, and response QName are valid.
- Endpoint tests use a safe/read-only operation or isolated data.
- URL/schema checker has an allowlist, redirect/size/time limits, and SSRF protection.
- Deployment logs include contract version, deployment ID, and failed dependency URI.
- Rollback/mitigation exists if contract publication or address is wrong.

## 24. Hands-On Exercise: Verifying Orders SOAP After Deployment

Context: Spring-WS publishes the Orders WSDL under `/contracts/orders.wsdl`; the public gateway has prefix `/integration`; the SOAP endpoint sits under `/soap/orders`. The WSDL imports `orders.xsd`, which imports `common.xsd`. Production uses HTTPS, mTLS for SOAP POST, and blocks consumers from accessing private service DNS.

### Tasks

1. Identify the public WSDL retrieval URL.
2. Identify the SOAP 1.1 and/or SOAP 1.2 ports.
3. Parse `soap:address` from the matching port/binding.
4. Verify address scheme, host, port, and `/integration` prefix.
5. Create a test fixture for a WSDL with a `localhost` address and verify the checker rejects it.
6. Create fixtures with an internal service hostname and private IP, and verify the checker rejects them.
7. Fetch `orders.xsd` via its relative import from the WSDL.
8. Resolve `common.xsd` against the base URI of `orders.xsd`.
9. Test a nested dependency returning 404.
10. Test HTTP 200 returning HTML instead of a schema.
11. Test an import namespace mismatch.
12. Compile the schema dependency closure.
13. Verify the proxy strips/overwrites `X-Forwarded` headers.
14. Test that an untrusted forwarded host does not change the public address.
15. Verify DNS/TLS certificate SAN/chain in staging.
16. GET the WSDL and all imports through the public gateway.
17. Extract the SOAP endpoint from the WSDL and send a synthetic read-only `GetOrder` request.
18. Verify mTLS/WS-Security per policy.
19. Record the contract release checksum and deployment ID.
20. Add smoke checks to the release pipeline and define rollback criteria.

**Passing Criteria:** External consumers can download the contract; all schema dependencies resolve/compile; the service address is the right public URL for the environment; a safe SOAP request traverses the public route and receives a contract-compliant response.

### 24.1. Self-Check Scenarios

**A:** GET WSDL returns 200, but `soap:address` is `http://orders-service:8080/soap/orders`. Why can't the deployment be called successfully yet? Which config/proxy facts must be verified?

**B:** The root WSDL downloads, but `orders.xsd` imports `common.xsd` via a relative URI. Why must it be resolved from the URL of `orders.xsd` rather than the root WSDL?

**C:** GET WSDL works in a browser, but the JAXB code generator fails when downloading imports. What differences in redirects, authentication, relative URIs, content type, and parsers should be checked?

**D:** The local service endpoint returns SOAP 200, but the public gateway returns 404. Trace DNS/TLS/ingress prefix/servlet mapping and identify which smoke test catches the fault.

## 25. Key Takeaways

- **The WSDL retrieval URL differs from the SOAP endpoint URL.** Consumers GET the contract but POST to the address in the port.
- **A WSDL can contain multiple services/ports/bindings.** Choose the right SOAP version and address.
- **`soap:address` must be an address reachable by consumers**, not a container hostname/localhost.
- **Reverse proxies and TLS termination** can corrupt scheme, host, port, or context prefix if external URL generation is misconfigured.
- **The WSDL/XSD dependency closure must be resolved recursively.** HTTP 200 on individual files does not prove the schema graph compiles.
- **Relative imports resolve against the base URI of the document containing the reference.**
- **XML Catalog/offline builds aid reproducibility but do not replace public publication smoke tests.**
- **WSDL/URL checkers must protect against SSRF, redirects, XML parser attacks, and resource exhaustion.**
- **Testing with a SOAP POST to the address extracted from the WSDL over the public route** is what proves the real consumer path works.
- **Separate DNS/TLS/HTTP/XML/WSDL/XSD/SOAP/security diagnostics** to pinpoint the failing layer.

**Self-Check Question:** After deployment, the public WSDL downloads, but declares an internal hostname as the SOAP address and the second XSD import returns 404. Explain the difference between the WSDL URL and the SOAP endpoint, resolve the chain of relative imports, analyze the impact of reverse proxy/forwarded headers, propose a safe dependency-closure checker, and describe which endpoint, binding, and security profile the final smoke test must use.

## 26. Reference Materials

- Spring Web Services Reference: WSDL publication, `DefaultWsdl11Definition`, `MessageDispatcherServlet`, and endpoint configuration.
- WSDL 1.1 specification: definitions, types, import, service, port, binding, and SOAP address.
- W3C XML Schema: import/include/redefine, `targetNamespace`, and schema composition.
- RFC 3986: URI reference resolution and base URI.
- RFC 7239 and HTTP forwarding header guidance: proxy metadata and trust boundaries.
- OASIS XML Catalogs: URI resolution and offline schema mapping.
- W3C SOAP 1.1/1.2 specifications: bindings, envelope, and fault handling.
- Spring Boot/Spring Framework deployment documentation: context path, servlet mapping, forwarded headers, and proxy configuration.
- Organization gateway/ingress standards: public hostnames, TLS, mTLS, route prefixes, and partner access.

Default WSDL publication behavior, forwarded-header support, and property names may vary across Spring-WS/Spring Boot/container versions. Pin dependencies and verify URLs/dependency closure on the real deployment stack; do not infer public behavior solely from embedded localhost tests.
