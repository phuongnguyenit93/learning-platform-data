# SSRF When an Application Receives a URL from External Data

## 1. How Does SSRF Appear in Service-Integration HTTP Clients?

In the **Outbound Security** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, we design reliable HTTP clients: building URIs, headers, methods, request bodies, classifying responses/errors, timeouts, retries, connections, and observability. A special hazard appears when **the target URL is not completely controlled by the application**, but instead comes from users, webhooks, partners, queues, database records, CSV files, or responses from another service.

**Server-Side Request Forgery (SSRF)** is a situation where an attacker causes the server to send a network request to a destination unintended by the developer. Because the privilege to send the request belongs to the **server**, an abnormal URL can cause the application to access resources that a user's browser or machine is not permitted to touch.

For example, the application exposes an endpoint:

~~~http
POST /v1/documents/import HTTP/1.1
Content-Type: application/json

{"sourceUrl":"https://files.partner.example/catalog.csv"}
~~~

After receiving the input, the service does:

~~~java
String rawUrl = command.sourceUrl();
HttpRequest request = HttpRequest.newBuilder(URI.create(rawUrl))
        .GET()
        .build();
HttpResponse<String> response =
        httpClient.send(request, HttpResponse.BodyHandlers.ofString());
~~~

If the URL is used verbatim, an attacker can choose an internal address, loopback, or the metadata service of the server's runtime environment. If the HTTP client automatically follows redirects, even an initial URL that looks valid can redirect to a forbidden destination.

**SSRF does not necessarily require exploiting a bug in the HTTP library.** It only takes the application handing over destination selection to untrusted input without binding the corresponding network access permissions.

### 1.1. Expected Outcomes

After this lesson, learners can:

1. Recognize SSRF in URL fetch, link preview, import-from-URL, image proxy, callback/webhook, and document integration features.
2. Distinguish **URL from external data**, **permitted destination**, and **the IP address the socket actually connects to**.
3. Understand why checking URL strings, denylisting a few addresses, or verifying DNS only once is insufficient.
4. Design allowlists, redirect controls, DNS rebinding protections, IPv4/IPv6 handling, and network egress across multiple layers.
5. Implement JDK HTTP clients and Spring RestClient/WebClient with fixed targets or strict policies.
6. Protect API keys, Bearer tokens, cookies, and request context from being sent to another origin.
7. Test SSRF in a controlled manner and observe security failures without actively connecting to production metadata or internal endpoints.

## 2. Trust Model: Input Is Only Data, Not Network Access Privilege

A URL carries more semantics than a plain text string: scheme, userinfo, hostname, port, path, query, and fragment can affect the destination or the behavior of the library.

~~~mermaid
flowchart LR
    A["Untrusted sources: user, queue, CSV, webhook"] --> B["Application HTTP fetcher"]
    B --> C["DNS/proxy/transport"]
    C --> D["Permitted Public API"]
    C --> E["Private API"]
    C --> F["Localhost / admin port"]
    C --> G["Cloud metadata"]
    C --> H["Service mesh / control plane"]
    E:::risk
    F:::risk
    G:::risk
    H:::risk
    classDef risk fill:#fee2e2,stroke:#b91c1c,color:#7f1d1d
~~~

In the diagram, the application fetcher holds the service's network access privileges. When the URL is decided by external input, an attacker can attempt to abuse those privileges.

**Trust boundary to preserve:** the user is allowed to select a valid resource **within an authorized destination set**, not arbitrarily decide the network address that the workload will connect to.

### 2.1. Data Flows to Inspect

| URL Source | Feature Example | Why Untrusted |
| --- | --- | --- |
| HTTP request body | `sourceUrl` during import | User directly chooses destination |
| Query parameter | `?imageUrl=...` | Value from browser/API caller |
| Header | `X-Callback-URL` | Easily controlled or spoofed |
| Database row | External integration record | Previously stored data could still have been written by an attacker |
| Queue message | `download_link` | Producer may be buggy or compromised |
| Webhook payload | `receiptUrl` | Partner may be spoofed or send erroneous data |
| Redirect Location | HTTP 301/302/307/308 | External server can pick the next target |
| HTML/XML/JSON reference | Image URL, stylesheet, schema | Parser/library may automatically fetch unexpectedly |

Data "already in the database" does not automatically become trusted input. The validator must run at the exact moment the request is executed, and the actual connection must still comply with network policy.

### 2.2. Real-World Consequences

SSRF can cause:

- Reading information from endpoints open only to internal hosts.
- Accessing cloud instance metadata or workload identity credentials if the infrastructure permits.
- Sending requests to admin/control-plane endpoints or internal services.
- Scanning networks/ports via status, latency, or error differences.
- Sending internal data out to an external endpoint if the application acts as a URL proxy with sensitive headers/body.
- Exhausting resources via infinite downloads, oversized responses, slowloris, or redirect loops.
- Chaining with other flaws to mutate internal state.

Not every SSRF leads to credential exposure; the severity of impact depends on network permissions, HTTP method, headers, response handling, and controls at the destination.

## 3. Two Requirement Models: Selecting from a List or Truly Fetching Any URL?

This is the single most important design decision.

### 3.1. Model A: The Application Knows Upstreams in Advance — Preferred

If the feature only needs to call an integrated Catalog, Billing, or Shipping service, **do not accept a full URL** from outside. Accept a business identifier and build the request yourself from trusted configuration:

~~~json
{
  "provider": "CATALOG",
  "itemCode": "SKU_17"
}
~~~

The application maps `CATALOG` to a deployment-managed base URI, then constructs a known path template. Users have no privilege to change the scheme, host, port, proxy, or redirect policy.

### 3.2. Model B: The Product Must Fetch User-Provided URLs

For example, a service that renders previews for any public website. You cannot rely on a short list of hostnames alone. In that case, checking `https` and "non-private IP" is not enough. You need a **dedicated outbound fetcher** with:

- Support only for the protocols actually required.
- Consistent URL parser and canonicalization.
- Control over DNS answers and **the IP the connection actually dials**.
- Egress proxy or firewall allowing only permitted paths.
- Redirect policy, redirect count, and re-validation on **every hop**.
- Credential isolation, never forwarding the caller's Authorization/Cookie.
- Response size/time/concurrency limits.
- Abuse monitoring, quotas, network telemetry, and isolation during incidents.

If there is no way to bind DNS-to-connect and egress strongly enough, **do not offer arbitrary URL fetching**.

### 3.3. Selection Matrix

| Need | Recommended Input API | Control Level |
| --- | --- | --- |
| Call official Catalog | `sku` / `providerId` | Fixed client, fixed origin |
| Send orders to Billing | `invoiceId` | Server selects endpoint from config |
| Download from a few vendors | `vendorId` + `resourceId` | Exact host allowlist + egress |
| Link preview for the Internet | Full URL | Dedicated hardened URL fetcher |
| Test connectivity to arbitrary host | Host/IP | Only in isolated admin tool, ACL, and audit |
| Callback to customer URL | Full URL | Separate outbound webhook gateway, ownership/policy verification |

**Allowing provider selection via an enum does not guarantee absolute safety** if provider configuration records can be modified by an attacker. Ownership, review, and egress policy are still needed.

## 4. Typical SSRF Attack Chain

Illustrative scenario:

~~~mermaid
sequenceDiagram
    participant User as External Caller
    participant App as Import Service
    participant DNS as DNS resolver
    participant Target as Internal endpoint
    User->>App: Import from user-chosen URL
    App->>App: Parse URL, no destination control
    App->>DNS: Resolve hostname
    DNS-->>App: Internal address
    App->>Target: GET with server's network privileges
    Target-->>App: Internal response
    App-->>User: Proxy content or error/latency
~~~

Even when the response is not returned directly to the caller, SSRF can be *blind SSRF*: the attacker infers state from response time, error behavior, or an out-of-band callback triggered by a target.

### 4.1. Input Patterns Prone to Abuse

- Literal URLs to `localhost`/loopback.
- URLs pointing to a public host whose DNS returns a private address.
- Initially permitted URLs that redirect to a forbidden address.
- Hostnames or IPs represented in multiple alternative forms.
- Non-HTTP protocol handlers (depending on library).
- URLs containing userinfo or delimiter characters that cause confusion between parser and validator.
- URLs of uploaded objects/files containing a second URL, causing code to fetch additional unexpected resources.

All example URLs in this lesson are solely for learning and testing in isolated environments; do not use the lesson as a target list to probe external systems.

## 5. URL Parsing and Canonicalization: Do Not Validate by Substring

### 5.1. Components That Must Be Examined

~~~text
https://user:pass@catalog.partner.example:443/v1/items?id=17#section
|____| |_______| |____________________| |__| |_______| |____| |_____|
scheme   userinfo          host            port    path     query  fragment
~~~

A validator should use a URI parser with deterministic semantics rather than relying on `startsWith("https://trusted.example")` or `contains("trusted.example")`.

Example of a broken check:

~~~java
if (input.startsWith("https://catalog.partner.example")) {
    return httpClient.send(HttpRequest.newBuilder(
            URI.create(input)).GET().build(),
            HttpResponse.BodyHandlers.ofString());
}
~~~

A string can start with an allowed prefix while the **actual hostname differs**. The validator must compare the parsed hostname separately against policy.

### 5.2. Cases the Parser Must Recognize

| Illustrative Input | Trap | Control |
| --- | --- | --- |
| `https://catalog.partner.example.evil.test/x` | Trusted string is only a host prefix | Exact host match |
| `https://catalog.partner.example@evil.test/x` | Actual host lies after `@` | Reject userinfo |
| `https://evil.test/?next=catalog.partner.example` | Trusted host is only in query | Do not substring-search |
| `https://CATALOG.PARTNER.EXAMPLE/x` | Hostnames are case-insensitive | Locale-neutral ASCII lowercase |
| `https://catalog.partner.example./x` | Trailing DNS dot | Explicit canonical rule, exact allowlist |
| `https://catalog.partner.example:8443/x` | Different port | Allow only designated ports |
| `http://catalog.partner.example/x` | Scheme downgrade | Require HTTPS per policy |
| `https://user:password@catalog.partner.example/x` | Embedded credential | Reject userinfo |
| `file:///etc/hosts` | Not HTTP(S) | Scheme allowlist |
| `//evil.test/x` | Scheme-relative authority | Do not auto-resolve untrusted URI |
| `https://[::1]/x` | IPv6 literal loopback | Block via network policy |
| `https://127.0.0.1/x` | IPv4 literal loopback | Do not accept as public URL |
| `https://evil.test/#@trusted.example` | Fragment does not affect hostname | Parse authority, not regex |

**Do not automatically accept trailing dots or Unicode hostnames** just because they "look equivalent": if IDN is needed, determine the library's IDNA/punycode policy and canonicalize consistently before comparing against the allowlist.

### 5.3. Control Characters, Whitespace, Slash, and Backslash

Reject URLs containing CR, LF, NUL, or control characters; avoid parser differentials caused by whitespace, tabs, backslashes, and percent-encoding. Do not "fix" dangerous input by arbitrarily trimming and proceeding unless normalization is part of a tested contract.

For paths and queries, untrusted data must be encoded according to its **role**: a path segment differs from a query value. Do not decode a path and concatenate raw slashes into a route, and do not use `URLEncoder`—which is meant for `application/x-www-form-urlencoded`—as a default path-segment encoder.

### 5.4. Do Not Check Only the URL String Before Sending

Even when `URI.getHost()` confirms the hostname is in the allowlist, DNS can resolve that hostname to a private IP, or a proxy can route the request to a different destination. **URL parsing is the first layer; IP/egress policy is another layer.**

## 6. Allowlisting by Host, Scheme, Port, and Route

### 6.1. Recommended Approach When Upstreams Are Fixed

A solid policy typically defines:

- `https` only.
- Exact host `catalog.partner.example`.
- Port 443 (default or explicitly specified).
- Method GET for read endpoints.
- Fixed path template, e.g., `/v1/items/{sku}`.
- No absolute URIs from the caller.
- Redirects disabled or strictly governed by an explicit allowlist.
- Auth headers attached only for that upstream.

**Do not perform naive suffix matching** like `host.endsWith("partner.example")`: `notpartner.example` also passes. If subdomains are genuinely required, compare `host.equals(domain) || host.endsWith("." + domain)` after canonicalization and only when the entire subdomain namespace is trusted. For fixed integrations, exact hostnames are safer and simpler.

### 6.2. Port Must Be Treated as Part of the Destination

The same host on a different port can lead to an administrative service or a completely different application. For instance, `https://catalog.partner.example:9443` does not automatically share the same trust boundary as port 443.

Do not coerce arbitrary ports from input. Normalize default ports with explicit rules and compare policy against the *effective destination*.

### 6.3. URI Routes Also Need Constraints

A valid host does not prove every path on that host is appropriate. If an API gateway exposes internal endpoints on the same domain, accepting a full path from the user can still cause unauthorized access. Construct routes strictly from known templates and validated path/query variables.

## 7. Secure-by-Design Code: Accept a Resource ID Instead of a URL

Suppose a service retrieves product status from a known Catalog. It accepts `sku`, not `sourceUrl`.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogGateway {
    private static final String BASE =
            "https://catalog.partner.example";

    private final HttpClient transport;

    public CatalogGateway(HttpClient transport) {
        this.transport = transport;
    }

    public String findItem(String sku)
            throws java.io.IOException, InterruptedException {

        // Strict ID contract so the caller cannot inject
        // path separators or query/fragment components.
        if (sku == null || !sku.matches("[A-Za-z0-9_-]{1,48}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        URI target = URI.create(BASE + "/v1/items/" + sku);
        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = transport.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Catalog HTTP status " + response.statusCode());
        }
        return response.body();
    }
}
~~~

Create the shared transport with redirects disabled:

~~~java
HttpClient catalogTransport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

**Limitations of this example:** It eliminates arbitrary URLs from request input, but it does not replace TLS certificate validation, DNS/egress protection, and large response body handling. `BodyHandlers.ofString()` buffers the body in memory; in production use a size cap or streaming body handler and close streams properly.

### 7.1. Do Not Store Dynamic URL Strings in Business DTOs

If business logic only needs `providerId` and `sku`, the API contract should reflect exactly that. Passing arbitrary URLs across every application layer unnecessarily expands privileges and makes security reviews harder.

## 8. When You Must Accept a URL: Multi-Layer Validation

When business requirements genuinely demand arbitrary public URLs, the pipeline should include:

~~~mermaid
flowchart TD
    A["Untrusted URL input"] --> B["Strict URI parse, scheme/port/authority policy"]
    B --> C["Domain allowlist or public-fetch policy"]
    C --> D["DNS resolution via trusted resolver"]
    D --> E["Validate ALL candidate A/AAAA addresses"]
    E --> F["Connect only to approved address, bound to validation"]
    F --> G["Outbound egress firewall/proxy enforcement"]
    G --> H["HTTPS verify original host, SNI/certificate"]
    H --> I{"Redirect?"}
    I -- "Yes" --> J["Limit hops and re-validate target"]
    J --> D
    I -- "No" --> K["Bounded body read, timeout, cleanup"]
    B -. "Invalid" .-> X["Reject / fail closed"]
    C -. "Invalid" .-> X
    E -. "Private/internal/untrusted" .-> X
    F -. "Cannot pin IP" .-> X
~~~

A missing condition at any critical layer can defeat the entire policy:

- Checking the URL without checking the IP → DNS rebinding.
- Checking the IP upfront and letting the transport re-resolve → time-of-check/time-of-use.
- Checking the initial URL but auto-following redirects → bypass.
- Checking the proxy URL while the proxy resolves without egress policy → bypass.
- Checking IPv4 while ignoring IPv6/NAT64/mapped addresses → bypass.
- Checking the destination while forwarding the caller's credentials/request body → data leakage.

**Fail closed:** if you cannot verify the actual connection endpoint, do not proceed with the request.

## 9. DNS Rebinding and TOCTOU: The Gap Between Check and Connect

DNS rebinding can occur when an attacker-controlled hostname initially resolves to a public IP to pass the validator, and shortly afterward resolves to a loopback/private IP right before the transport connects.

~~~mermaid
sequenceDiagram
    participant App as Application validator
    participant DNS as DNS
    participant Client as HTTP transport
    participant Target as Internal address
    App->>DNS: Lookup domain.test (validation)
    DNS-->>App: Public IP
    App->>App: Approve
    App->>Client: send(https://domain.test/x)
    Client->>DNS: Lookup domain.test AGAIN
    DNS-->>Client: Private IP
    Client->>Target: TCP connect to private IP
    Target-->>Client: Internal response
~~~

### 9.1. Why Is This Code Still Unsafe?

~~~java
// Anti-pattern: check DNS upfront, then send the original URL.
InetAddress[] addresses = InetAddress.getAllByName(uri.getHost());
for (InetAddress address : addresses) {
    checkDestinationIp(address);
}
return httpClient.send(
        HttpRequest.newBuilder(uri).GET().build(),
        HttpResponse.BodyHandlers.ofString());
~~~

The client may resolve the host again, use a different cache, pick a proxy, or select a different address from the checked list. **This is TOCTOU (time-of-check/time-of-use)**, not an address-pinning mechanism.

### 9.2. Proper Checks Must Be Bound to Dialing

A secure dedicated fetcher needs a transport that can:

1. Resolve the hostname using a trusted resolver; validate all A/AAAA candidates against policy.
2. **Connect only to an approved IP** at socket/connection creation time.
3. Preserve the original hostname for HTTP Host/authority, TLS SNI, and certificate hostname verification.
4. Never re-resolve outside the validation path.
5. Apply the same policy to proxies, pooled connections, new connections, and redirects.
6. Block at network egress even if application logic fails.

Simply replacing an HTTPS URL with a literal IP and setting `Host: allowed.example` **is not automatically safe**: TLS verification/SNI can break or be disabled, and some connectors do not support proper binding. Use the transport's documented custom DNS resolver/socket connector capabilities or a dedicated outbound security proxy.

### 9.3. DNS Answers with Multiple Addresses

A hostname can have multiple A/AAAA records, a CNAME chain, or return different addresses over time. Do not inspect only the first element and let the client pick another. Under a strict protection policy, reject if the candidate chosen by the connector is disallowed; it is usually safer to **reject the entire resolution if any answer is invalid**. You must also handle missing DNS answers, resolver failures, TTL, caching, and address changes.

## 10. IP Classification: Not Just RFC1918 IPv4

A denylist consisting of three private IPv4 ranges is insufficient.

| Destination Group | Representative Range / Address | Risk |
| --- | --- | --- |
| IPv4 loopback | `127.0.0.0/8` | Services on the same host |
| IPv4 unspecified | `0.0.0.0/8` | Wildcard or parser/stack interpretation |
| IPv4 private | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | VPC/VNet, internal services |
| IPv4 link-local | `169.254.0.0/16` | Metadata/agent/local links |
| Carrier-grade NAT | `100.64.0.0/10` | Shared network, not public-global |
| IPv6 loopback | `::1/128` | Localhost |
| IPv6 unspecified | `::/128` | Not a public destination |
| IPv6 unique local | `fc00::/7` | IPv6 private/internal |
| IPv6 link-local | `fe80::/10` | Local network/interface |
| Multicast | `224.0.0.0/4`, `ff00::/8` | Not ordinary Internet unicast |
| IPv4-mapped IPv6 | `::ffff:0:0/96` | Can represent forbidden IPv4 |
| NAT64 translator ranges | `64:ff9b::/96` and network-specific prefixes | Can translate to blocked IPv4 |
| Cloud metadata | Often `169.254.169.254`, cloud-dependent | Identity credentials and instance config |

**Do not treat this table as an exhaustive denylist.** There are many other special-purpose/reserved/delegated ranges, IPv6 transition technologies, locally assigned addresses, and ranges used by the organization itself. Use an IP classification library aware of **globally routable** addresses and kept current with IANA special-purpose registries, combined with your deployment environment's network policy.

### 10.1. Java IP Inspection APIs Are Helpers, Not a Complete Solution

~~~java
InetAddress address = InetAddress.getByName(literalIp);

boolean obviouslyNotPublic =
        address.isAnyLocalAddress()
        || address.isLoopbackAddress()
        || address.isLinkLocalAddress()
        || address.isSiteLocalAddress()
        || address.isMulticastAddress();
~~~

This classification is **illustrative and incomplete**, not a production filter. These methods do not automatically cover all reserved/CGNAT/NAT64/IPv4-mapped special ranges. `InetAddress.getByName` can perform a DNS lookup if the input is not a literal—validators need explicit IP literal parsing and normalization rather than accidentally sending an attacker hostname into resolution.

### 10.2. IP Representations That Can Fool Parsers

Many stacks and URL parsers accept unconventional IP notations such as integer, octal, hex, or shorthand IPv4; support varies by library and OS. For IPv6, there are also IPv4-mapped IPv6, scope/zone IDs, and NAT64.

Do not use regexes that only catch `127.0.0.1` or `10.` and trust every other string as public. Always canonicalize the address the transport **actually uses** and classify the binary address, including IPv4/IPv6 mapping cases.

## 11. Cloud Metadata and Service Identity

A major SSRF impact is accessing cloud/container metadata endpoints or workload identity services. Depending on infrastructure, metadata can expose configuration, identity tokens, or temporary credentials.

Commonly cited examples:

- AWS EC2 IMDS on a link-local address; AWS offers IMDSv2 to additionally require a session token.
- Google Cloud metadata typically uses hostname `metadata.google.internal` and a link-local address.
- Azure Instance Metadata Service typically uses link-local.
- Container environments can expose other credentials/identity endpoints beyond a single IP.

Do not assume that enabling IMDSv2 or metadata header protections makes SSRF prevention unnecessary. Those are **defense in depth**. Recommended measures:

1. Block egress from public-fetchers to metadata/link-local/internal ranges if the workload does not need them.
2. Apply least-privilege roles/service accounts to limit blast radius if credentials leak.
3. Configure the metadata service per cloud recommendations, such as requiring IMDSv2 where appropriate.
4. Separate the URL fetcher's role from roles that access billing/database/admin.
5. Log and alert on egress-denied connections to metadata/sensitive networks.
6. Never let an external URL dictate headers/tokens sent to metadata.

If a workload genuinely needs metadata, isolate **controlled internal** metadata access from the fetcher handling external URLs.

## 12. Redirects: A Valid URL Can Lead to a Forbidden Destination

Checking the initial destination does not guarantee the post-redirect destination remains valid.

~~~mermaid
sequenceDiagram
    participant Client as App HTTP client
    participant Public as Public allowed host
    participant Internal as Internal forbidden host
    Client->>Public: GET https://allowed.example/resource
    Public-->>Client: 302 Location: http://internal.local/admin
    Client->>Internal: GET if auto-follow enabled
    Internal-->>Client: Sensitive response
~~~

### 12.1. Good Default Policy for Untrusted URLs

**Disable automatic redirects**. JDK HttpClient:

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

JDK HttpClient also defaults to `Redirect.NEVER` when unconfigured, but declaring it explicitly documents security intent. `Redirect.NORMAL` prevents HTTPS → HTTP downgrades yet **does not stop HTTPS → HTTPS redirects to another hostname**, so it is not an SSRF defense.

### 12.2. When Redirects Must Be Allowed

Every redirect hop must:

1. Process `Location` according to URI semantics, resolving relative references against the right base.
2. Re-parse scheme/host/port/userinfo and check the allowlist.
3. Resolve, validate, and bind IP-to-connect just like the initial request.
4. Enforce network egress policy, TLS validation, and proxy restrictions.
5. Avoid forwarding Authorization, Cookie, API keys, or custom auth headers to another origin by default.
6. Account for method/body rewriting across 301/302/303/307/308; never blindly replay POST.
7. Cap hop count, total time, total bytes, and loops.
8. Never reuse connection/credential state across tenant/upstream boundaries.

If you cannot enforce policy on every hop within the transport, do not enable auto-follow.

## 13. Network Egress Is a Mandatory Boundary

Application validation can have bugs and library behavior can shift across versions. Network-level policy is required:

- Firewalls, security groups, network policies, or VPC egress controls for the workload.
- Mandatory outbound proxy/gateway enforcing DNS/IP/port/protocol allowlists.
- Blocking localhost/link-local/private destinations from URL fetchers that do not need internal access.
- Blocking access to metadata/control-plane/admin ports, including IPv6 and NAT64 where applicable.
- Preventing applications from bypassing the proxy via direct sockets.
- Controlling DNS resolvers/networks and logging rejected attempts.
- Separating subnets/identities/roles for public-fetching workers.

If a URL fetcher needs to call a public vendor that also has private addresses, the network must have explicit rules: never relax all of RFC1918 just to "make the request work." For valid private APIs, use a dedicated integration client with fixed service identity and an internal allowlist.

### 13.1. DNS Policy Must Match Proxy Reality

If the HTTP client connects to a proxy and the proxy resolves the target, pre-resolving/validating DNS in the application is insufficient. The **proxy itself** must bind DNS-to-connect and IP policy. For CONNECT tunnels, proxy policy must check the target host/port and the IP the proxy dials; HTTPS cert/SNI must still be verified for the true origin.

### 13.2. Pooled Connections and Connection Reuse

Connection pools retain established connections. For a dedicated public-fetcher:

- Never let one tenant use another tenant's connection or header context.
- New connections must be allocated through a validated dialer/proxy.
- Already-open connections may only be reused if destination identity and security policy still hold.
- TTL, idle eviction, proxy changes, and DNS changes must be accounted for.
- HTTP/2 connection coalescing can allow multiple origins to share a connection under transport conditions; security policy must account for and test this behavior.

Connection reuse helps performance, but it **does not replace destination authorization**.

## 14. Authentication Headers and Request Data Make SSRF Worse

If an HTTP client attaches `Authorization: Bearer ...`, API keys, Cookies, mTLS identity, or signing headers, letting an attacker change the URL can send credentials to another endpoint.

| Data | Risk | Mitigation |
| --- | --- | --- |
| Bearer token | Token sent to another host | Token audience + origin-bound client |
| API key header | Secret exposed to attacker-controlled server | Per-upstream interceptor and allowlist |
| Cookie | Session leakage | Scope/tenant-bound cookie jar or disable |
| Request body | PII or transaction data sent to wrong target | Fixed target and data minimization |
| Custom trace headers | Tenant/request metadata leakage | Redaction and no automatic forwarding |
| Client mTLS certificate | Identity used out of scope | Separate transport TLS policy |
| Proxy-Authorization | Proxy secret mishandled | Independent proxy config, never arbitrarily forwarded |

**Never copy all inbound headers onto outbound requests.** Pass only explicitly allowlisted headers with clear contracts. An outbound URL fetcher for external data must not share the client interceptor carrying Billing API keys.

### 14.1. Content-Type and HTTP Method

If you only need to fetch documents, restrict methods to `GET` and `HEAD` per contract; never let callers choose arbitrary POST/PUT/DELETE against arbitrary addresses. Invoking an internal admin endpoint with POST can trigger severe state mutations.

Returning responses to callers must also be bounded (size, content type, file scanning if needed) to reduce the impact of internal responses or downloaded files causing secondary exploitation.

## 15. Java: Very Narrow URL Allowlist for a Single Vendor

Some APIs return the full URL of a file hosted at a vendor. If you are forced to accept a URL, strictly constrain scheme, host, port, route, and query. The example below is a **syntax and origin validation layer**, not a complete DNS rebinding defense.

~~~java
import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class VendorFileUrlPolicy {
    private static final Set<String> HOSTS =
            Set.of("files.partner.example");

    public URI validate(String input) {
        if (input == null || input.length() > 2048
                || !input.equals(input.strip())) {
            throw new IllegalArgumentException("Invalid URL");
        }

        // Allow only valid encoded ASCII URLs; no whitespace,
        // control chars, or backslashes.
        for (int i = 0; i < input.length(); i++) {
            char c = input.charAt(i);
            if (c <= 0x20 || c >= 0x7f || c == '\\') {
                throw new IllegalArgumentException(
                        "Unsafe URL character");
            }
        }

        URI uri = URI.create(input);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getPort() != -1
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || uri.getRawQuery() != null) {
            throw new IllegalArgumentException(
                    "URL components not allowed");
        }

        String host = uri.getHost()
                .toLowerCase(Locale.ROOT);
        if (!HOSTS.contains(host)) {
            throw new IllegalArgumentException(
                    "Host not allowed");
        }

        String path = uri.getRawPath();
        if (path == null || !path.matches(
                "/public/files/[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "File route not allowed");
        }
        return uri;
    }
}
~~~

### 15.1. Protection Scope

This validator blocks HTTP downgrades, different hosts, userinfo, fragments, queries, arbitrary ports, path traversal, and encoded separators outside the ID grammar. It does not accept non-ASCII internationalized hostnames as configured. Expand the contract with tests if the vendor requires IDN, explicit ports, signed queries, or multiple paths.

### 15.2. Important: Network-Level SSRF Blocking Is Still Needed

**Do not wire the validator's output straight into an HTTP client that freely resolves DNS and declare it safe.** If an allowed host is DNS-rebound to a private IP, the socket could still connect internally. You need an outbound proxy or validated dialer enforcing actual addresses and egress policy—or replace the URL input with a file ID so this mechanism is unnecessary. Network configuration should fail closed if the connected address cannot be verified.

## 16. JDK HttpClient: Redirects, Timeouts, and Closing Responses

For upstreams with fixed URLs, create a shared `HttpClient`:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .version(HttpClient.Version.HTTP_2)
        .build();
~~~

When unspecified, JDK HttpClient currently also uses `Redirect.NEVER`, but an explicit policy aids security review. `Redirect.NORMAL` only restricts HTTPS → HTTP; it **does not block** HTTPS redirects to another host. The URL in each request must come from a trusted endpoint/route or approved dialer, never raw user input.

### 16.1. Response Size Limit

`BodyHandlers.ofString()` and `ofByteArray()` can retain the entire payload in memory. When fetching external content, use a streaming response and close it on all paths.

~~~java
import java.io.InputStream;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final int MAX_BYTES = 256 * 1024;

HttpRequest request = HttpRequest.newBuilder(approvedUri)
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();

HttpResponse<InputStream> response = transport.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "Upstream HTTP " + response.statusCode());
    }

    byte[] result = body.readNBytes(MAX_BYTES + 1);
    if (result.length > MAX_BYTES) {
        throw new IllegalStateException(
                "Response exceeds byte limit");
    }
    consumeValidatedDocument(result);
}
~~~

`approvedUri` must come from a trusted route/egress policy; `consumeValidatedDocument` is an illustrative business abstraction. Closing the stream early may prevent connection reuse, yet releasing resources remains mandatory.

**A byte cap does not replace a read-idle or overall deadline:** `readNBytes()` can be stalled by a slow peer. Set an appropriate transport read timeout, deadline, and owner-controlled cancellation. If decompression is enabled, apply limits **after decompression** as well; never trust `Content-Length` as a guarantee.

### 16.2. JDK HttpClient Does Not Solve DNS-to-Connect on Its Own

`followRedirects(NEVER)`, timeouts, and TLS verification do not replace checking the actual destination IP. If the platform does not support a validated dialer with SNI/Host preservation as needed, use an enforcing outbound proxy. A single `InetAddress.getAllByName()` call before `send()` is insufficient.

## 17. Spring RestClient: Bean per Upstream, Never Accept Absolute URLs

A singleton `RestClient` holds a base URL and connection policy, but `baseUrl` **is not a security boundary**: an absolute URI can bypass the base URL. Never expose an API taking `String targetUrl` from a caller on a client that carries internal authentication.

### 17.1. Configuring a Request Factory with Redirect Policy

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class CatalogConfiguration {

    @Bean
    RestClient catalogRestClient(RestClient.Builder builder) {
        HttpClient jdk = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        return builder
                .baseUrl("https://catalog.partner.example")
                .requestFactory(new JdkClientHttpRequestFactory(jdk))
                .build();
    }
}
~~~

In a real application, transport and response lifetimes/shutdown require clear ownership; Java 21 provides methods to close `HttpClient`. Boot's provided `RestClient.Builder` may be auto-configured; this example only illustrates selecting the request factory.

### 17.2. Gateway Accepting Only Business Data

~~~java
public final class CatalogRestGateway {
    private final RestClient client;

    public CatalogRestGateway(RestClient client) {
        this.client = client;
    }

    public ItemDto get(String sku) {
        if (sku == null
                || !sku.matches("[A-Za-z0-9_-]{1,48}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        return client.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .body(ItemDto.class);
    }
}
~~~

`ItemDto` is an application DTO. Do not add a `get(URI arbitraryUrl)` overload. Bound response/decode sizes and handle statuses/timeouts per contract.

### 17.3. Clients per Trust Boundary

Catalog, Billing, and Shipping can use separate clients and pools because they differ in API keys, mTLS, proxies, base URLs, retry policies, and redirects. Never use an interceptor that attaches a Billing token on a client permitting public URLs.

## 18. WebClient and Reactor Netty: Filters Do Not Replace DNS/Egress

Example connector that disables auto-follow redirects:

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient reactorTransport = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(8));

WebClient catalog = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(reactorTransport))
        .build();
~~~

The request accepts only a valid SKU:

~~~java
public Mono<ItemDto> find(String sku) {
    if (sku == null
            || !sku.matches("[A-Za-z0-9_-]{1,48}")) {
        return Mono.error(
                new IllegalArgumentException("Invalid SKU"));
    }
    return catalog.get()
            .uri("/v1/items/{sku}", sku)
            .retrieve()
            .bodyToMono(ItemDto.class);
}
~~~

An `ExchangeFilterFunction` can inspect `ClientRequest.url()`, yet it sees only the **logical URI**. A filter does not prove which IP the socket connects to; redirects or recovery can occur beneath the filter. If you operate a public URL fetcher, enforce DNS/IP policy at connection creation or in an outbound proxy, not solely in a filter.

For reactive streaming:

- Caller cancellation must propagate to the connector/stream; never hide `subscribe()` inside a service.
- Do not buffer an unbounded `Flux<DataBuffer>` into memory.
- Configure max-in-memory for decoders and an upper bound on total bytes.
- Bound concurrency, rate, and pool acquire/response deadlines.
- Release/clean up `DataBuffer` instances according to framework ownership.

## 19. One Logical Request Can Trigger Multiple Network Exchanges

| Trigger | What Changes | Policy |
| --- | --- | --- |
| HTTP 302 | Host/path/scheme | Re-validate hop or disable redirects |
| 307/308 | May preserve method/body | Never blindly replay body/auth to a new target |
| Auth challenge | Attaches credentials | Match origin and audience |
| DNS retry | IP may change | Validate on each new connection |
| Pool reuse | Existing socket reused | Identity/policy still valid |
| Proxy resolver | Proxy decides the IP | Enforce at proxy |
| HTTP/2 coalescing | One socket serves multiple origins under conditions | Test policy and TLS |
| Timeout retry | Creates extra attempts | Do not amplify network scanning |

You must distinguish `logical_operation_count`, `attempt_count`, and `network_exchange_count` in observability. If a transport retries an app-validated request without re-running IP validation when creating a new connection, SSRF risk remains.

Retries are allowed according to error type, idempotency, body replayability, deadline, and quota; a timeout after POST does not prove the server did not commit.

## 20. Limiting Time and Size to Prevent Blind SSRF/DoS

Even when response content is not returned to the caller, an attacker can infer network topology from status/latency or force the server to hold connections and memory indefinitely.

| Budget | Purpose |
| --- | --- |
| URL length | Prevent input/parser abuse |
| DNS timeout | Avoid waiting indefinitely on resolver |
| Connect timeout | Bound socket establishment |
| Pool acquire timeout | Avoid unbounded queueing |
| Read-idle timeout | Prevent slow peers from holding connections |
| Overall deadline | Covers redirects, retries, and body |
| Max redirect hops | Stop loops/chains |
| Max response bytes | Prevent unbounded memory/disk usage |
| Decompressed size limit | Defeat decompression bombs |
| Concurrent fetch limit | Isolate load sources |
| Rate/quota per caller | Prevent server from being used as a scanner |
| Content-Type allowlist | Restrict permitted business data types |

Never return details like "port 8443 on 10.0.0.6 connection refused" or raw internal IPs/stack traces to the caller. Backend logs can record failure kind, policy, and a controlled correlation ID without exposing raw URLs containing secrets.

Specific timeout and byte-cap values must derive from SLOs, payload sizes, upstream quotas, and load; no single number fits every service.

## 21. Safe SSRF Testing: URL Policy, DNS, and Redirects

SSRF testing should run in an isolated environment using fake resolvers, local test servers, and fake egress policies. Never send real requests to production cloud metadata, admin endpoints, or internal networks to "prove" a vulnerability.

### 21.1. Testing URL Parsing

| Illustrative Input | Expected for `VendorFileUrlPolicy` |
| --- | --- |
| `https://files.partner.example/public/files/a_17` | Allow at URL syntax layer |
| `http://files.partner.example/public/files/a_17` | Reject scheme |
| `https://files.partner.example.evil.test/public/files/a_17` | Reject lookalike host |
| `https://files.partner.example@evil.test/public/files/a_17` | Reject userinfo/host |
| `https://user@files.partner.example/public/files/a_17` | Reject userinfo |
| `https://files.partner.example:8443/public/files/a_17` | Reject port |
| `https://files.partner.example/public/files/a_17?x=1` | Reject query |
| `https://files.partner.example/private/admin` | Reject path |
| `https://files.partner.example/public/files/../admin` | Reject traversal |
| `https://files.partner.example/public/files/%2e%2e` | Reject percent-encoded path |
| `https://127.0.0.1/public/files/a_17` | Reject host |
| `https://[::1]/public/files/a_17` | Reject host |
| `file:///etc/hosts` | Reject scheme/host |
| `//files.partner.example/public/files/a_17` | Reject scheme-relative input |
| URL with tab, CR/LF, NUL, or backslash | Reject |
| URL exceeding maximum length | Reject |

URLs allowed at the syntax layer are **not yet** considered safe destinations until actual IP/egress enforcement is also verified.

### 21.2. JUnit 5 Example

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VendorFileUrlPolicyTest {
    private final VendorFileUrlPolicy policy =
            new VendorFileUrlPolicy();

    @Test
    void acceptsOnlyApprovedFileRoute() {
        var uri = policy.validate(
                "https://files.partner.example/public/files/a_17");
        assertEquals("files.partner.example", uri.getHost());
    }

    @Test
    void rejectsLookalikeHost() {
        assertThrows(IllegalArgumentException.class, () ->
                policy.validate(
                        "https://files.partner.example.evil.test"
                        + "/public/files/a_17"));
    }

    @Test
    void rejectsUserInfoAndAlternatePort() {
        assertThrows(IllegalArgumentException.class, () ->
                policy.validate(
                        "https://user@files.partner.example"
                        + "/public/files/a_17"));

        assertThrows(IllegalArgumentException.class, () ->
                policy.validate(
                        "https://files.partner.example:8443"
                        + "/public/files/a_17"));
    }
}
~~~

These tests verify parser and allowlist code only; they do not prove DNS-to-connect or proxy enforcement. Passing these tests does not mean an arbitrary URL fetching feature is SSRF-safe.

### 21.3. Fake DNS Rebinding Scenario

Design a fake DNS that returns:

~~~text
Lookup during validation step: public TEST-NET address
Lookup during connect step: private address
~~~

Assertions to include:

1. If the connector attempts to use the private IP, the validated dialer or egress gateway must reject it.
2. If the validated IP cannot be pinned at socket creation, fail closed.
3. When A and AAAA contain both public and special addresses, never select the special address.
4. For CNAME chains, policy must check the final resolved candidates.
5. DNS lookups performed at a proxy must obey the proxy's policy.
6. Every redirect hop re-runs the full policy.
7. Reused connections must preserve appropriate destination identity.

Do not attempt to fix this by resolving DNS once in a controller and letting `HttpClient.send(uri)` resolve it again.

### 21.4. Two HTTP Test Servers for Redirects

Server A represents an allowed host; Server B simulates a forbidden destination. A returns a 302 response with `Location` pointing to B. Verify:

- With auto-follow disabled, B receives **0** requests.
- When manual-follow is implemented, policy rejects B before opening a socket.
- A's Authorization, Cookie, API key, and request body are not forwarded to B.
- Redirect loops terminate under hop/deadline budgets.
- Scheme-relative `Location` like `//other.example/path` does not bypass host checks.

To verify real transport behavior, use MockWebServer/WireMock or an HTTP test server exercised through the actual production connector; mocking the API service method does not prove follow-up behavior.

## 22. Test Matrix for Real Destinations and Egress

| Group | Scenario | Expected |
| --- | --- | --- |
| IPv4 | 127.0.0.1, RFC1918 | Reject |
| IPv4 special | 0/8, link-local, CGNAT, reserved | Do not treat as globally public |
| IPv6 | ::1, fc00::/7, fe80::/10 | Reject |
| IPv4-mapped IPv6 | ::ffff:127.0.0.1 | Unmap/classify before check |
| NAT64 | IPv6 translator to private IPv4 | Cannot bypass IPv4 deny |
| Hostname | Unicode IDN or punycode | Clear canonicalization/test policy |
| DNS | Public A and private AAAA | Do not dial private IP |
| DNS | CNAME pointing to special IP | Reject |
| DNS | Answer changes between check/dial | TOCTOU blocked |
| Proxy | Proxy resolves internal target | Proxy enforcement |
| Redirect | 302 to internal IP | Reject |
| Redirect | HTTPS → HTTPS different host | Reject if outside allowlist |
| Pool | Existing connection for wrong origin | Do not reuse outside trust policy |
| HTTP/2 | Connection coalescing | No policy or credential bypass |
| Headers | Copy inbound Authorization | Forbidden or strict allowlist |
| Timeout | Slow DNS/connect/body | Bounded by overall deadline |
| Response | Huge body or compression bomb | Bound bytes and release |
| Abuse | Rate/concurrency over quota | Throttle |
| Observability | Policy rejection | Reason recorded without leaking secrets |

### 22.1. Cross-Checking Multiple Parsers

Compare parse outcomes across `java.net.URI`, Spring URI builders, client connectors, and proxies. Specifically test `@`, backslashes, Unicode, trailing DNS dots, IPv6 brackets/zone identifiers, percent-encoding, and path normalization. **Security decisions must match the destination the transport actually uses**, not how a regex interprets a URL.

## 23. Observability and Incident Response

A structured event when an outbound destination is blocked:

~~~json
{
  "event": "outbound_destination_blocked",
  "component": "document-import-fetcher",
  "operation": "importDocument",
  "policy": "public-url-v1",
  "reason": "PRIVATE_OR_SPECIAL_IP",
  "protocol": "HTTPS",
  "attempt": 1,
  "redirectHop": 0,
  "correlationId": "req-7c2"
}
~~~

Never log raw URLs if they may contain query tokens, usernames/passwords, or log-injection payloads. If hostnames/IPs must be stored for investigation, enforce access controls, masking, and retention per security policy. Avoid high-cardinality metric labels from user-input hostnames/IPs/operation IDs.

### 23.1. Recommended Metrics

- `outbound_destination_rejections_total` by reason/policy.
- `outbound_dns_resolution_failures_total`.
- `outbound_redirect_rejections_total`.
- `outbound_request_timeouts_total`.
- `outbound_response_size_rejections_total`.
- `outbound_active_fetches` and `outbound_pending_acquires`.
- `egress_firewall_denies_total` from network/proxy.
- `outbound_unknown_target_attempts_total` if a public fetcher exists.

Distinguish **application policy rejection** (no network call) from **HTTP error status** from upstream and **transport error** (DNS/TCP/TLS/timeout). Do not fabricate fake 403/500 statuses that confuse logging.

### 23.2. Runbook When SSRF Is Suspected

1. Restrict or temporarily disable arbitrary URL fetching according to incident scope.
2. Inspect network egress logs and policy denies; never call real metadata yourself to reproduce.
3. Analyze input source, principal, request path, redirects, and DNS resolution.
4. Check whether token headers, cookies, or internal data were forwarded.
5. If credentials may have been exposed, rotate/revoke per incident runbook.
6. Fix trust boundaries, validated dialer, redirect rules, and egress policies.
7. Add regression tests using mock DNS and test servers.
8. Monitor rollout and update threat models and least privilege.

Do not simply add one IP to a denylist and consider the incident resolved. Find out **why external input was allowed to decide the destination**.

## 24. Practical Scenario: Import, Preview, and Webhook

An application has three requirements:

- **Catalog:** download a report by `reportId`; the server knows the upstream ahead of time.
- **URL preview:** fetch title/thumbnail of a user-entered public website.
- **Webhooks:** invoke a tenant-registered callback URL when a job finishes.

### 24.1. Dedicated Design per Use Case

**Catalog:** user passes `reportId`, server builds a fixed HTTPS URL from config. Catalog token is attached only for the Catalog host; redirects disabled. Validate `reportId` against path grammar.

**URL preview:** use a separate public-fetching worker in network isolation, behind a proxy/egress enforcing public-only policy; do not carry internal service bearer tokens. URL parser, DNS-to-dial binding, redirect revalidation, response byte/time/concurrency quotas, safe HTML handling, and logging are protected. If these layers are not yet in place, do not launch arbitrary URL fetching.

**Webhooks:** implement registration/ownership verification where needed, store normalized URL and policy version, revalidate at send time, cap redirects, and retry with an event idempotency key. A dedicated webhook gateway prevents the core business service from having outbound access to uncontrolled networks.

### 24.2. Exercises

1. Draw trust boundaries for the three flows and identify which sources carry untrusted URLs.
2. Replace `import(String url)` with `import(String reportId)` in Catalog.
3. Implement `VendorFileUrlPolicy` with route grammar and negative tests.
4. Design a fake resolver and dialer demonstrating rebinding prevention.
5. Configure JDK HttpClient `Redirect.NEVER` and Reactor Netty `followRedirect(false)`.
6. If manual redirects are required, re-validate the entire target/IP on every hop.
7. Isolate auth/clients/pools across Catalog, public preview, and webhook worker.
8. Configure overall deadlines, byte caps, rate/concurrency quotas, and cancellation.
9. Verify the network proxy does not resolve/dial internal or metadata addresses.
10. Test IPv4/IPv6/special ranges, lookalikes, DNS rebinding, redirects, and proxy.
11. Simulate slow responses, large streams, retry storms, and service shutdown.
12. Build structured events that reveal neither raw URLs, tokens, nor private data.

**Acceptance criteria:** untrusted input cannot initiate outbound connections outside policy; cannot bypass via DNS, redirects, or proxy; credentials are isolated; HTTP resource budgets are explicit and tested.

## 25. Common Mistakes and How to Fix Them

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| `url.startsWith("https://trusted")` | Lookalike hostname/userinfo | Parsed exact origin |
| `url.contains("partner.example")` | Host can appear in query/path | Check `URI.getHost()` |
| Blocking only `127.0.0.1` | Multiple loopback/IPv6/numeric forms | Binary IP classification |
| Blocking only RFC1918 | Misses special ranges and metadata | Full IP policy + egress |
| DNS precheck then `client.send(uri)` | TOCTOU | Validated dialer/proxy |
| Checking only one A record | AAAA/private candidate skipped | Check all candidates, dial approved IP |
| `Redirect.NORMAL` for untrusted URLs | Unknown HTTPS host still followed | `Redirect.NEVER`/per-hop policy |
| Treating Spring `baseUrl` as an allowlist | Absolute URI bypass | Accept IDs only, policy at connector |
| Copying all inbound headers | Credential leakage | Outbound header allowlist |
| Proxy does not check destination | Proxy still dials special IP | Egress enforcement at proxy |
| Assuming TLS alone stops SSRF | Internal host has valid TLS | Destination policy and TLS |
| Relying on `isSiteLocalAddress()` alone | Misses special IPv4/IPv6 | IANA-aware IP policy |
| Creating an HTTP client per request | Pool churn, hard-to-manage state | Reuse per trust boundary |
| `BodyHandlers.ofString()` on arbitrary body | Unbounded memory | Bounded streaming |
| Retries/network calls without deadline | Scan amplification, DoS | Budget, backoff, cancellation |
| Logging raw URLs | Query secrets and injection | Redacted structured fields |
| Testing SSRF against production metadata | Credential exposure/incident risk | Fake services and isolated lab |

## 26. Production Checklist for Outbound URL Fetchers

1. Is a full URL actually needed, or is a provider/resource ID enough?
2. Are URLs from external HTTP, DB, queues, and webhooks treated as untrusted?
3. Are scheme, host, port, userinfo, fragment, and query/path strictly controlled?
4. For fixed upstreams, is there an exact origin allowlist rather than substring checks?
5. For arbitrary public URLs, are there a dedicated worker and network egress restrictions?
6. Are A/AAAA/CNAME, private IPv4, IPv6, link-local, special, mapped, and NAT64 handled?
7. Is the connected address bound to the validated IP rather than chosen later by another resolver?
8. Does the proxy/dialer enforce the right host/IP/port/protocol?
9. Are redirects disabled by default, or does every hop have revalidation and a hop limit?
10. Are outbound methods, headers, auth tokens/cookies, and bodies restricted?
11. Are auth/cookies/connection pools isolated per origin/tenant?
12. Are connect/pool/read/overall timeouts, cancellation, and retries budgeted?
13. Are response size, decompression, content-type, and storage limits enforced?
14. Are there global/per-tenant concurrency quotas to prevent scanning/DoS?
15. Are malformed URLs, IDN, IPv4/IPv6/special ranges, and parser differentials tested?
16. Are fake DNS rebinding tests, proxy DNS tests, and two-server redirect tests in place?
17. Does network policy block cloud metadata and control plane endpoints the fetcher does not need?
18. Do metrics/logs record failure reasons without exposing raw input/secrets/PII?
19. Are alerts and runbooks ready for SSRF attempts and credential compromise?
20. Are regression tests re-run when upgrading JDK, Spring, Netty, proxy, and DNS config?

## 27. References and Standards

- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): URL/domain allowlist, DNS rebinding, IP enforcement, redirects, and cloud metadata.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): TLS, authentication, and input validation.
- [OWASP — SSRF attack overview](https://owasp.org/www-community/attacks/Server_Side_Request_Forgery): trust boundary and SSRF consequences.
- [IANA — IPv4 Special-Purpose Address Registry](https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml): special IPv4 address blocks.
- [IANA — IPv6 Special-Purpose Address Registry](https://www.iana.org/assignments/iana-ipv6-special-registry/iana-ipv6-special-registry.xhtml): special IPv6 address blocks.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): redirect policy, proxy selection, timeout, and lifecycle.
- [Java 21 — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): URI parsing, authority, and raw path/query.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, request factory, and URI building.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive client, filters, and body lifecycle.
- [Reactor Netty — HTTP client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection providers, redirects, timeouts, and metrics.

Illustrative code snippets must be tested against the application's actual transport and proxy. Official dependency documentation and deployment egress network policies are always part of the threat model.

## 28. Key Takeaways

1. **SSRF happens when external input controls where the server sends requests**, leveraging the server's own network privileges.
2. **Whenever possible, do not accept URLs:** accept resource IDs and build routes to fixed upstreams.
3. **Parse the URI and enforce exact origin, path, port, and userinfo**; never use substring or prefix matching.
4. **Hostname allowlisting alone does not stop DNS rebinding.** Validation must bind the approved IP to the actual connection, or enforce it at a trusted proxy.
5. **IP policy must cover IPv4/IPv6 and special-purpose ranges**, including link-local, metadata, mapped, and NAT64 where applicable.
6. **Redirects must be disabled or re-validated per hop**, never trusting the initial URL alone.
7. **Proxies, DNS, connection pools, and HTTP/2** must obey the same destination policy; application-only filters are not enough.
8. **Never forward inbound credentials/headers arbitrarily**, and separate public fetchers from clients carrying internal secrets.
9. **Bound methods, bytes, timeouts, concurrency, retries, and streaming** to prevent blind SSRF and resource exhaustion.
10. **Test with fake resolvers/servers in an isolated lab**, never probing production cloud metadata.
11. **Defense in depth:** application policy, validated dialer/egress firewall, TLS, IAM least privilege, and monitoring.

A reliable HTTP client does more than construct the right URI, headers, and body. It ensures **the address the real socket connects to stays within authorized scope**, even when input, DNS, redirects, proxies, and retries vary. Combining business-identifier APIs, tight allowlists, DNS-to-dial binding, egress network policy, and controlled testing forms the foundation of SSRF prevention for service-integration applications.
