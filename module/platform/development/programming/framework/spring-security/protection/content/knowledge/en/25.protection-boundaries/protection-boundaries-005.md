# SSRF and Outbound Connection Destination Controls

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security protects **inbound** requests to your application via authentication, authorization, CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session management. Yet many applications also **actively issue outbound requests**: fetching images from URLs, generating link previews, calling webhooks, importing documents from cloud storage, reading page metadata, verifying callbacks, or downloading files for conversion.

If a user can control **which destination the server connects to**, an attacker can abuse the server's own network access to reach resources inaccessible from outside. This is **Server-Side Request Forgery (SSRF)**. Enabling Spring Security does not automatically add egress controls to `HttpClient`, `RestClient`, `WebClient`, vendor SDKs, or other URL-fetching libraries.

This lesson belongs to the **Protection Boundaries** chapter and focuses on the question:

> **When application code is allowed to make an outbound request, who decides the scheme, hostname, resolved IP, port, redirect path, and data permitted to be sent or received?**

For example, an authorized user submits:

```text
POST /link-previews
Content-Type: application/x-www-form-urlencoded
Cookie: JSESSIONID=...

url=http://169.254.169.254/latest/meta-data/
```

If the backend fetches this URL directly, the request may target a cloud environment's internal metadata service rather than a public website. This is an example of a **destination that must be rejected**, not a URL to probe on real infrastructure. Different cloud platforms enforce distinct metadata policies, so never assume that exact endpoint works across every environment.

The preferred defense is **never accepting arbitrary URLs**: let the user supply a resource ID or name, and have the server construct the URL against an **organization-controlled origin**. If business rules genuinely require dynamic URLs, combine validation, DNS/connection policy, redirect controls, TLS, network restrictions, and payload/response caps. A single regex or checking "host does not contain `localhost`" is not enough.

Examples follow Java 17+, Spring Boot 3.x, and Spring Security 6.x conventions; Servlet examples use JDK `java.net.http.HttpClient`, and Reactive examples use Spring `WebClient` with Reactor Netty. Addresses like `*.example.test` are illustrative placeholders and must be replaced with your organization's real hostnames. Most code snippets are intentionally narrow examples, not a general-purpose internet URL-fetching service.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify SSRF risks across URL previews, webhooks, import-from-URL features, image fetchers, PDF/HTML renderers, OAuth/JWKS integrations, and SDKs that make outbound calls.
- Distinguish Spring Security's **inbound HTTP authorization** from application and infrastructure **outbound destination authorization**.
- Explain why CORS, CSRF, CSP, HSTS, HTTP firewall, and `ROLE_USER` do not prevent the server from reaching internal addresses.
- Design APIs that **accept only resource IDs**, combining them with a server-fixed origin instead of accepting full URLs.
- Validate scheme, host, port, userinfo, URL parsing, and redirects against an **allowlist**, never relying solely on a blocklist.
- Understand DNS rebinding and **TOCTOU** mismatches between DNS validation time and HTTP client connection time.
- Specify requirements for IPv4/IPv6 handling, multiple DNS answers, loopback/link-local/private/reserved ranges, and the actual connected IP.
- Configure JDK `HttpClient` and Reactor Netty `WebClient` with auto-redirects disabled, timeouts, and response limits.
- Avoid forwarding cookies, `Authorization`, sensitive metadata, or raw responses from untrusted outbound targets.
- Write tests for URL policies, MockMvc/WebTestClient, fake upstreams, and network checks to verify both application rules and egress rules.
- Build a production checklist covering firewalls/proxies, IAM, secrets, rate/size limits, tracing, and anomaly detection.

## 2. SSRF Boundaries: Inbound Requests and Outbound Requests Are Separate Concerns

```mermaid
flowchart TD
    U["Browser / HTTP client"] --> P["Ingress / reverse proxy / TLS"]
    P --> S["Spring Security inbound filter chain"]
    S --> C["Controller: receives resourceId or URL"]
    C --> A["Application service: business authorization"]
    A --> V{"Outbound destination policy"}
    V -- "Deny" --> X["Appropriate 400/403, no connection opened"]
    V -- "Allow" --> E["HTTP client / SDK / redirect & DNS"]
    E --> F["Outbound proxy / network firewall"]
    F --> G["Actual target via DNS + TCP/TLS"]
    G --> H["Limit response, parse data"]
    H --> C
```

Different stages answer different questions:

| Boundary | Question | Enforcing Component |
| --- | --- | --- |
| **Inbound** | Is the user allowed to invoke this preview/import feature? | Spring Security authn/authz, CSRF for unsafe browser requests |
| **Business** | May this user preview this document? Are they within quota? | Service/domain policy |
| **Destination** | Which hostname, scheme, and port may the server call? | Application destination policy + HTTP client configuration |
| **Resolution/connection** | Are the **actual** TCP/TLS IP and port permitted? | Controlled DNS/connector + egress proxy/firewall |
| **Outbound identity** | Are any tokens/cookies/secrets sent, and only to the right partner? | Application secret policy, outbound client config |
| **Response** | Should the body be read, redirected, parsed, and returned to the client? | Bounded response processing + content validation |
| **Operations** | Are outbound frequency, duration, logging, and costs bounded? | Service quotas, circuit breakers, metrics, infra |

**A 403 CSRF rejection on an inbound request does not mean all outbound costs are controlled** if another filter or component runs outbound calls before security. Conversely, an authenticated user with a valid CSRF token **has no right to pick arbitrary network destinations reachable by the server**.

### 2.1. Why SSRF Is Dangerous Even Without Returning a Response

Two common variants:

- **Non-blind SSRF:** the backend fetches a URL and returns the status, body, or derived content to the user. If the target is internal, internal data can leak directly.
- **Blind SSRF:** the backend does not return the body, yet still sends the request. Attackers can observe side effects such as callbacks to attacker-controlled servers, state changes on internal endpoints, or timing differences. Suppressing raw bodies **reduces direct leakage**, yet does not eliminate SSRF.

Beyond data access, a server often possesses internal network reachability, private DNS, service identities, and cloud permissions unavailable to external clients. SSRF therefore creates a **confused deputy**: a low-privilege user tricks a high-privilege service into acting on their behalf.

### 2.2. Features Prone to Hidden Outbound Requests

| Feature | Controlled Input | Where Outbound Occurs |
| --- | --- | --- |
| Link preview | Article URL | Backend HTML/metadata fetcher |
| Image import | `imageUrl` | Image downloader/thumbnailer |
| HTML-to-PDF | URLs in `img`, `link`, CSS `url(...)` | HTML renderer fetching subresources |
| Webhooks | Callback URL | HTTP sender / queue worker |
| URL screenshot | Page address | Server-side headless browser |
| SSO/OIDC/JWKS | Issuer/JWKS URL | Identity integration |
| Document converter | Links or embedded resources | Converter, parser, renderer |
| Feed/RSS reader | Feed URL | Scheduler/worker |
| Object-storage import | Bucket/key/URL | Storage SDK or presigned URL downloader |
| Image proxy / CDN transform | External image URL | Image fetcher/cache |
| WebSocket / server-side callback | Client-chosen host/path | Outbound socket client |

Do not just grep for `new URL`. SDKs, HTML parsers, XML libraries, headless browsers, media thumbnailers, and storage adapters can also open network connections when processing untrusted content.

## 3. Targets Attackers Try to Reach

SSRF is a **connection destination** issue, independent of any fixed payload. Destinations to restrict typically include:

- **Loopback:** `127.0.0.0/8` and `::1` — services bound only to the local host.
- **Private networks:** `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, IPv6 ULA `fc00::/7`.
- **Link-local:** `169.254.0.0/16`, IPv6 `fe80::/10`; many cloud platforms place metadata endpoints in this range or at dedicated addresses.
- **Other special-use destinations:** unspecified, multicast, carrier-grade NAT, reserved ranges, IPv4-mapped IPv6 addresses, and alternative representations of the same IP.
- **Internal DNS names:** `db.internal`, `service.namespace.svc.cluster.local`, or organization-private hostnames.
- **Internal service ports:** admin APIs, caches, queues, search clusters, admin UIs, debug endpoints, metadata services, sidecars.
- **Unapproved external hosts:** third-party URLs not approved by the organization, which might receive data or credentials if the backend sends them.

This list **only identifies risk categories**, not a complete CIDR list to copy into a homegrown `isSafeIp`. Production rules must understand environment-specific IPv4/IPv6 classification, all special-use ranges, and above all **allow only the destinations actually needed**.

### 3.1. Example Risky Path

```text
POST /preview?url=https://untrusted.example.test/redirect
        |
        v
Backend checks initial URL has HTTPS scheme
        |
        v
HTTP client auto-follows Location header
        |
        v
Location: http://127.0.0.1:8080/admin
        |
        v
Backend sends request to internal service
```

This is a **dangerous redirect chain**. Validating only the initial URL while letting the client auto-follow redirects bypasses the policy on the subsequent hop.

### 3.2. Mindsets That Lead to SSRF

- "The user is logged in with `ROLE_PREVIEWER`, so their URL is trustworthy."
- "CORS blocks other websites, so the backend cannot call external hosts."
- "Allowing only URLs starting with `https://trusted.example.test` is enough." — prefix string matching can accept unintended authorities.
- "Blocking the string `localhost` is enough." — IP literals, DNS names, IPv6, and alternate IP notations still work.
- "I resolved DNS and checked for private IPs once, so we're safe." — DNS can change between check and connect.
- "The response isn't displayed, so there is no SSRF." — blind SSRF still causes side effects.
- "There is no `RestTemplate` in the codebase, so there are no outbound calls." — SDKs and libraries still make network calls.

## 4. Preferred Strategy: **Never Let the User Choose the Origin**

Instead of accepting:

```json
{
  "url": "https://some-host.example.test/v1/documents/123"
}
```

let the user supply **a resource identifier**:

```json
{
  "documentId": "doc_123"
}
```

The application determines the destination itself:

```text
Server-configured origin:
https://api.partner.example.test

Developer-defined route:
/v1/documents/{documentId}

User-supplied value:
doc_123    (validated as an identifier, not a URL)
```

**Security benefit:** users cannot select the hostname, scheme, port, userinfo, or internal endpoint. This design removes most of the arbitrary-URL SSRF attack surface. Still, you must trust partner DNS, protect actual connections, enforce timeouts, restrict egress, and scope credentials, because even a fixed host can be misconfigured or abused via DNS/proxy issues.

### 4.1. Accept Only Strictly Constrained Identifiers

```java
import java.util.regex.Pattern;

public final class DocumentIdPolicy {

    private static final Pattern VALID =
            Pattern.compile("[A-Za-z0-9_-]{1,40}");

    private DocumentIdPolicy() {}

    public static String requireValid(String value) {
        if (value == null || !VALID.matcher(value).matches()) {
            throw new IllegalArgumentException(
                    "Invalid documentId");
        }
        return value;
    }
}
```

Here, the regex **validates the grammar of a resource ID**, not an arbitrary URL. When an ID allows only ASCII letters, digits, `_`, and `-`, it cannot contain `/`, `?`, `#`, `@`, `:`, or URL delimiters that alter the origin.

Real systems may use different ID formats (UUIDs, opaque slugs, integers). If slashes or Unicode are ever needed, use proper path-segment URI builders/encoding, and still **never accept a user-supplied authority**.

### 4.2. Do Not Try to Fix SSRF by "Sanitizing URLs" Like HTML

HTML escaping, SQL parameterization, and CSRF tokens are not outbound destination authorization. A URL can be completely safe to **render as text** while still unsafe for the **backend to connect to**.

Likewise, output encoding is still needed when displaying a preview title in HTML, yet does not replace checking where the server fetched it from. Keep these boundaries distinct in design and testing.


## 5. Servlet: Calling a Fixed Partner via Java HttpClient

Suppose the app provides a partner document preview feature. The user supplies only `documentId`; the hostname and route come from **trusted server configuration**. The HTTP client does not forward inbound session cookies to the partner, never follows redirects automatically, and enforces timeouts and response size caps.

### 5.1. Configure an Independent Outbound Client

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PartnerClientConfiguration {

    @Bean
    HttpClient partnerHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean
    PartnerDocumentGateway partnerGateway(
            HttpClient partnerHttpClient,
            ObjectMapper objectMapper) {

        // Only config/deployment controls this destination.
        // Never take the base URL from an HTTP request.
        URI trustedBase = URI.create(
                "https://api.partner.example.test/");

        return new PartnerDocumentGateway(
                partnerHttpClient, objectMapper, trustedBase);
    }
}
```

JDK `HttpClient` does not follow redirects by default; setting `Redirect.NEVER` makes the contract explicit during review. Java `HttpClient` also supports a default or custom `ProxySelector`. If outbound traffic routes through an egress proxy, verify the actual proxy, bypass paths, hostnames, and gateway policies; never assume client config alone blocks every network destination.

Never disable TLS certificate or hostname verification to talk to test servers. Production must enforce proper TLS hostname verification and a managed trust store. If the partner requires mTLS or bearer tokens, configure them exclusively **for that partner client** and avoid forwarding inbound credentials.

### 5.2. DTO Returning Only Required Data

```java
public record PartnerPreview(
        String title,
        String summary) {
}
```

We **do not pass raw HTML bodies** or partner response headers back to the browser. Extract only the needed JSON fields, cap response size, and render text safely as text in the UI.

### 5.3. Gateway: Fixed Origin, Bounded Response, No Redirects

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.Objects;

public final class PartnerDocumentGateway {

    private static final int MAX_BYTES = 64 * 1024;

    private final HttpClient client;
    private final ObjectMapper json;
    private final URI trustedBase;

    public PartnerDocumentGateway(
            HttpClient client,
            ObjectMapper json,
            URI trustedBase) {
        this.client = Objects.requireNonNull(client);
        this.json = Objects.requireNonNull(json);
        this.trustedBase = Objects.requireNonNull(trustedBase);

        if (!trustedBase.isAbsolute()
                || trustedBase.getHost() == null
                || !trustedBase.getPath().endsWith("/")) {
            throw new IllegalArgumentException(
                    "Trusted base must be an absolute origin/path ending with '/'");
        }

        // This configuration must stay fixed in trusted deployment config.
        // In production, verify the HTTPS scheme and exact
        // organization-approved hostname.
    }

    public PartnerPreview preview(String documentId)
            throws IOException, InterruptedException {

        String id = DocumentIdPolicy.requireValid(documentId);

        // ID contains no / ? # @ :, so it cannot alter the authority.
        URI target = trustedBase.resolve("v1/documents/" + id);

        HttpRequest request = HttpRequest.newBuilder(target)
                .GET()
                .timeout(Duration.ofSeconds(4))
                .header("Accept", "application/json")
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream stream = response.body()) {
            // Includes 301, 302, 303, 307, 308: never follow Location.
            if (response.statusCode() != 200) {
                throw new IOException("Unexpected upstream status");
            }

            String contentType = response.headers()
                    .firstValue("Content-Type")
                    .orElse("")
                    .toLowerCase(Locale.ROOT);

            if (!contentType.startsWith("application/json")) {
                throw new IOException("Invalid upstream content type");
            }

            // Read at most MAX_BYTES + 1; reject if over limit.
            byte[] body = stream.readNBytes(MAX_BYTES + 1);
            if (body.length > MAX_BYTES) {
                throw new IOException("Upstream response too large");
            }

            PartnerPreview result =
                    json.readValue(body, PartnerPreview.class);

            if (result == null
                    || result.title() == null
                    || result.title().length() > 200
                    || result.summary() == null
                    || result.summary().length() > 2_000) {
                throw new IOException("Invalid upstream data");
            }

            return result;
        }
    }
}
```

Defensive highlights:

1. `documentId` has a strict grammar; it cannot inject `http://...`, `//host`, or path traversal into the path.
2. `trustedBase` comes strictly from **config/deployment**, never from forms, queries, headers, or user-editable records. Production should validate the exact origin at startup rather than allowing runtime overrides.
3. `Redirect.NEVER` ensures 3xx responses **do not automatically trigger a second request**. The gateway also rejects any non-200 status.
4. `connectTimeout` and per-request `timeout` prevent indefinite hangs in common cases.
5. Responses are size-bounded JSON rather than forwarding raw HTTP bodies/headers to users.
6. Inbound `Cookie`, `Authorization`, `Host`, `Forwarded`, and arbitrary request headers are never copied outbound.
7. `try-with-resources` closes the input stream even on redirects, errors, or oversized payloads.
8. Egress network policy is still mandatory: a fixed hostname **does not protect you if DNS, routing, or an outbound proxy is manipulated to connect to a forbidden IP**.

**Intentional scope note:** The constructor accepts `trustedBase` from code so tests can point to a fake server. In production runtime, the bean factory must inject a single approved URI with HTTPS and exact host verified at startup. Never wire that constructor argument to `@RequestParam url`. If multiple partners are needed, use a trusted enum/registry instead of arbitrary URLs.

### 5.4. Controller Accepts Only the ID and Hides Upstream Details

```java
import java.io.IOException;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class PartnerPreviewController {

    private final PartnerDocumentGateway gateway;

    public PartnerPreviewController(
            PartnerDocumentGateway gateway) {
        this.gateway = gateway;
    }

    @PostMapping("/partner-previews")
    PartnerPreview preview(
            @RequestParam String documentId) {

        try {
            return gateway.preview(documentId);
        } catch (IllegalArgumentException e) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid documentId");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Unable to fetch preview right now");
        } catch (IOException e) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_GATEWAY,
                    "Partner did not respond per contract");
        }
    }
}
```

Never expose `e.getMessage()` or upstream response bodies in HTTP errors returned to users. Logs should categorize failures (timeout, invalid content type, blocked 3xx, oversized response) without logging tokens, credentials, or raw bodies.

On Servlet, `client.send(...)` is blocking I/O. Limit concurrency/thread usage and enforce rate/quotas. Never call this method on the Reactor event loop in a WebFlux app.

### 5.5. Spring Security Protects Permission to Trigger Previews

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class PreviewHttpSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.POST,
                                "/partner-previews")
                            .hasRole("PREVIEWER")
                        .anyRequest().denyAll())
                .formLogin(login -> login.permitAll())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

Use **POST** instead of GET when an operation incurs significant outbound cost or creates business state, and protect it with CSRF when frontends use cookie sessions. This does not replace destination policy: a user with `ROLE_PREVIEWER` still must not choose arbitrary servers to call.

The demo security config denies undeclared routes. When integrating into a real app, account for login/logout, static assets, health checks, and other chains rather than registering competing catch-all chains by copying multiple examples.

### 5.6. Resource-Level Authorization Is Still Needed

If `documentId` identifies a per-tenant document in your application, before calling the partner also check:

- Is the actor authorized to view that document?
- Does the ID belong to the actor's organization/tenant?
- Has the actor exceeded their preview quota for the period?
- Are there data constraints forbidding sending that record to the partner?

`ROLE_PREVIEWER` checks feature access, **not access to every record**. The service/repository must enforce that business policy before initiating outbound calls.

## 6. When Dynamic URLs Are Mandatory: Validate Syntax and Hostname Allowlists

Some products genuinely need URL imports or webhook endpoints, where a single fixed origin is insufficient. Each **source/target URL** must be treated as a constrained capability rather than a free-form string.

Distinguish two models:

- **Known-partner allowlist:** users choose among pre-approved hosts/endpoints. Parse the URL and compare exact host, scheme, port, and path against the contract.
- **Arbitrary internet URLs:** users may pick unknown external hosts. This is far harder: **application validation must pair with a controlled resolver/connector, connection pinning, and deny-by-default network egress**. A regex or a pre-fetch `InetAddress.getAllByName` check is not enough.

### 6.1. Initial URL Validation Against an Exact Allowlist

The example below is only a **syntax/authority check** for two fixed partner hostnames; it is not a complete SSRF defense because it **does not control the actual IP used during TCP/TLS connect**.

```java
import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;
import java.util.Set;

public final class ApprovedUrlSyntax {

    private static final Set<String> ALLOWED_HOSTS =
            Set.of(
                    "feeds.partner.example.test",
                    "cdn.partner.example.test");

    private ApprovedUrlSyntax() {}

    public static URI parseAndCheck(String raw) {
        if (raw == null || raw.length() > 2048) {
            throw new IllegalArgumentException(
                    "Invalid URL");
        }

        try {
            URI uri = new URI(raw);
            String host = uri.getHost();

            if (!uri.isAbsolute() || uri.isOpaque()
                    || !"https".equalsIgnoreCase(uri.getScheme())
                    || host == null
                    || !ALLOWED_HOSTS.contains(
                            host.toLowerCase(Locale.ROOT))
                    || uri.getRawUserInfo() != null
                    || uri.getRawFragment() != null
                    || (uri.getPort() != -1 && uri.getPort() != 443)) {
                throw new IllegalArgumentException(
                        "Destination not allowed");
            }

            return uri;
        } catch (URISyntaxException ex) {
            throw new IllegalArgumentException(
                    "Invalid URL syntax");
        }
    }
}
```

**Sample policy:** HTTPS only; exact host in allowlist; default port or 443; no userinfo or fragment; must parse as an absolute non-opaque URI with a host. The allowlist uses ASCII hostnames; if your organization supports IDNs, Unicode, or IP literals, define explicit canonicalization rules and test them before comparison.

**What is still missing:**

- Does not inspect the **actual A/AAAA addresses** the connector will dial.
- Does not stop DNS rebinding or resolver/proxy mismatches.
- Does not validate path/query against business rules; many APIs need an explicit route allowlist too.
- Does not govern redirects, retries, or subrequests.
- Does not bound bytes, redirects, concurrency, HTTP methods, or credentials.
- Does not enforce outbound firewalls blocking forbidden network destinations.

Therefore, **never put `parseAndCheck(raw).toURL().openStream()` straight into production and call it SSRF-safe**.

### 6.2. Why Exact Host Matching Beats Arbitrary Prefix/Suffix Checks

Broken design example:

```java
// DO NOT USE to validate destination authority:
if (rawUrl.startsWith("https://trusted.example.test")) {
    fetch(rawUrl);
}
```

A string starting with that prefix can still carry another authority, userinfo, or path tricking parsers/redirects. Similarly, `host.contains("trusted.example.test")` matches unrelated domains, and `endsWith("trusted.example.test")` matches lookalikes lacking a dot boundary.

When business rules need only a few hosts, comparing **exact canonical hostnames** is best. If subdomain allowlists are needed, verify dot-separated label boundaries, public suffixes, IDNs, and true domain ownership rather than substrings. Even with a valid hostname, DNS can still resolve to the wrong IP at connect time.

### 6.3. URL Parsing Edge Cases to Watch

Variants to test depending on your parser and network stack:

- Userinfo `user@host` and authorities with multiple delimiters.
- Bracketed IPv6 literals, IPv4-mapped IPv6, and IPv6 zone IDs.
- Mixed-case hosts, trailing dots, IDN/punycode, and Unicode confusables.
- URL-encoded delimiters, backslashes, and percent-encoded host/path characters.
- Decimal/octal/hex IPv4 forms parsed differently across libraries.
- `http`/`https` mixed schemes or downgrade redirects.
- Unexpected ports, protocol-relative URLs `//host/path`, and opaque URIs.
- Relative vs. absolute `Location` headers in redirects.
- DNS returning multiple A/AAAA records where clients fall back after the first fails.

Never write your own regex URL parser. **The validating parser should share the same semantics as the connecting HTTP client**, backed by network policy inspecting actual destination IPs to close remaining gaps.


## 7. DNS Rebinding and the **Validate–Connect** Boundary

Even when the initial URL contains an allowlisted hostname, the **resolved IP address** can differ across DNS lookups or proxy paths. A classic bug resolves DNS at time A, then lets the HTTP client resolve the hostname again independently at time B.

### 7.1. TOCTOU: Two Lookups, Two Different Results

```mermaid
sequenceDiagram
    participant U as User / URL input
    participant V as Validator
    participant D as DNS resolver
    participant H as HTTP client
    participant N as Network

    U->>V: https://allowed.example.test/path
    V->>D: Resolve hostname (check time)
    D-->>V: A = allowed IP
    V-->>H: URL appears valid
    H->>D: Resolve hostname again (use time)
    D-->>H: A/AAAA = internal IP
    H->>N: Connect to internal IP
    Note over V,N: Validation and connection are inconsistent
```

This is **Time-of-Check to Time-of-Use (TOCTOU)**. If code runs:

```java
// Insufficient to prevent SSRF:
var addresses = java.net.InetAddress.getAllByName(host);
checkAddresses(addresses);

// Client then performs its own DNS lookup; there is no link
// between the checked IPs and the actual socket.
httpClient.send(requestToHost, bodyHandler);
```

then the policy does not guarantee the client dials one of the checked addresses. DNS rebinding, multiple A/AAAA answers, caches, retries, DNS proxies, or differing resolver configs can direct the socket to another IP.

### 7.2. Guarantees Needed on the Connection Path

When a service must fetch dynamic URLs, a stronger architecture guarantees:

1. **Parse authority** with a URL parser matching the HTTP client; allowlist scheme/hostname/port per business rules.
2. Resolve all A/AAAA records under consideration and check every address against the **network destination policy** (not just IPv4).
3. **Open sockets only to approved addresses**, without an unvalidated second DNS lookup at connect time.
4. Preserve the logical hostname for HTTP `Host`, TLS **SNI, and certificate hostname verification**. Never disable hostname verification when pinning IPs.
5. If the client tries another IP, retries, redirects, or reconnects, **every new connection** re-applies the same policy.
6. Enforce IP/port restrictions **at the actual socket or egress gateway**. Application-level DNS checks are defense in depth, not a replacement for network enforcement.

Doing this cleanly in Java requires an **HTTP connector or egress proxy capable of pinning verified endpoints**. Standard `HttpClient.send(URI)` or `WebClient.get().uri(URI)` does not automatically gain that guarantee just because your code called `InetAddress.getAllByName` earlier.

**Never build a naive arbitrary-URL fetcher with `URL.openStream` + regex + `getAllByName` and label it SSRF-safe.** Without connect-time IP pinning, restrict the feature to fixed origins or route all traffic through a dedicated, hardened egress gateway.

### 7.3. More Than Just `isSiteLocalAddress()`

Methods like `InetAddress.isSiteLocalAddress()` cover only narrow Java API categories; they **do not detect all special-use/reserved IPs**. An SSRF policy must account for:

- IPv4 loopback, private, link-local, unspecified, multicast, and other special-use ranges.
- IPv6 loopback, link-local, unique-local, multicast, unspecified, and scope identifiers.
- IPv4-mapped IPv6 addresses, NAT64, or alternate encodings resolving to the same host.
- Internal hostnames as well as external domains resolving to internal IPs.
- The IP/port actually selected by the proxy or connector, not merely the first record in a DNS response.
- **Organization-private networks** outside RFC 1918 that user-facing services still must never contact.

Do not turn the sample CIDR list in Section 3 into a standalone denylist. **Allowlisting only required networks/destinations** and denying everything else at egress provides far stronger control.

### 7.4. Even Allowlisted Domains Need DNS Monitoring

For fixed partners, enterprises can actively monitor DNS and egress:

- Alert if partner hostnames shift to unexpected, link-local, or loopback IPs.
- Control which DNS resolvers workloads use, along with cache/TTL behavior.
- Enforce firewall/gateway policies at **connect** time across both IPv4 and IPv6.
- Log requested hostnames and final connected IPs, while **never logging credentials or sensitive queries**.
- Verify partner certificates, SNI, and service identity.

DNS monitoring aids detection, yet **does not replace connect-time IP enforcement**. Moreover, an arbitrary public IP is not automatically safe; being outside RFC 1918 does not make a host trustworthy.

## 8. Network Egress: A More Reliable Line of Defense Than URL Blocklists

When a workload must fetch user-specified URLs, isolate that capability inside a **low-privilege network zone** rather than running it on application servers with access to databases, metadata, and internal admin services.

### 8.1. Isolated Outbound Worker Architecture

```mermaid
flowchart LR
    U["Authenticated user"] --> A["App / Spring Security / CSRF"]
    A --> Q["Job queue: URL + actor + policy"]
    Q --> W["Isolated fetch worker"]
    W --> V["Destination policy / safe resolver"]
    V --> P["Controlled egress gateway"]
    P --> E["Approved public endpoint"]
    P -. "Deny" .-> I["Loopback / cloud metadata / internal services"]
    W --> S["Bounded, sanitized result storage"]
    S --> A
```

An outbound worker can be designed with:

- **Zero network reachability** to internal DBs, admin ports, metadata endpoints, and sensitive subnets; deny-by-default egress.
- **Zero shared service credentials**; minimal IAM permissions.
- All outbound traffic forced through an egress proxy/gateway enforcing hostname/IP/port rules at connect time.
- Only HTTP/HTTPS and approved methods; if HTTP is unnecessary, use dedicated SDKs/protocols.
- CPU/memory/disk caps, response-size limits, concurrency caps, rate limits, and queue quotas.
- Audits and metrics recording actor and destination policy decisions without logging sensitive tokens/cookies/queries.

This isolation is especially valuable for **headless browsers, HTML/PDF renderers, and image crawlers**, which can fetch subresources beyond the initial URL.

### 8.2. Protecting Metadata and Cloud Identities

Many cloud environments expose **instance/workload metadata** or credential helpers over internal networks, link-local addresses, or local sockets. When SSRF lets a server query those endpoints, impact extends far beyond web data.

Defenses:

- Block outbound traffic to cloud metadata endpoints per your deployment platform; identify exact endpoints used by your cloud provider.
- Never grant broad IAM/cloud roles to URL fetchers.
- Enable platform metadata hardening when available (e.g., session/token-required metadata versions), without treating it as a substitute for **network isolation and destination validation**.
- Avoid deploying generic URL fetchers inside runtimes that hold secrets or infrastructure-admin permissions unless strictly necessary.
- Audit container host networking, sidecars, node metadata proxies, and service-mesh routing.

Metadata endpoints may exist at addresses other than `169.254.169.254`. Tailor rules to your actual cloud and architecture rather than assuming one hardcoded IP is complete.

### 8.3. Service Meshes, Proxies, and DNS Are Not Automatically SSRF-Safe

Routing through a proxy or service mesh **helps only if its policy actually blocks disallowed destinations**. An open forward proxy simply moves the SSRF pivot from the application node to the proxy.

Verify:

- Are there any direct-connect paths bypassing the proxy?
- Does the proxy or client resolve DNS, and who checks the resolved IP?
- Are IPv6, IPv4-mapped IPv6, NAT64, and all network routes covered?
- Are `CONNECT` tunnels restricted from dialing arbitrary ports?
- On redirects, can the connector issue a new request to an off-allowlist host?
- Does the sidecar/service mesh default-allow outbound traffic to internal services?
- Where are TLS verification and hostname checks enforced?

A network with no route to internal destinations provides crucial protection even if an application parser has a bug.

## 9. Redirects: Every Hop Is a New Outbound Request

An HTTP redirect is not merely metadata. If a client follows `Location` automatically, it can change **scheme, host, port, path, method, and where headers are sent**.

### 9.1. Redirect Status Codes to Check

| Status | Typical Meaning | SSRF Concern |
| --- | --- | --- |
| 301 Moved Permanently | Resource moved permanently | Can point to another origin. |
| 302 Found | Temporary redirect | Clients normally issue a new request to `Location`. |
| 303 See Other | Client follows redirect with GET | Can still connect to forbidden origins/IPs. |
| 307 Temporary Redirect | Preserves method and body | Can forward request body to the new target if auto-followed. |
| 308 Permanent Redirect | Preserves method/body permanently | Same risk, plus long-lived redirect caching. |

### 9.2. Simplest Policy: Never Auto-Follow

Servlet:

```java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

Reactor Netty:

```java
reactor.netty.http.client.HttpClient client =
        reactor.netty.http.client.HttpClient.create()
                .followRedirect(false);
```

At the application layer, **treat any 3xx as an invalid outcome or handle it explicitly**; never blindly return upstream `Location` headers to browsers as application redirects.

### 9.3. If Business Rules Require Following Redirects

Implement a **controlled hop loop**, rather than turning on auto-follow and hoping the client stays safe:

1. Start from a parsed, policy-approved URL.
2. On 3xx, extract `Location` per HTTP semantics, resolving relative URLs against the **previous hop's base**.
3. Re-parse and re-validate scheme, exact host/port, path, and **connect-time IP** of the new hop.
4. Cap the hop count (e.g., max 2–3) and total elapsed time.
5. Never automatically forward `Authorization`, `Cookie`, `Proxy-Authorization`, or request bodies to a new origin; define explicit rules if staying within a trusted partner origin.
6. Block HTTPS → HTTP downgrades.
7. Every retry or fallback connection must re-run the same policy.
8. Never return content or headers from a rejected target to the client.

**If you cannot enforce connect-time IP checks on every hop, do not implement auto-follow for arbitrary URLs.** A redirect from a public host to loopback/private space bypasses single-hop validation on the initial request.

### 9.4. Redirects Can Also Leak Secrets

Suppose the backend sends a partner API token in `Authorization`. If the request redirects to another origin and client or application code resends that header, credentials leak.

Never place bearer tokens, session cookies, or API keys in URL query strings, since URLs appear in logs, analytics, Referer headers, and redirect history. Use **a dedicated client and credential scope per target service**; any new origin requires an independent trust decision.

Reactor Netty strips certain sensitive headers on cross-domain redirects in some configurations, yet **never rely on a library version's default behavior as your secret-egress policy**. Disabling auto-redirects and avoiding copying inbound credentials remains the clearest, most auditable choice.

## 10. Beyond HTTP Schemes: Restrict Protocols and Local File Access

If an app accepts "a URL" and passes it to multiple libraries, not all libraries restrict themselves to HTTP/HTTPS. Some process `file:`, `ftp:`, custom schemes, or local filesystem paths.

Rules:

- For web previews, accept only **HTTPS** (and HTTP only if genuinely required and approved).
- Reject `file:`, `jar:`, `ftp:`, `gopher:`, `data:`, and custom schemes from user input in generic fetchers.
- Reject UNC/network paths and local filesystem paths masquerading as "internet URLs."
- Never pass user-supplied URLs into shell commands, headless-browser flags, or CLI converters without dedicated isolation.
- For XML/HTML/PDF imports, disable or govern **external entities, subresources, includes, fonts, CSS, and secondary fetches** inside parsers/renderers.
- If internal file import is needed, build a dedicated endpoint accepting **uploaded files or storage keys** with file access policy instead of letting users pick server file URIs.

**The fact that a URL parser accepts a scheme does not make it safe for business use.** Scheme and port belong in your allowlist, never assumed safe.

## 11. Response Bodies, Resource Exhaustion, and Exfiltration

SSRF is not only about "which host you connect to." A server fetcher can also become an unbounded downloader or a **data-exfiltration channel** if code returns remote endpoint bodies verbatim.

### 11.1. Limits to Enforce

| Limit | Purpose | Example Policy |
| --- | --- | --- |
| Connect timeout | Avoid waiting indefinitely for TCP connect | A few seconds per service SLO |
| Total/response timeout | Avoid hanging on slow responses or endless streams | Per-request and overall job timeout |
| Max response bytes | Block oversized payloads | 64 KiB for partner JSON previews |
| Content type | Parse only expected media types | `application/json` for partner APIs |
| Decompressed size | Stop decompression bombs | Cap size after decompression, not just `Content-Length` |
| Redirect count | Prevent redirect loops or origin switching | Zero, or a small capped hop count under policy |
| Concurrency/rate | Prevent users from turning backend into a crawler/DoS engine | Per-actor / per-tenant quotas |
| Retry budget | Prevent load amplification and unintended reconnects | Bounded retries with backoff and re-validation |
| Pool/connection limits | Prevent file-descriptor and thread exhaustion | Isolated pools and quotas for outbound clients |
| Resource authorization | Prevent fetching records the user does not own | Owner/tenant check before outbound call |

`Content-Length` can be missing or spoofed; **never check only the header and then read unboundedly**. When streaming, count bytes while reading and close the stream once the cap is exceeded. When libraries auto-decompress responses, enforce a **post-decompression size limit**.

### 11.2. Never Return Raw Upstream Responses to Browsers

Dangerous example:

```java
// DO NOT USE for arbitrary URLs:
String body = remoteHttpClientFetch(userUrl);
return ResponseEntity.ok(body);
```

Even with DNS fixed, forwarding raw HTML or headers can cause **XSS**, leak internal content, or serve unintended content types when output policy is missing. For previews, extract title/summary from schema-validated JSON and **render them as text** in templates or via DOM `textContent`.

If a product genuinely builds an image proxy, add dedicated controls:

- Content type, file signature, size, and pixel dimension validation.
- Safe cache keys, filenames, and access permissions.
- Appropriate `Content-Disposition` and `X-Content-Type-Options: nosniff`.
- Reject active HTML/SVG unless explicitly justified and isolated.
- Never fetch secondary subresources outside policy.

Controlling outbound destinations and securing **content returned to browsers** are two independent boundaries.

### 11.3. Minimize Information Leakage in Error Responses

If an API returns detailed messages like "timeout, connection refused, HTTP 403, IP 10.x.y.z" for user-selected targets, it gives attackers an internal network probing oracle.

Error design:

- Return generic error categories to users when destinations are disallowed or upstreams fail.
- Distinguish internal failure causes in controlled metrics/logs without exposing private hosts/IPs or network topology.
- Never log full URLs containing access tokens, sensitive queries, or raw response bodies.
- Rate-limit failed attempts and alert on spikes in blocked destinations.

**Never claim "hiding errors is enough":** blind SSRF still causes side effects; generic errors merely close one feedback channel.


## 12. WebFlux/Reactive: `WebClient` Still Needs Destination Policy

Spring WebFlux uses `SecurityWebFilterChain` for inbound requests. When a controller sends outbound requests via `WebClient`, **`SecurityWebFilterChain` does not automatically control the destination hostname or IP**. Service, client connector, and egress policy carry the same responsibilities as on Servlet.

The code below is a **standalone WebFlux application**; do not mix `HttpSecurity` or Servlet `FilterRegistrationBean` with `ServerHttpSecurity`.

### 12.1. Reactor Netty Client: No Redirects, Connect/Response Timeouts, Body Cap

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

@Configuration
public class ReactivePartnerClientConfig {

    @Bean
    WebClient partnerWebClient() {
        HttpClient netty = HttpClient.create()
                .followRedirect(false)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(3));

        return WebClient.builder()
                // Server-configured origin; never take URL from client.
                .baseUrl("https://api.partner.example.test")
                .clientConnector(
                        new ReactorClientHttpConnector(netty))
                .defaultHeader(HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .codecs(config -> config.defaultCodecs()
                        .maxInMemorySize(64 * 1024))
                .build();
    }
}
```

- `followRedirect(false)` explicitly enforces **never auto-follow `Location`**.
- `CONNECT_TIMEOUT_MILLIS` caps TCP connection setup; `responseTimeout` caps response wait time in Reactor Netty.
- `maxInMemorySize` limits buffering in WebClient codecs for buffered decoding paths. For streaming or custom decoders, enforce byte/chunk caps separately rather than treating this setting as universal.
- Never construct a `WebClient` that copies arbitrary inbound browser headers outbound.
- When using an outbound proxy, verify the **actual proxy and connector** enforce network policy; `baseUrl` and timeouts do not replace connect-time IP enforcement.

Restricting to a fixed origin eliminates much of the bug surface, yet **the fixed host's DNS and egress path must still be protected**.

### 12.2. Reactive Gateway Accepts Only a Resource ID

```java
import java.time.Duration;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReactivePartnerGateway {

    private final WebClient client;

    public ReactivePartnerGateway(WebClient partnerWebClient) {
        this.client = partnerWebClient;
    }

    public Mono<PartnerPreview> preview(String rawId) {
        return Mono.defer(() -> {
            String id = DocumentIdPolicy.requireValid(rawId);

            return client.get()
                    .uri(builder -> builder
                            .pathSegment("v1", "documents",
                                    "{documentId}")
                            .build(id))
                    .retrieve()
                    .onStatus(
                            HttpStatusCode::is3xxRedirection,
                            response -> Mono.error(
                                    new IllegalStateException(
                                            "Upstream redirect rejected")))
                    .bodyToMono(PartnerPreview.class)
                    .filter(result ->
                            result.title() != null
                            && result.summary() != null
                            && result.title().length() <= 200
                            && result.summary().length() <= 2_000)
                    .switchIfEmpty(Mono.error(
                            new IllegalStateException(
                                    "Invalid upstream data")))
                    .timeout(Duration.ofSeconds(5));
        });
    }
}
```

`DocumentIdPolicy.requireValid` from Section 4 forbids URL delimiters in the ID. `WebClient` is called strictly with **developer-defined path segments**, never `.uri(userSuppliedFullUrl)`. Passing an absolute URI overrides `WebClient`'s `baseUrl`, so **safety lies in the calling contract**, not just `baseUrl` config.

`Mono.defer` defers outbound execution until subscription without blocking the event loop. Codec buffer caps combined with timeouts limit memory consumption; evaluate carefully if an API uses streaming or compressed payloads.

In production, map WebClient/timeout errors to API errors **that never expose URLs or response bodies**, and emit service metrics. Never log raw `WebClientResponseException.getResponseBodyAsString()` because upstream payloads may hold sensitive data.

### 12.3. WebFlux HTTP Security and Controller

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactivePreviewHttpSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {

        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.POST,
                                "/reactive/partner-previews")
                            .hasRole("PREVIEWER")
                        .anyExchange().denyAll())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@RestController
public class ReactivePartnerPreviewController {

    private final ReactivePartnerGateway gateway;

    public ReactivePartnerPreviewController(
            ReactivePartnerGateway gateway) {
        this.gateway = gateway;
    }

    @PostMapping("/reactive/partner-previews")
    Mono<PartnerPreview> preview(
            @RequestParam String documentId) {

        try {
            DocumentIdPolicy.requireValid(documentId);
        } catch (IllegalArgumentException invalid) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Invalid documentId");
        }

        return gateway.preview(documentId);
    }
}
```

Because this is a POST route with cookie-session/form login, CSRF is enforced like any unsafe browser request. In production, map timeout/upstream errors with `onErrorMap` or an exception handler returning generic status codes (502/503) without exposing infrastructure details.

**Bean naming note:** This example assumes a single `WebClient` bean, or explicit `@Qualifier("partnerWebClient")` injection if multiple clients exist. Never let the route take a `url` parameter and pass it straight to `client.get().uri(url)`.

### 12.4. Using R2DBC/Session Context Does Not Alter SSRF Realities

Keep three concerns distinct:

- `CsrfWebFilter` checks whether **browser → server** requests have valid CSRF tokens.
- `ReactiveSecurityContextHolder` / authorization checks whether the actor may call the feature.
- `WebClient` and egress infrastructure decide whether **server → destination** connections are permitted.

If a WebFlux service queries R2DBC and makes outbound HTTP calls in the same pipeline, outbound network routes still require separate restrictions. **Reactive does not mean SSRF-safe.**

## 13. Testing URL Policies: Reject Disallowed Input **Before** Outbound Calls

For `ApprovedUrlSyntax` from Section 6, write unit tests targeting the **authority policy**. These run fast and transparently without opening network sockets.

### 13.1. Scheme/Host/Port Allowlist Unit Tests

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import org.junit.jupiter.api.Test;

class ApprovedUrlSyntaxTests {

    @Test
    void acceptsExpectedHttpsAuthority() {
        URI uri = ApprovedUrlSyntax.parseAndCheck(
                "https://feeds.partner.example.test/news");

        assertEquals("https", uri.getScheme());
        assertEquals("feeds.partner.example.test", uri.getHost());
    }

    @Test
    void rejectsNonHttps() {
        assertThrows(IllegalArgumentException.class, () ->
                ApprovedUrlSyntax.parseAndCheck(
                        "http://feeds.partner.example.test/news"));
    }

    @Test
    void rejectsLookalikeHostname() {
        assertThrows(IllegalArgumentException.class, () ->
                ApprovedUrlSyntax.parseAndCheck(
                        "https://feeds.partner.example.test.evil.test/news"));
    }

    @Test
    void rejectsUserInfo() {
        assertThrows(IllegalArgumentException.class, () ->
                ApprovedUrlSyntax.parseAndCheck(
                        "https://user@feeds.partner.example.test/news"));
    }

    @Test
    void rejectsUnexpectedPort() {
        assertThrows(IllegalArgumentException.class, () ->
                ApprovedUrlSyntax.parseAndCheck(
                        "https://feeds.partner.example.test:8080/news"));
    }

    @Test
    void rejectsIpLiteralAndLoopback() {
        assertThrows(IllegalArgumentException.class, () ->
                ApprovedUrlSyntax.parseAndCheck(
                        "https://127.0.0.1/admin"));
        assertThrows(IllegalArgumentException.class, () ->
                ApprovedUrlSyntax.parseAndCheck(
                        "https://[::1]/admin"));
    }

    @Test
    void rejectsNonWebSchemes() {
        assertThrows(IllegalArgumentException.class, () ->
                ApprovedUrlSyntax.parseAndCheck(
                        "file:///etc/passwd"));
    }

    @Test
    void rejectsFragmentAndOpaqueUrl() {
        assertThrows(IllegalArgumentException.class, () ->
                ApprovedUrlSyntax.parseAndCheck(
                        "https://feeds.partner.example.test/x#fragment"));
        assertThrows(IllegalArgumentException.class, () ->
                ApprovedUrlSyntax.parseAndCheck(
                        "data:text/plain,hello"));
    }
}
```

This tests **syntax and hostname allowlists**. It **does not prove** connect-time IPs are safe, nor does it test redirects or network egress. Never report passing unit tests as "SSRF completely solved."

### 13.2. Document ID Grammar Tests

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DocumentIdPolicyTests {

    @Test
    void acceptsDocumentId() {
        assertEquals("doc_123",
                DocumentIdPolicy.requireValid("doc_123"));
    }

    @Test
    void rejectsUrlAndPathDelimiters() {
        assertThrows(IllegalArgumentException.class, () ->
                DocumentIdPolicy.requireValid(
                        "http://127.0.0.1/admin"));

        assertThrows(IllegalArgumentException.class, () ->
                DocumentIdPolicy.requireValid(
                        "../admin"));

        assertThrows(IllegalArgumentException.class, () ->
                DocumentIdPolicy.requireValid(
                        "doc?redirect=other"));

        assertThrows(IllegalArgumentException.class, () ->
                DocumentIdPolicy.requireValid(
                        "doc#fragment"));
    }
}
```

Because input is strictly an **ID within a fixed route**, this validation is simpler and far easier to audit than trying to validate arbitrary internet URLs.

## 14. Testing Clients with Mock Upstreams: Redirects and Response Size

A vital test verifies that **when a partner returns a redirect, the HTTP client never sends a request to the second destination**. To avoid dialing real internal networks, run two test HTTP servers **inside an isolated test environment**.

### 14.1. Mock Upstream Dependencies

```groovy
testImplementation 'com.squareup.okhttp3:mockwebserver:4.12.0'
testImplementation 'org.springframework.boot:spring-boot-starter-test'
```

The version above illustrates OkHttp `MockWebServer`; manage versions compatibly with your test toolchain.

### 14.2. Redirects Are Rejected Without Opening a Second Connection

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.http.HttpClient;
import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class PartnerDocumentGatewayTests {

    @Test
    void doesNotFollowRedirectToAnotherTestServer()
            throws Exception {

        try (MockWebServer partner = new MockWebServer();
             MockWebServer forbidden = new MockWebServer()) {

            partner.start();
            forbidden.start();

            partner.enqueue(new MockResponse()
                    .setResponseCode(302)
                    .addHeader("Location",
                            forbidden.url("/internal").toString()));

            HttpClient http = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            // Test-only: trustedBase points to a fake server
            // running on controlled loopback.
            var gateway = new PartnerDocumentGateway(
                    http,
                    new ObjectMapper(),
                    partner.url("/").uri());

            assertThrows(IOException.class, () ->
                    gateway.preview("doc_123"));

            assertEquals(1, partner.getRequestCount());
            assertEquals(0, forbidden.getRequestCount());

            var outbound = partner.takeRequest();
            assertEquals("/v1/documents/doc_123",
                    outbound.getPath());

            // Never forward inbound user credentials.
            assertNull(outbound.getHeader("Cookie"));
            assertNull(outbound.getHeader("Authorization"));
        }
    }

    @Test
    void rejectsOversizedUpstreamResponse() throws Exception {
        try (MockWebServer partner = new MockWebServer()) {
            partner.start();
            partner.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("x".repeat(64 * 1024 + 5)));

            var client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            var gateway = new PartnerDocumentGateway(
                    client, new ObjectMapper(), partner.url("/").uri());

            assertThrows(IOException.class, () ->
                    gateway.preview("doc_123"));
        }
    }

    @Test
    void acceptsBoundedJsonResponse() throws Exception {
        try (MockWebServer partner = new MockWebServer()) {
            partner.start();
            partner.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {"title":"Bulletin",
                             "summary":"Valid summary"}
                            """));

            var client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            var gateway = new PartnerDocumentGateway(
                    client, new ObjectMapper(), partner.url("/").uri());

            var response = gateway.preview("doc_123");
            assertEquals("Bulletin", response.title());
        }
    }
}
```

**Test limitation:** In unit/integration tests, loopback hosts **test-owned fake servers**. That never permits production runtime to fetch loopback. Production beans from Section 5 must use exact trusted HTTPS origins and network egress restrictions.

This test proves that with the **configured `HttpClient`**, redirects are not followed and bodies are size-bounded; it **does not prove** production firewalls block loopback/private IPs if another code path bypasses the gateway. Test real deployment networking as well.

### 14.3. Additional Mock Upstream Cases to Verify

| Fake Server Returns | Expected Outcome |
| --- | --- |
| 200 + small valid JSON | DTO parsed; only required fields returned. |
| 302 + `Location` to second fake server | No second request sent. |
| 307/308 | Method and body not replayed. |
| 200 + HTML instead of JSON | Rejected by content type check. |
| 200 + body over limit | Rejected and stream closed. |
| 200 + JSON missing required fields | Rejected by schema validation. |
| 401/403/500 upstream | Raw body and headers not leaked to inbound client. |
| Slow response or hang | Times out without holding resources indefinitely. |
| Burst of consecutive requests | Service-level concurrency and rate limits enforce caps. |

If the client uses retries, verify retries **never expand destinations** or amplify one GET into unbounded outbound requests.

## 15. Testing Inbound Servlet/MockMvc: Permission to Trigger Previews

MockMvc tests verify whether users are permitted to **trigger the outbound feature**. To isolate HTTP security, mock the gateway and confirm rejected requests never invoke it.

Examples for Spring Boot 3.4+ / Spring Framework 6.2+ use `@MockitoBean`; on older Boot versions, use the matching mock bean annotation.

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(PartnerPreviewController.class)
@Import(PreviewHttpSecurityConfig.class)
class PreviewInboundSecurityTests {

    @Autowired MockMvc mvc;
    @MockitoBean PartnerDocumentGateway gateway;

    @Test
    void missingCsrfDoesNotStartOutboundCall() throws Exception {
        mvc.perform(post("/partner-previews")
                        .with(user("alice").roles("PREVIEWER"))
                        .param("documentId", "doc_123"))
                .andExpect(status().isForbidden());

        verifyNoInteractions(gateway);
    }

    @Test
    void viewerCannotStartOutboundCallEvenWithCsrf()
            throws Exception {

        mvc.perform(post("/partner-previews")
                        .with(user("alice").roles("VIEWER"))
                        .with(csrf())
                        .param("documentId", "doc_123"))
                .andExpect(status().isForbidden());

        verifyNoInteractions(gateway);
    }

    @Test
    void invalidDocumentIdFailsBeforeGateway() throws Exception {
        mvc.perform(post("/partner-previews")
                        .with(user("alice").roles("PREVIEWER"))
                        .with(csrf())
                        .param("documentId",
                                "https://127.0.0.1/admin"))
                .andExpect(status().isBadRequest());

        verifyNoInteractions(gateway);
    }

    @Test
    void approvedRequestCallsGatewayById() throws Exception {
        when(gateway.preview("doc_123"))
                .thenReturn(new PartnerPreview(
                        "Document", "Description"));

        mvc.perform(post("/partner-previews")
                        .with(user("alice").roles("PREVIEWER"))
                        .with(csrf())
                        .param("documentId", "doc_123"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.title")
                        .value("Document"));

        verify(gateway).preview("doc_123");
    }
}
```

These tests verify only that the **controller/security layer** enforces its contract and never calls the gateway when unauthorized. Because the gateway is mocked, they do not test DNS, redirects, response sizes, or egress firewalls. Combine Sections 13–14 with real-environment network testing.

## 16. Testing WebFlux with WebTestClient

For WebFlux, `spring-security-test` provides `SecurityMockServerConfigurers.mockUser` and `csrf`. Example in a Reactive test slice:

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

@WebFluxTest(ReactivePartnerPreviewController.class)
@Import(ReactivePreviewHttpSecurityConfig.class)
class ReactivePreviewInboundTests {

    @Autowired ApplicationContext context;
    @MockitoBean ReactivePartnerGateway gateway;

    private WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void invalidCsrfBlocksPreview() {
        client.mutateWith(mockUser("alice").roles("PREVIEWER"))
                .post()
                .uri("/reactive/partner-previews?documentId=doc_123")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(gateway);
    }

    @Test
    void validCsrfButViewerRoleIsForbidden() {
        client.mutateWith(mockUser("alice").roles("VIEWER"))
                .mutateWith(csrf())
                .post()
                .uri("/reactive/partner-previews?documentId=doc_123")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(gateway);
    }

    @Test
    void approvedRequestInvokesFixedOriginGateway() {
        when(gateway.preview("doc_123"))
                .thenReturn(Mono.just(
                        new PartnerPreview("Document", "Description")));

        client.mutateWith(mockUser("alice").roles("PREVIEWER"))
                .mutateWith(csrf())
                .post()
                .uri("/reactive/partner-previews?documentId=doc_123")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.title").isEqualTo("Document");

        verify(gateway).preview("doc_123");
    }
}
```

This test binds `WebTestClient` directly to the application context with `springSecurity()`, rather than routing through a real external ingress/proxy. Against a live `RANDOM_PORT` server via an HTTP client, replace mock mutators with real authentication/session flows. **Passing WebTestClient tests do not prove cluster egress rules are correct.**

### 16.1. Integration Tests for Reactive Outbound Clients

When testing real `WebClient` instances against fake upstreams, confirm:

- 302/307/308 responses do not trigger a second request when `followRedirect(false)` is set.
- JSON decoding enforces `maxInMemorySize`; oversized payloads fail cleanly without crashing the process.
- Connect and response timeouts behave per contract.
- URI builders construct only expected path segments and never let `documentId` change the host.
- Inbound `Authorization`/`Cookie` headers are not forwarded by default.
- Upstream failures never leak raw bodies or headers into API responses.

Never mock `WebClient` itself and claim redirect policies were tested; test with a fake upstream and real connector, plus network integration tests in a test environment.

## 17. Testing Network Egress in an Isolated Environment

The application tests above verify code behavior. Connect-time IP enforcement depends on **infrastructure**, requiring dedicated tests inside an authorized staging/test namespace.

### 17.1. Infrastructure Test Matrix

| Case | Expected Egress Behavior |
| --- | --- |
| Exact allowlisted partner host → permitted IP/range | Connects successfully; TLS/SNI/certificate valid. |
| Off-allowlist host | No outbound socket opened, or rejected by gateway. |
| Allowlisted host whose DNS returns loopback/private/link-local | Blocked at connection time even though hostname passed initially. |
| DNS returns mixed A/AAAA with one forbidden IP | Does not fall back to the forbidden IP. |
| Host changes DNS between validation and connect | Does not connect to the unapproved IP. |
| Public → internal redirect | Does not follow redirect, or blocks on the new hop. |
| IPv6 and IPv4-mapped variants | Enforces identical policy; no bypass via IPv6. |
| Non-HTTP scheme or port other than 443 | Rejected per policy. |
| Proxy configured with potential direct-outbound path | No bypass route exists. |
| Metadata / cloud identity destination | Blocked per policy; no credentials readable. |
| DNS resolution failure or timeout | Fails closed; never falls back off-policy. |
| Outbound request with partner secret | Secret sent strictly to the exact approved origin. |
| Job exceeding hop, byte, or time quotas | Terminated and resources reclaimed. |

**Never test against real internal metadata services by attempting to read tokens or credentials.** Use an authorized dummy service address and observe the route being blocked via gateway or network logs/metrics. Validate cloud policies only using methods approved by your infrastructure team.

### 17.2. Observe the Final Socket, Not Just the Initial URL

Policy logs should record:

- Actor/tenant/job ID, feature name, and allow/deny decision.
- Canonicalized destination **hostname**, port, and scheme.
- Final connected IP (if permitted by logging policy), gateway rule ID, and redirect count.
- HTTP status class, bytes transferred, elapsed time, and timeout/error category.
- Correlation ID linking inbound requests to outbound attempts.

Never log access tokens, cookies, sensitive URL queries, redirect bodies, or metadata payloads. Tracking blocked egress attempts helps detect SSRF probing, yet logging must never become a secret-leak channel.


## 18. How SSRF Differs from CSRF, CORS, CSP, and HTTP Firewall

Because these appear together in **SPRING_SECURITY_HTTP_PROTECTION**, they are easy to conflate. A simple distinction is looking at **request direction and which parser/layer acts**.

| Concern | Primary Direction / Target | What Spring Security Provides | What App / Infra Must Still Handle |
| --- | --- | --- | --- |
| **CSRF** | Victim's browser sends an unwanted **inbound unsafe request** | `CsrfFilter` / `CsrfWebFilter`, token repository | Form/JS tokens, side-effect-free GETs, owner authorization |
| **CORS** | Browser script on origin A reads response from origin B | Policy-based CORS integration and preflight | Origin/credentials allowlist; never treat CORS as an outbound firewall |
| **XSS/CSP** | Browser interprets data as executable code/script | CSP/header writers reducing certain execution paths | Output encoding/sanitization and safe DOM APIs |
| **HSTS** | Browser connects to server over HTTPS | HSTS header when configured on secure requests | TLS/proxies/certificates; does not govern outbound IPs |
| **HTTP firewall** | Malformed URLs/methods **entering Servlet chain** | `HttpFirewall` / `StrictHttpFirewall` | Separate destination validation for outbound clients |
| **Session** | Inbound cookies and authentication state | Fixation/logout/session integration | Restrict actor permissions; never let actors pick arbitrary hosts |
| **SSRF** | Server/worker opens **outbound connections** influenced by users | No blanket outbound destination allowlist in `SecurityFilterChain` | Fixed origins, destination policies, DNS/connect-time enforcement, egress gateways, quotas |

### 18.1. A Valid CSRF Token Can Still Lead to SSRF

```text
Authenticated user + valid CSRF token
       |
       v
POST /fetch-url with arbitrary URL
       |
       v
Spring Security: AUTH/CSRF PASS
       |
       v
Controller: calls HTTP client on user-selected URL
       |
       v
SSRF occurs if outbound destination policy is missing
```

Here, CSRF did **its exact job**: the request came from an authenticated user with a valid token. The flaw lies in the **network capability** granted to user input, not in CSRF validation.

### 18.2. CORS Does Not Stop a Java Server from Calling Other Hosts

CORS is enforced by **browsers** for cross-origin scripts and preflights. Java `HttpClient` and Reactor Netty `WebClient` do not consult browser CORS policies before opening sockets.

Thus, a server can issue outbound requests even when the user's browser would not be permitted to read responses from that host. Never treat `Access-Control-Allow-Origin` as an egress policy.

### 18.3. Spring Security Headers Are Not Outbound Network Policy

A CSP directive like `connect-src 'self'` restricts connections initiated **by scripts inside the browser**. It **does not stop** a Java backend from calling another host/IP via `WebClient`. HSTS enforces HTTPS for browsers per host policy; it does not prevent the server from opening HTTP connections internally.

If user-supplied HTML links to images or stylesheets, browser CSP can restrict what the browser fetches. Yet when a **backend PDF renderer** fetches those URLs on the server, it needs its **own outbound policy**, even when the final page emits CSP.

### 18.4. HTTP Firewall Sees Only Inbound Requests It Inspects

`StrictHttpFirewall` helps normalize and reject anomalous inbound Servlet URLs/methods. It does not inspect `HttpClient.send`, `WebClient.retrieve`, SDK calls, or headless-browser subrequests originating inside the app.

Any URL used for outbound connections must be **parsed, destination-authorized, and socket-controlled** independently of inbound request routing.

## 19. Advanced Scenarios: Webhooks, URL Previews, and Renderers

### 19.1. Tenant-Registered Webhook Callbacks

Suppose an organization registers a webhook URL for payment events. This is a legitimate dynamic-URL use case requiring careful controls:

1. **Registration:** only users with tenant webhook-admin permissions may register, via authenticated requests with CSRF when using cookie sessions.
2. **Destination policy:** validate HTTPS scheme, host/port, URL structure, and block internal targets; never accept a URL merely because it is "syntactically valid."
3. **Ownership/verification:** if proving endpoint ownership is needed, send a bounded challenge under safe policy without disclosing sensitive payloads just to verify.
4. **Storage:** save canonical URL, tenant, policy version, verification status, and updated timestamp; never log tokens embedded in URLs.
5. **At dispatch time:** **re-validate** against current policy, check DNS/connect-time IP for the actual socket, and block redirects/retries to disallowed targets.
6. **Credential scope:** sign webhook payloads with per-tenant/endpoint secrets when needed; never send browser session cookies, OAuth admin tokens, or unrelated service tokens.
7. **Retries:** cap retry counts, backoff, and total budget; never let redirects alter endpoints silently.
8. **Disablement:** let users/tenants pause endpoints, revoke secrets, and block URLs, with background workers honoring changes promptly.

An attacker can alter a hostname's DNS **after initial registration succeeds**. Never treat day-one verification as a permanent network pass.

### 19.2. Link Previews for Arbitrary Internet URLs

If a product requires previewing **any public website**, an exact hostname allowlist is no longer enough. A safer architecture is an **isolated fetch service** dialing through a safe outbound gateway:

- Enforce per-user quotas; never pass browser auth headers or cookies to the fetch service.
- Have the gateway enforce real IP, DNS, redirect, port, scheme, and TLS policies.
- Fetch only allowed document types, enforcing pre- and post-decompression size caps.
- Parse HTML as untrusted data without executing JavaScript by default unless truly required.
- Extract only needed metadata, sanitizing/encoding outputs for UI rendering.
- Cache safely per key/tenant/policy without serving sensitive data from forbidden targets.
- If headless-browser screenshots are required, run the browser in a network namespace whose **egress policy covers all subrequests**.

Never implement arbitrary previews using `new URL(input).openStream()` inside an application process holding DB or cloud credentials.

### 19.3. HTML-to-PDF or SVG/Image Processing

A PDF renderer can take HTML allowed on the frontend and automatically fetch linked fonts, CSS, images, SVGs, and external resources. Even if you validated the **initial document URL**, URLs inside the markup can trigger **secondary** outbound requests.

Controls:

- Disable network loading by default, or serve assets solely through a controlled storage proxy.
- Prevent renderers from reading local filesystems or metadata services.
- Apply destination/connection policy to **every subresource request** issued by the renderer.
- Run with least OS/sandbox/network privileges, isolated from the main application server.
- Cap page counts, render time, font/image sizes, and memory.
- Sanitize rich HTML passed to renderers, without mistaking an HTML sanitizer for full SSRF protection on URL loads.

A tool does not have to use Spring's `WebClient` to be an outbound fetcher requiring network policy.

### 19.4. Dynamic SSO/JWKS/OAuth Configuration

If a multi-tenant system lets tenants register `issuer` or `jwks_uri`, authentication libraries may fetch metadata or keys automatically. User-controlled identity endpoints are also potential SSRF vectors.

- Allow only policy-approved identity providers and issuers.
- Enforce exact HTTPS origin, path, redirects, and DNS/connect-time IP checks.
- Never allow arbitrary JWT headers (`jku`/`x5u`) or metadata claims to direct key fetches without allowlists.
- Cache keys with TTLs, verify signatures/issuers/audiences, and guard against cache poisoning.
- Isolate identity-integration credentials and network paths from generic fetch features.

**SSRF in authentication flows is even riskier than a broken preview**, as it can run pre-authentication or across repeated token/metadata lookups.

## 20. Troubleshooting Table and Pinpointing the Broken Layer

| Symptom | Hypothesis to Check | Resolution |
| --- | --- | --- |
| Backend hits `127.0.0.1` via preview endpoint | App accepts arbitrary URLs or lacks egress blocks | Switch to fixed origin or destination+connect policy; block loopback at egress. |
| Host is allowlisted, yet socket dials private IP | DNS rebinding, resolver/proxy mismatch, pre-connect check only | Connect-time IP enforcement and egress firewall. |
| Initial URL is HTTPS, yet later hits internal HTTP | Client auto-follows 30x redirects | Disable auto-follow; revalidate every hop if redirects are required. |
| App blocks `localhost`, yet internal requests still occur | Text-only blocklist; IPv6/alternate IPs/DNS bypassed it | Use standard URL parsing, allowlists, and actual IP enforcement. |
| Worker fetches cloud metadata | Metadata egress unblocked; overly privileged workload | Block metadata routes, isolate worker, reduce IAM privileges. |
| Preview hangs when target stops sending data | Missing connect/response/overall timeouts | Set timeouts and total job budgets. |
| Server runs out of RAM fetching a URL | Unbounded buffering or decompression bomb | Cap post-decode bytes, bound streams, enforce quotas. |
| Endpoint returns 200 with unexpected HTML | Unchecked content type or schema | Validate response content type and DTO schema; never return raw bodies. |
| Unauthorized role still triggers outbound fetch | Misconfigured Spring Security matcher or fetch runs before filter | Audit chain order, method matchers, and `verifyNoInteractions` tests. |
| Cross-site browser POST creates previews | CSRF disabled/ignored or misconfigured session/cookie policy | Keep CSRF for unsafe browser requests; test missing/invalid tokens. |
| Frontend CSP has `connect-src 'self'`, yet backend calls external hosts | Confusing browser CSP with server outbound HTTP policy | Configure outbound connectors and egress gateways separately. |
| Server sends bearer token to unexpected host | Credentials forwarded or redirected to new origin | Use per-partner clients, disable redirects, scope secrets. |
| Backend logs leak URLs containing tokens | Full query URLs or raw responses written to traces | Redact URLs/queries/headers and restrict log retention. |
| URI unit tests pass, yet staging suffers SSRF | Unit tests do not exercise sockets, DNS, or proxies | Run egress integration tests observing actual socket IPs/routes. |
| `WebClient` sets `baseUrl`, yet one path calls arbitrary hosts | Passing `uri(absoluteUrl)` overrides `baseUrl` | Pass only path segments/IDs and audit all outbound call sites. |
| Single request triggers unexpected multiple callbacks | Retries, redirects, or subresources | Enforce hop/retry budgets and network policies. |
| Blocking redirects breaks a partner integration | Partner legitimately redirects without an agreed contract | Agree on a fixed endpoint with the partner, or build a validated redirect loop. |
| 403 is returned, yet body/outbound already executed | Code ran outbound calls before auth or rate limits | Move fetches behind authorization and quotas; verify network calls. |
| Off-allowlist hostname connects successfully | Egress proxy defaults to allow or direct bypass exists | Enforce deny-by-default and inspect final socket policy. |

**Debugging path:** trace URL source → parser/normalizer → actor/tenant authorization → DNS/redirect policy → real connector/proxy → remote IP/port → response handling → logs/metrics. Never tweak a regex and declare SSRF solved.

## 21. Pre-Production Checklist

### 21.1. API and Application Design

- [ ] Inventoried all features making outbound requests: previews, webhooks, imports, renderers, SDKs, and background jobs.
- [ ] Preferred **fixed origin + resource ID**; avoided arbitrary full URLs wherever unnecessary.
- [ ] IDs, route choices, and destinations are validated against strict grammars/allowlists.
- [ ] If dynamic URLs are required, scheme/host/port/authority are parsed with standard libraries rather than prefix/substring/regex rules.
- [ ] Userinfo, fragments, and unapproved schemes are rejected; paths/queries are validated per business rules.
- [ ] HTTP clients never auto-follow redirects; if needed, hop budgets and full per-hop revalidation exist.
- [ ] Retries, fallbacks, and DNS refreshes re-enforce the destination policy.
- [ ] Inbound cookies, auth headers, `Host`, and arbitrary request bodies are never forwarded outbound.
- [ ] Outbound secrets are sent strictly to the approved target service identity.
- [ ] Responses enforce size, content-type, and schema limits; raw HTML/headers are never forwarded unprocessed to browsers.

### 21.2. Network, Cloud, and Operations

- [ ] Final connected IP is permitted by policy at connect time, including A/AAAA records and retries.
- [ ] DNS, cache, and proxy configuration prevents check-vs-connect mismatches.
- [ ] Egress is deny-by-default with no direct bypasses, protecting loopback, private, link-local, special-use, and metadata ranges.
- [ ] Fetchers run in an isolated network namespace or low-privilege worker without access to internal DBs or admin services.
- [ ] Fetcher IAM/cloud roles are minimal; metadata endpoints have appropriate protections.
- [ ] TLS certificate/hostname verification and SNI remain enabled; TLS verification is never disabled.
- [ ] HTTP methods, ports, and schemes are allowlisted, with connect, response, and overall timeouts.
- [ ] Request bytes, decompressed/output sizes, rate/concurrency/pool limits, and retry budgets are enforced.
- [ ] Metrics record destination decisions, final connections, and error classes without logging secrets or sensitive queries.
- [ ] Background jobs, sidecars, renderers, and URL-fetching SDKs are subject to the **same egress policy**.

### 21.3. Spring Security and Testing

- [ ] Inbound requests to fetch features enforce authentication and role/tenant/owner authorization.
- [ ] POST/PUT/PATCH/DELETE from browser cookie sessions retain CSRF per threat model.
- [ ] CORS, CSP, HSTS, HTTP firewall, and sessions are never mistaken for outbound protection.
- [ ] Unit tests cover URL authorities and resource-ID grammars including invalid cases.
- [ ] Mock upstream tests verify 30x redirects never issue a second request and oversized responses are rejected.
- [ ] MockMvc/WebTestClient tests prove invalid users/CSRF never invoke outbound gateways.
- [ ] Network integration tests verify **actual socket IPs** are blocked or permitted, including DNS changes and IPv6.
- [ ] E2E tests confirm preview content cannot cause XSS on render and upstream errors do not leak.
- [ ] Policies are re-reviewed periodically whenever adding SDKs, image/PDF renderers, or new partners.

## 22. Practice Exercise: Redesigning an SSRF-Prone Link Preview Service

**Context:** An existing app lets users enter arbitrary URLs in a form and calls a Java HTTP client to fetch the page. Users have valid sessions. A tester reports that an initial URL can redirect to internal addresses, and the system has no body-size cap or timeout. The team also wants multi-tenancy and a WebFlux version.

### 22.1. Tasks

1. **Map trust boundaries** from browser through Spring Security, controller, service, HTTP client, DNS, proxy, socket, and response renderer.
2. **Enumerate the SSRF surface** of the feature, including redirects, DNS, URI parsing, proxies, subresource fetches, and credential forwarding.
3. **Replace arbitrary URLs with a fixed origin** when business logic only needs a partner's documents: accept only `documentId`, validate its grammar, and build the URI server-side.
4. **Configure Java `HttpClient`** with `Redirect.NEVER`, connect/request timeouts, bounded body reads, and JSON schema validation.
5. **Protect the POST route** with `ROLE_PREVIEWER`, CSRF, and actor/tenant quotas; prove users missing the role or token never trigger outbound calls.
6. **Write unit tests** for the resource ID covering URL strings, path traversal, and delimiters.
7. **Write a mock-upstream integration test** for a 302 pointing to a second fake server: zero requests must reach the second server.
8. **Prove body limits** using a fake server exceeding the cap: the client rejects and closes the stream.
9. **If arbitrary URLs are required**, specify an exact scheme/host/port policy and an outbound gateway performing connect-time IP filtering; explain why one pre-fetch `getAllByName` call is insufficient.
10. **Isolate the outbound worker** from runtimes holding DB or cloud metadata access; design firewall rules and secret-free logging.
11. **Implement WebFlux** using `WebClient` with a fixed `baseUrl`, `followRedirect(false)`, Reactor Netty timeouts, and `maxInMemorySize`.
12. **Write WebTestClient tests** for missing CSRF, missing role, and happy path with a mocked gateway; explain why they cannot replace network integration tests.
13. **Extend to webhooks:** URL registration, owner authorization, connect-time revalidation on dispatch, retry budgets, and token scoping.
14. **Write a troubleshooting table** for redirects, DNS rebinding, IPv6, and oversized responses, identifying which component owns each control.

### 22.2. Evaluation Criteria

| Scenario | Expected Outcome |
| --- | --- |
| User submits `http://127.0.0.1` as document ID | Rejected by validation before outbound call. |
| User supplies valid document ID | Client calls fixed partner route over HTTPS. |
| Partner returns 302 to fake internal test server | No request reaches the second server. |
| Upstream body exceeds limit | Stream stopped/closed; no unbounded RAM buffering. |
| Missing `ROLE_PREVIEWER` | 403 authorization; gateway never called. |
| Missing/invalid CSRF on browser POST | Rejected before gateway. |
| Dynamic URL with off-allowlist host | Rejected by application policy. |
| Valid hostname resolving to internal IP | Blocked at connect time / egress, not merely logged. |
| Retries/redirects creating a new hop | Each new connection re-checks destination policy. |
| Cloud metadata or admin endpoint | Unreachable from worker per network policy. |
| WebFlux `WebClient` | No auto-redirects, non-blocking event loop, timeouts and body caps enforced. |
| Preview returns JSON title containing markup | UI renders as text without creating active HTML. |
| Production observability | Audits/metrics emit without credentials or raw responses. |

**Passing criteria:** you can demonstrate each boundary independently—**inbound security**, **application destination policy**, **DNS/connect-time egress enforcement**, **outbound secret scoping**, and **bounded responses**. A single valid-URL unit test or a 403 status check is not sufficient proof of SSRF safety.

## 23. Summary

Five key principles to remember:

1. **SSRF is about where the server is permitted to connect.** Spring Security protects inbound HTTP, not outbound sockets opened by Java clients, SDKs, or renderers.
2. **Do not accept URLs if you do not need to.** A server-assembled fixed HTTPS origin plus validated resource ID is the most auditable pattern for partner integrations.
3. **When dynamic URLs are unavoidable, URL parsing alone is insufficient.** DNS rebinding, redirects, and multiple A/AAAA answers demand **connect-time IP enforcement** alongside deny-by-default egress.
4. **Keep outbound requests bounded in data and resources.** Disable auto-redirects, keep TLS verification enabled, restrict credentials, and bound timeouts, bytes, retries, concurrency, and raw response exposure.
5. **Test at every layer.** Unit tests check syntax, mock upstreams check redirects and size limits, MockMvc/WebTestClient check auth/CSRF, and network integration tests check egress. Never mistake a single passing test for complete system protection.

A design question to ask for every outbound-request feature is: **"Who decides the final hostname and IP the server connects to, and is that policy actually enforced on the final socket—even after DNS lookups, redirects, or retries?"**

## References

- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): allowlists, DNS rebinding, redirects, and network-layer defenses.
- [OWASP — Server Side Request Forgery Prevention (project)](https://owasp.org/www-community/attacks/Server_Side_Request_Forgery): SSRF types and backend web surfaces.
- [MDN — Server-Side Request Forgery (SSRF)](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/SSRF): destination policies and redirect risks.
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): redirect policy, proxy/default settings, and client behavior.
- [Java SE 17 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): connect timeout, redirect, and TLS/proxy configuration.
- [Java SE 17 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): per-request timeout and request headers.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive HTTP client and response processing.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): connector, codecs, and max in-memory size.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html): `followRedirect`, connection/response timeouts, and reactor-netty HTTP behavior.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): inbound route authorization.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): browser unsafe request CSRF protection.
- [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain`.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and Reactive token handling.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): per-resource permission and least privilege.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): content type, file size/scan, and storage isolation.
