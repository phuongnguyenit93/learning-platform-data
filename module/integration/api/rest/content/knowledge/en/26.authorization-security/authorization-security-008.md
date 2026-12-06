# SSRF When the Server Fetches User-Supplied URLs

In a REST API, a seemingly simple feature like "enter an image URL to generate a thumbnail", "link preview", "import data from URL", or "test webhook" can turn the server into a proxy that sends HTTP requests on the user's behalf. If the API caller controls the destination, they can make the backend access internal services, admin interfaces, loopback addresses, or cloud infrastructure metadata endpoints. This vulnerability is called **Server-Side Request Forgery (SSRF)**.

This lesson belongs to the **Authorization and Security** section of the `INTEGRATION_API_REST` module. It focuses on designing resources and HTTP contracts when the backend must fetch external data; controlling URLs, DNS, IP addresses, redirects, and access permissions; implementing a clearly bounded Java/Spring example; and testing to prevent SSRF even when inputs change between check time and connection time.

Running example: `catalog-api` lets store owners submit a supplier's image URL to generate a preview. The API exposes `POST /v1/image-previews` accepting `{ "url": "https://assets.partner.example/items/42.png" }`. The server makes a network call to fetch the image. Being authorized to create a preview **does not mean** the caller is authorized to target any host reachable by the server.

## 1. Learning Outcomes

After this lesson, learners can:

1. Identify SSRF across synchronous endpoints, background jobs, webhooks, imports/exports, PDF generators, crawlers, and indirect redirect hops.
2. Separate caller authentication/authorization from **network destination authorization**; identify the trust boundaries that must be checked before the server opens a connection.
3. Apply the design priority: avoid arbitrary URLs when a `resourceId` suffices; when URL fetching is required, use destination allowlists, safe HTTP clients, and connect-time egress controls.
4. Explain why checking `hostname`, regexes, or single DNS resolution is insufficient; handle redirects, DNS rebinding, IPv4/IPv6, and multi-record hostnames.
5. Configure Java/Spring for URL-accepting APIs, cap response time/size, and design failure testing and operational observability.

## 2. SSRF Mechanism and Trust Boundaries

A request from a browser to the backend and a request from the backend to an external URL operate with **very different network privileges**. The backend may sit inside a VPC/VNet with visibility into internal services, private DNS, loopback, and metadata addresses unreachable from external clients. SSRF arises when **untrusted** data decides where the backend sends requests without effective destination controls.

```mermaid
flowchart LR
    U[Untrusted caller] -->|POST /v1/image-previews, url| A[catalog-api]
    A -->|HTTP client opens connection| G{Network destination control?}
    G -->|Allowed destination| P[Partner image server]
    G -.->|If controls are missing| I[Internal service / loopback / metadata]
```

Example valid business request:

```http
POST /v1/image-previews HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json

{"url":"https://assets.partner.example/items/42.png"}
```

If the API only checks that `url` starts with `http`, a caller can trick the backend into fetching an out-of-scope destination like `http://127.0.0.1/`, a domain resolving to a private network, or a destination that redirects to an internal address. The address `169.254.169.254` is often cited in SSRF lessons because several cloud platforms use link-local space for instance metadata; this is an **example of an address range to block**, not an endpoint applications should reach. Cloud provider metadata protections remain helpful, but do not replace server-side SSRF policies.

| Where URLs originate | Why it can be untrusted | Consequence when the server fetches the URL |
|---|---|---|
| JSON `url` field, query `?link=...` | Directly controlled by caller | Server sends requests to unauthorized destinations |
| URLs in CSV, import files, XML/JSON feeds | Indirectly controlled by data submitter | Background job triggers SSRF outside original API flow |
| `Location` header from HTTP 3xx | Initial server controls redirect | Initial URL is valid, but next connection hop is not |
| URLs in HTML/CSS, SVG, PDF, manifests | Renderers/parsers may auto-fetch subresources | SSRF originates from third-party libraries even without direct HTTP code |
| Tenant-configured webhook callback URL | User allowed to configure webhooks does not own backend network | Leaks data/secrets or sends requests internally |
| User-supplied domain name | Domain DNS may change between lookups | Connects to a different IP than the one checked |

Some SSRF primarily **reads response bodies**; others only observe timing, status codes, or request side effects without returning bodies (*blind SSRF*). Never rely on "the API does not return fetched content" as proof of safety. An outbound HTTP request from the server can still cause side effects on another service.

**SSRF differs from CORS:** CORS is a browser mechanism controlling cross-origin JavaScript response reading. Backend HTTP clients are not subject to browser CORS. Nor can SSRF be solved solely with `@PreAuthorize`, JWT scopes, or CSRF tokens: those answer *who may call the API*, whereas SSRF requires answering *which machines the API may call*.

## 3. Step-by-Step Threat Model

A URL-fetching flow typically has multiple steps, each potentially translating data into a network connection:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as catalog-api
    participant D as DNS
    participant E as Egress proxy
    participant P as External target
    C->>A: POST /v1/image-previews {url}
    A->>A: Authenticate caller, validate URL against policy
    A->>E: HTTPS request via mandatory egress
    E->>D: Resolve host at connection time
    D-->>E: Set of A/AAAA records
    E->>E: Check destination/IP/port, block private & special ranges
    E->>P: Connect to permitted target
    P-->>E: HTTP 200 + bounded data
    E-->>A: Response stream
    A->>A: Verify media type, byte count, safe processing
    A-->>C: 201/202 or normalized error
```

This is the target architecture when a **policy-enforcing egress proxy/gateway** is present. If the application connects directly, the HTTP client layer must provide equivalent guarantees: resolve, check **all** addresses, connect using the exact approved address, preserve the original hostname for TLS/SNI and certificate validation, and block out-of-policy redirects. Calling `InetAddress.getAllByName()` and then letting another HTTP client re-resolve on its own suffers from **TOCTOU (time-of-check/time-of-use)**: the checked IP can differ from the IP actually used at connect time.

### Targets That Need Protection

- **Loopback, unspecified addresses, and internal networks:** `127.0.0.0/8`, `::1`, private IPv4 ranges, IPv6 unique-local, internal services and ports.
- **Link-local and metadata:** IPv4 `169.254.0.0/16`, IPv6 `fe80::/10`, plus platform-specific metadata paths or management endpoints.
- **Non-Internet-routable ranges:** multicast, reserved, broadcast, IPv4-mapped IPv6, obscure IP encodings; classification must use a trusted IP/CIDR library and up-to-date policy.
- **Workload identities and response data:** service tokens, secrets, tenant data, internal service outputs, and logs. Some libraries automatically attach `Authorization`, `Cookie`, or headers that can leak secrets externally if clients are mis-reused.
- **System resources:** connection pools, worker threads, bandwidth, CPU, memory, disk storage, and job queues. SSRF can also cause DoS via huge downloads or slow-loris endpoints.

Never assume "public IP means safe": a public service can redirect, reflect requests, return malicious payloads, or be compromised. Network address filtering is one layer; **business-level destination policies** and response handling remain necessary independently.

## 4. Architectural Decisions by Control Level

Choose the design granting the least network capability actually required by the business need:

| Business need | Preferred API contract | Reason |
|---|---|---|
| Fetch image stored internally | `POST /v1/image-previews { "assetId": "..." }` | Client does not choose URLs or network targets |
| Fetch image from integrated vendor | `{ "provider": "vendorA", "imageId": "42" }` | Backend builds URL from fixed template and validates ID |
| Fetch from a few approved partner domains | `{ "url": "https://assets.partner.example/..." }` + host allowlist | Flexible path/query while fixing destination scope |
| Truly support arbitrary Internet URLs | URL + isolated fetch sandbox, connect-time egress proxy, quotas, and content checks | Requires coordinated app, DNS, network, and runtime controls |

With a user-supplied URL, the backend **reaching a network-valid destination** does not mean the caller **is allowed to read that destination's content**. For instance, `https://assets.partner.example/private/other-tenant.png` may match an allowed host while belonging to another tenant. When asset identifiers exist, use tenant-scoped partner APIs or resource ID controls; never treat a hostname allowlist as proof of read permission on the resource.

### Safer REST Resource Design

A preview API should treat URL fetching as a costly, risky operation rather than making `GET /preview?url=...` a heavy network side effect. For example:

```http
POST /v1/image-previews HTTP/1.1
Authorization: Bearer <token-with-previews:write>
Content-Type: application/json
Idempotency-Key: 5c4d...user-generated-key

{"url":"https://assets.partner.example/items/42.png"}
```

If fetching/scanning an image can take time, return an asynchronous job:

```http
HTTP/1.1 202 Accepted
Location: /v1/image-previews/jobs/pv_8f9b
Content-Type: application/json
Cache-Control: no-store

{"id":"pv_8f9b","status":"QUEUED"}
```

Each job must bind to `tenantId`, creator, quotas, and destination policy. **Workers must re-check policy at actual fetch time**, even when validated at enqueue: URLs, DNS, partner configs, and policies can change over time. `Idempotency-Key` prevents duplicate jobs on client retries, but does not replace quotas/rate limits or SSRF checks. `GET /v1/image-previews/jobs/{id}` must verify job ownership to prevent IDOR/BOLA.

## 5. Checking URLs Properly: Parse, Normalize, and Allowlist

Never build security checks using `url.startsWith("https://partner")`, hand-rolled regexes, or substring searches like `.example.com`. Cases involving userinfo (`@`), prefix-alike hosts, encoding, IPv6, trailing dots, Unicode/IDN, and schemes easily cause string expressions to parse differently from HTTP clients.

A clear policy should define:

1. Accept only **absolute URLs** with permitted schemes, typically `https` for external sources. Reject `file:`, `ftp:`, `gopher:`, `jar:`, `data:`, `http+unix:`, or schemeless URLs. If business rules truly need HTTP, restrict specific destinations and assess unencrypted transport risks.
2. Use a standard URI parser to extract scheme, authority, hostname, port, path, and query. Reject ambiguous URIs, empty hosts, `userinfo` (`user:pass@host`), fragments, or unnecessary components.
3. Enforce **exact** host allowlists and intentional ports, ideally server-configured static hosts. If supporting subdomains, match DNS labels on dot boundaries, e.g. `host == "example.com" || host.endsWith(".example.com")`, and only when all subdomains are trusted. This check still does not verify the resolved IP.
4. If the policy permits internationalized domain names, convert/match IDN consistently to avoid homographs. With fixed ASCII allowlists, reject any non-matching host rather than silently normalizing special characters.
5. Cap URL length, query length, redirect count (ideally **0**), response bytes, and connect/response/total job timeouts. Never trust the target server's declared `Content-Length` as a cap; count actual bytes read.
6. IP/CIDR policies must be enforced **at connection time** across all IPv4 and IPv6 addresses, including via proxies, DNS aliases, link-local ranges, mapped addresses, and service mesh connections.

Example URL cases that naive string checks miss:

| Illustrative URL | What must be checked |
|---|---|
| `https://assets.partner.example/a.png` | Approved host, HTTPS, valid path |
| `https://assets.partner.example.evil.test/a.png` | Completely different host; string prefix is insufficient |
| `https://assets.partner.example@evil.test/a.png` | Has userinfo; actual host is `evil.test` |
| `https://assets.partner.example:8443/a.png` | Port outside allowlist |
| `https://assets.partner.example./a.png` | DNS form with trailing dot; requires consistent canonicalization policy, must not slip past matching |
| `http://127.0.0.1/admin` | Scheme/loopback must be blocked |
| `https://[::1]/admin` | IPv6 loopback, must be blocked |
| `https://assets.partner.example/a.png#x` | Fragments are not sent to servers, usually unnecessary and should be rejected in this contract |

Avoid trying to enumerate every exotic IPv4 representation (integer, octal, hex, mixed encoding). Let a trusted URI/IP parser and **actual egress-layer connection enforcement** govern the target; never normalize and guess via custom regexes.

## 6. Redirects and DNS Rebinding: One Check Is Not Enough

### Redirects from an Allowlisted Target

An initial URL matching the allowlist can return `301`, `302`, `303`, `307`, or `308` with `Location` pointing to another host. When a client enables `followRedirects(ALWAYS)`, pre-request checks no longer protect the second hop. The safe default is to **disable automatic redirects**. If business rules require following redirects, parse and validate **each `Location` resolved against the current URL**, capping hops, scheme, host, port, and destination IPs at connect time; never forward secret headers, credentials, or cookies to another origin.

```mermaid
sequenceDiagram
    participant A as API fetcher
    participant P as Allowlisted host
    participant X as Disallowed target
    A->>P: GET /img/42
    P-->>A: 302 Location: http://127.0.0.1/admin
    Note over A: Redirects=NEVER
    A-->>A: Reject, do not call URL in Location
    Note over X: Receives no request
```

### DNS Rebinding and TOCTOU

A domain can return multiple A/AAAA records or change records over time. Dangerous failure pattern:

```text
09:00:00 validation: resolve host -> Internet IP, pass
09:00:01 HTTP client: re-resolve host -> private IP, connect
```

Calling `InetAddress.getAllByName(host)` in a service and then calling `HttpClient.send(URI.create(url))` **does not guarantee** the checked IP is the connected IP. DNS caches, CNAMEs, dual-stack resolution, proxies, or network layers can diverge.

Proper implementations typically either: (a) enforce a **mandatory outbound proxy** applying policy when the proxy resolves and opens sockets, rejecting forbidden addresses and blocking direct non-proxy egress; or (b) use an HTTP transport with a custom DNS resolver/connect hook pinning the exact verified IP at socket connect while preserving TLS SNI/hostname verification against the **original host**. Both must validate all candidate addresses rather than picking one convenient A record and letting the client fall back to others.

Subnet-level NetworkPolicies/firewalls can block paths to internal ranges, though standard Kubernetes NetworkPolicy alone does not provide complete dynamic FQDN allowlisting. For arbitrary URLs, use an egress gateway/proxy capable of filtering domains, ports, and destination IPs with auditing. Check outbound paths for pods, init containers, job workers, service meshes, and sidecar networks; a rule on the frontend does not protect a worker running elsewhere.

## 7. Java/Spring Example: Lock Policy, Disable Redirects, and Cap Bodies

Suppose the backend only needs to fetch JPEG/PNG images from **two approved hosts**: `assets.partner.example` and `images.vendor.example`. The sample design uses Java 17+ `java.net.http.HttpClient`, an application URL policy component before fetching, and a mandatory independent egress layer blocking prohibited destination IPs at connect time. **The Java snippet alone does not defeat DNS rebinding on direct connections**; deploy the egress proxy/gateway and network policies from Section 6 for complete defense.

### 7.1. Checking URLs at the Application Boundary

```java
package com.example.catalog.security;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;
import java.util.Set;
import org.springframework.stereotype.Component;

@Component
public final class ExternalImageUrlPolicy {
    private static final int MAX_URL_LENGTH = 2048;
    private static final Set<String> ALLOWED_HOSTS = Set.of(
            "assets.partner.example", "images.vendor.example");

    public URI requireAllowed(String input) {
        if (input == null || input.isBlank()
                || input.length() > MAX_URL_LENGTH
                || !input.equals(input.trim())) {
            throw new DisallowedUrlException();
        }

        final URI uri;
        try {
            uri = new URI(input); // parse URI structure, never use startsWith
        } catch (URISyntaxException ex) {
            throw new DisallowedUrlException();
        }

        String host = uri.getHost();
        if (!uri.isAbsolute()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || host == null
                || !ALLOWED_HOSTS.contains(host.toLowerCase(Locale.ROOT))
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || (uri.getRawQuery() != null
                    && uri.getRawQuery().length() > 1024)) {
            throw new DisallowedUrlException();
        }
        return uri;
    }

    public static final class DisallowedUrlException
            extends RuntimeException {
        public DisallowedUrlException() {
            super("URL is outside the permitted source policy");
        }
    }
}
```

In this example, the allowlist holds **fixed ASCII hostnames**. Any non-matching `URI.getHost()` (including ambiguous host forms) is rejected without trying to fix the URL for the user. Rejecting fragments and userinfo keeps the contract simple. `uri.getPort() == -1` means default HTTPS port 443; only port 443 is allowed if specified explicitly. Partner domains must come from server/deployment configuration, never from the body or a tenant editing a shared allowlist.

### 7.2. HTTP Client with Connection, Redirect, and Data Limits

```java
package com.example.catalog.integration;

import com.example.catalog.security.ExternalImageUrlPolicy;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public final class ExternalImageFetcher {
    private static final int MAX_BYTES = 5 * 1024 * 1024;
    private static final Set<String> MEDIA_TYPES = Set.of(
            "image/png", "image/jpeg");

    private final ExternalImageUrlPolicy policy;
    private final HttpClient client;

    public ExternalImageFetcher(ExternalImageUrlPolicy policy) {
        this.policy = policy;
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
        // Runtime environment must enforce egress via policy gateway.
        // Do not rely on system proxy settings as proof of IP control.
    }

    public byte[] fetch(String rawUrl)
            throws IOException, InterruptedException {
        URI uri = policy.requireAllowed(rawUrl);
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "image/png, image/jpeg")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                // Including 3xx: NEVER auto-follow Location.
                throw new IOException("Source did not return HTTP 200");
            }

            String contentType = response.headers()
                    .firstValue("Content-Type")
                    .orElse("")
                    .split(";", 2)[0]
                    .trim().toLowerCase(Locale.ROOT);
            if (!MEDIA_TYPES.contains(contentType)) {
                throw new IOException("Unsupported source media type");
            }

            long announcedSize = response.headers()
                    .firstValueAsLong("Content-Length").orElse(-1);
            if (announcedSize > MAX_BYTES) {
                throw new IOException("Source image too large");
            }

            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            byte[] chunk = new byte[8192];
            int length;
            while ((length = body.read(chunk)) != -1) {
                if (length > MAX_BYTES - buffer.size()) {
                    throw new IOException("Source image exceeded size limit");
                }
                buffer.write(chunk, 0, length);
            }
            byte[] data = buffer.toByteArray();
            verifyMagicBytes(data, contentType);
            return data;
        }
    }

    private static void verifyMagicBytes(byte[] bytes, String mediaType)
            throws IOException {
        boolean png = bytes.length >= 8
                && (bytes[0] & 0xff) == 0x89
                && bytes[1] == 'P' && bytes[2] == 'N' && bytes[3] == 'G'
                && bytes[4] == 0x0d && bytes[5] == 0x0a
                && bytes[6] == 0x1a && bytes[7] == 0x0a;
        boolean jpeg = bytes.length >= 3
                && (bytes[0] & 0xff) == 0xff
                && (bytes[1] & 0xff) == 0xd8
                && (bytes[2] & 0xff) == 0xff;
        if (!((mediaType.equals("image/png") && png)
                || (mediaType.equals("image/jpeg") && jpeg))) {
            throw new IOException("Source image signature is invalid");
        }
    }
}
```

The code above is **intentionally only the application defense layer**. For production, configure outbound routing exclusively through an approved proxy/gateway or connect-time IP-checking transport; proxy policies must block loopback/private/link-local/reserved ranges across both IPv4 and IPv6 and prevent direct bypass. If routing via an HTTP proxy, verify `CONNECT`, TLS hostname, and certificate validation behavior in real deployment. The sample intentionally avoids performing a pre-request DNS check and falsely declaring itself safe.

`HttpRequest.timeout` bounds request duration per JDK behavior, yet stream reading and total job runtime still require **deadlines/cancellation** enforced at the worker or transport layer: an endpoint can send headers immediately and trickle the stream forever. `MAX_BYTES` stops oversized bodies even when `Content-Length` is missing or forged; production also needs caps on total concurrency, memory, decompressed image dimensions, and decode time (preventing decompression/image bombs). Magic bytes are a preliminary check; before storing or thumbnailing, use a safe image decoder checking pixel bounds and actual format. Never let clients control `Accept-Encoding`, `Host`, `Authorization`, or proxy headers.

### 7.3. Spring REST Endpoint and Authorization Checks

```java
package com.example.catalog.api;

import com.example.catalog.security.ExternalImageUrlPolicy;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record ImagePreviewRequest(@NotBlank String url) {}
record PreviewJobResponse(String id, String status) {}

@RestController
@RequestMapping("/v1/image-previews")
public class ImagePreviewController {
    private final ExternalImageUrlPolicy urlPolicy;
    private final PreviewJobService jobs;

    public ImagePreviewController(ExternalImageUrlPolicy urlPolicy,
                                  PreviewJobService jobs) {
        this.urlPolicy = urlPolicy;
        this.jobs = jobs;
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SCOPE_previews:write')")
    public ResponseEntity<PreviewJobResponse> create(
            @Valid @RequestBody ImagePreviewRequest request) {
        URI approved = urlPolicy.requireAllowed(request.url());
        // jobs.enqueue(...) must bind user/tenant from SecurityContext,
        // apply quotas, and pass URL to worker to RE-VERIFY at fetch time.
        String jobId = jobs.enqueue(approved.toString());
        return ResponseEntity.accepted()
                .header("Location", "/v1/image-previews/jobs/" + jobId)
                .body(new PreviewJobResponse(jobId, "QUEUED"));
    }
}
```

`PreviewJobService` here is an **illustrative business port**, to be implemented with tenant/owner/quotas, idempotency, worker URL re-verification, and egress controls. To run in production, provide the service implementation and enable method security (`@EnableMethodSecurity`) so `@PreAuthorize` applies. With JWTs, the resource server must verify signature, issuer, audience, and expiry; the `previews:write` scope does not protect network destinations on its own.

### 7.4. Returning Consistent HTTP Errors Without Disclosing Internal Networks

One way to define API error contracts:

| Case | Suggested HTTP | Notes |
|---|---:|---|
| Malformed JSON, unparseable URL | `400 Bad Request` | `invalid_request`; provide enough detail for client to fix syntax |
| Syntactically valid URL with disallowed host/scheme/port | `422 Unprocessable Content` or `400` per contract | Same generic message, never reveal internal addresses |
| Missing or invalid bearer token | `401 Unauthorized` | Include appropriate `WWW-Authenticate: Bearer` |
| Valid token lacking scope/tenant permission | `403 Forbidden` | Do not conflate with policy-rejected URLs |
| Job exceeds quota/rate limit | `429 Too Many Requests` | Optionally include `Retry-After` |
| Source returns 3xx/4xx/5xx preventing worker from fetching | Job state `FAILED_SOURCE`; if synchronous, possibly `502 Bad Gateway` | Never copy raw upstream errors, bodies, or sensitive headers |
| Source connection times out | Job state `FAILED_TIMEOUT`; if synchronous, possibly `504 Gateway Timeout` | Bounded timeout, never retry infinitely |
| Worker or egress infrastructure temporarily unavailable | `503 Service Unavailable` or fitting job state | Separate infrastructure outages from invalid URLs |
| Source payload too large | Job state `FAILED_SIZE`; possibly `422`/`502` per contract | `413` is usually reserved for oversized **API request bodies** |

The contract's choice between `400` and `422` for URL policy violations must be consistent in OpenAPI; avoid using `403` for every blocked URL as it can be confused with caller authorization. For asynchronous jobs, once `202` is sent, later fetch failures surface in job state and metrics rather than altering the already-sent `202`. `Retry-After` during temporary outages should reflect recovery capacity to prevent synchronized client retry storms.

Example response when URL is out of scope:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/source-url-not-allowed",
  "title": "Source URL is not allowed",
  "status": 422,
  "detail": "Use an HTTPS URL from an approved image provider"
}
```

Never return `detail` messages like `"127.0.0.1:8080 runs admin console"` or traces exposing DNS records, IPs, upstream bodies, or cloud metadata. Detailed causes may be recorded in internal logs **with tokens/credentials redacted**, capping URL length to prevent log injection or high-cardinality metrics.

## 8. Controlling Egress, Identity, and Response Data Processing

A layered defense model:

| Layer | Primary protection | Common mistake |
|---|---|---|
| API contract | Accept `resourceId`/`providerId` instead of arbitrary URLs when possible | Granting unnecessary URL-fetching capabilities |
| Authorization | JWT/scope, tenant, job/asset permissions, quotas | Assuming authenticated users may fetch any URL |
| URL parser/policy | HTTPS scheme, host/port allowlist, reject userinfo/fragments, length limits | `startsWith`, substring regex, or self-declared hosts from JWT/body |
| HTTP transport | Redirects disabled by default, timeouts, response size limits | Allowing 302 hops to other hosts, holding connections indefinitely |
| DNS/egress | Enforce policy at connect time, block private/link-local/loopback for IPv4/IPv6 | Pre-resolving once and letting client re-resolve |
| Runtime | Run fetcher with minimal privileges, isolated network namespace, no sensitive credentials | Giving worker the same identity as admin services |
| Response processing | Cap bytes/decoding, verify content types, store privately, never render raw HTML/SVG | Trusting `Content-Type`, enabling XSS or parser-based SSRF |
| Observability | Metrics by outcome, allowlisted host, and target class; alerts | Putting raw URLs/tokens into metrics and logs |

**Never forward secrets to user-supplied URLs.** Avoid reusing HTTP clients configured with default `Authorization`, cookies, mTLS client certificates, or internal headers when fetching user-chosen URLs. For partners requiring auth, use a dedicated client scoped to **one fixed partner**, never mixing partner A's token onto user-selected URLs. Disable cross-origin redirects; outbound requests should run under reduced-privilege identities and dedicated egress whenever possible.

**Never trust returned data.** A file downloaded from an approved host is still external input. If the server parses HTML, XML, SVG, Office documents, or PDFs, disable external entity/resource fetching in parsers, block subresource URLs, use sandboxes, and cap resources. For images, verify format and pixel bounds before storing or displaying. For user-served content, consider `Content-Disposition: attachment`, Content Security Policy, `X-Content-Type-Options: nosniff`, and isolated storage domains to limit impact if a source returns active content.

**Do not rely solely on cloud metadata hardening.** While secure IMDS settings or disabling unused metadata reduce risk, SSRF can still target other internal services; enforce blocks at egress and minimize service account privileges. Secrets, signed headers, and process environment credentials should be scoped strictly to workloads that need them.

### Multi-Tenant Operations and Background Jobs

If one tenant submits hundreds of thousands of URLs, even valid destinations can be abused to exhaust bandwidth. Apply per-tenant quotas, per-source concurrency limits, result size caps, queue depth limits, retry caps, and job TTLs. Use exponential backoff with jitter for retryable network errors; never retry policy-violating URLs or blocked redirects. Every job must audit `allowed/denied` decisions, keeping only normalized hosts and finite reason codes in logs.

## 9. Layered SSRF Testing

SSRF prevention cannot be proven with a single URL-parsing unit test. You must also verify real connection paths and HTTP client behavior across DNS, redirects, and malformed responses.

### 9.1. Unit Tests for URL Policy

JUnit 5 example for `ExternalImageUrlPolicy`:

```java
package com.example.catalog.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class ExternalImageUrlPolicyTest {
    private final ExternalImageUrlPolicy policy =
            new ExternalImageUrlPolicy();

    @Test
    void acceptsApprovedHttpsImageSource() {
        var uri = policy.requireAllowed(
                "https://assets.partner.example/items/42.png");
        assertEquals("assets.partner.example", uri.getHost());
    }

    @Test
    void rejectsUntrustedAndAmbiguousDestinations() {
        String[] denied = {
                "http://127.0.0.1/admin",
                "https://[::1]/admin",
                "https://169.254.169.254/latest/",
                "https://assets.partner.example.evil.test/item.png",
                "https://assets.partner.example@evil.test/item.png",
                "https://assets.partner.example:8443/item.png",
                "https://assets.partner.example./item.png",
                "file:///etc/hosts",
                "//assets.partner.example/item.png",
                "https://assets.partner.example/item.png#fragment"
        };
        for (String url : denied) {
            assertThrows(
                    ExternalImageUrlPolicy.DisallowedUrlException.class,
                    () -> policy.requireAllowed(url), url);
        }
    }
}
```

These tests verify **the parsing and allowlist logic**, not DNS rebinding or network policies; an allowed hostname can still resolve to a disallowed IP. Never log literal URLs containing `@` or misleading characters without normalizing/escaping.

### 9.2. Integration Tests for Redirects, DNS, and Egress

Set up a mock server/capture proxy in an isolated test environment and verify that **requests reaching forbidden destinations equal 0**. Minimum test cases:

| Scenario | Test setup | Passing criterion |
|---|---|---|
| Redirect from allowed host | Mock valid host returns `302 Location: http://127.0.0.1/...` | Fetcher rejects 3xx; opens zero connections to redirect target |
| DNS returns private IP | Test DNS/gateway returns a private-network IP for an allowed host | Egress layer blocks **before connect** |
| DNS changes after validation | First lookup returns public IP, connect-time lookup returns private IP | Connect-time policy still blocks (no TOCTOU) |
| Multiple A/AAAA records | One public IP and one private/internal IPv6 IP | Zero connection attempts to any disallowed IP |
| IPv4-mapped IPv6, link-local, loopback | Use safe address fixtures without calling real services | Blocked across alternate address encodings |
| Unbounded response | Server sends headers then streams infinitely/trickles | Worker cancels on deadline and reclaims resources |
| Wrong or missing `Content-Length` | Server exceeds `MAX_BYTES` | Stops reading at threshold, does not buffer entire payload |
| Spoofed Content-Type | Declares `image/png` with HTML or other payload | Rejected during format/decoder verification |
| High URL concurrency | Tenant floods jobs targeting valid hosts | Quotas/concurrency limits enforce stability |
| Proxy disconnected | Egress proxy times out/returns 5xx | Job fails cleanly without falling back to direct connections |
| Wrong scope/tenant | Token lacks `previews:write`, accesses another tenant's job | API returns 403/404, creates no job and leaks no data |

When running MockWebServer or WireMock on `localhost`, distinguish two test types: (a) testing HTTP client logic inside test networks via **dependency injection/test transport** or DNS fixtures; (b) testing real egress policies using isolated containers/network namespaces/proxies. **Never add `localhost` to production allowlists just to simplify testing.** Tests must prove outbound requests are blocked, not only that controllers return `422` or `502`.

### 9.3. Testing REST and Contract Documentation

Controller tests with `MockMvc` can verify body constraints and permissions:

```java
// Controller test pseudocode: jobs mocked and method security enabled.
mockMvc.perform(post("/v1/image-previews")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_previews:write")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"url\":\"https://assets.partner.example/a.png\"}"))
    .andExpect(status().isAccepted());

mockMvc.perform(post("/v1/image-previews")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_profile")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"url\":\"https://assets.partner.example/a.png\"}"))
    .andExpect(status().isForbidden());
```

`spring-security-test`'s `jwt()` creates a mock Authentication for authorization tests; it **does not prove** JWT signatures, issuers, audiences, or egress behavior. Separate JWT security integration tests and network integration tests are needed. OpenAPI should document URL constraints, file types, quotas, job responses, `400/401/403/422/429`, and how clients retrieve job failure states.

## 10. Observing and Responding to SSRF Incidents

Add metrics that detect incidents without turning logs into collectors of sensitive URLs:

- `url_fetch_total{outcome=allowed|policy_denied|redirect_denied|dns_denied|timeout|upstream_error|oversize|success}` with finite enumerated labels; never use arbitrary raw URLs/queries/hostnames as labels.
- Connect/read/total job latency, downloaded bytes, queued jobs, concurrent outbound requests, and queue wait times.
- Blocked egress connections grouped by target class (`loopback`, `private`, `link_local`, `reserved`, `unapproved_host`), without exposing internal IPs to clients.
- Alerts on sudden denial spikes, unfamiliar hosts, disallowed redirects, queue backlogs, or proxy disconnects.

Runbook when anomalous access is detected:

1. Inspect egress logs and network flows to identify workload, user/tenant/job ID, policy outcome, and target class; never share tokens or full URLs carrying query secrets.
2. Temporarily disable URL fetching or tighten allowlists/quotas if actively exploited; verify whether any outbound path bypasses the proxy.
3. Assess impact on internal services, metadata, credentials, and data returned via APIs/jobs; rotate secrets if exposure is evidenced.
4. Add tests for the observed variant (redirects, DNS, IPv6, parser), and deploy application fixes **alongside** egress policies.
5. Monitor denies/timeouts/fetch rates after remediation; update the threat model and audit other URL-fetching features.

## 11. Practice Exercises

### Exercise 1 — Analyze a Preview Creation Endpoint

An API lets clients call `GET /v1/preview?url=...`. The backend uses `new URL(url).openStream()` with no timeout and returns the body directly to the client. Callers are authenticated via JWT, but control `url`.

Requirements: identify at least **six risks** and redesign the HTTP/resource contract appropriately. Explain how to separate preview creation permissions from network access permissions and how to cap costs.

*Hint:* arbitrary URLs, non-HTTP schemes, redirects, DNS rebinding, missing timeouts/size caps, internal data exposure, cross-tenant resource access, side-effecting GET, DoS. Propose `POST /v1/image-previews` creating a `202` job, host/IP policy, egress enforcement, authz, quotas, and response validation before display.

### Exercise 2 — Choosing the Right Defense Level

The development team plans to call `InetAddress.getByName(uri.getHost())`, check `!isSiteLocalAddress()`, and pass the raw URI to `RestClient` for fetching. Explain why this design is insufficient and propose two fixes with clear trade-offs.

*Hint:* checks only one record; `isSiteLocalAddress()` misses many special-use addresses; IPv6, DNS rebinding, and HTTP client re-resolution remain exposed. Option A mandates an egress proxy enforcing checks at connect time with no bypass. Option B uses an HTTP transport with a DNS resolver/connect hook pinning verified IPs while keeping TLS hostname verification and blocking redirects. Both still need a business allowlist.

### Exercise 3 — Spring Practice + Tests

Implement `ExternalImageUrlPolicy`, `ExternalImageFetcher`, and `POST /v1/image-previews`. Configure method security, `SCOPE_previews:write`, `@Valid`, and a global `ProblemDetail` exception handler for disallowed URLs. Write JUnit tests for URLs with `@`, unusual ports, IP literals, fragments, and mock sources returning `302`, `200` with oversized body, and `200` with spoofed `Content-Type`.

*Acceptance criteria:* requests with forbidden URLs create no jobs or outbound requests; redirect tests prove zero second hops; timeouts/size caps prevent workers from hanging indefinitely; error responses disclose no infrastructure details; every job binds to tenant/owner.

### Exercise 4 — DNS Changes During Job Execution

A URL on an allowed host has a public A record when the user submits the job. Ten minutes later, when the worker processes it, DNS changes to a private IP. The API saved `validated=true` at enqueue time and the worker performs no extra checks.

Requirements: trace the failure path, redesign from controller to worker/egress, and propose three metrics/alerts to detect it. Explain why simply lowering DNS cache TTLs cannot solve the problem.

*Hint:* a validation flag does not bind the later connection IP; the worker must re-check policy and egress must enforce rules at connect time. Measure `dns_denied`, `policy_denied`, and job failures/timeouts; correlate job IDs with egress decisions while bounding label cardinality.

### Exercise 5 — Reviewing Data Permissions and Callback URLs

A SaaS system lets tenants register `https://hooks.partner.example/notify` and automatically POSTs new orders. The domain is allowlisted, but users can pick paths/queries and send multi-tenant data.

Requirements: design tenant permission controls, webhook signing, credential protection, redirect handling, and response handling; identify what is still missing if only HTTPS/hostname are checked.

*Hint:* authorize the owner of both the webhook configuration and each order, scope payloads by tenant, sign requests with a per-tenant/endpoint secret, omit internal auth headers, forbid redirects, enforce quotas/egress, and never return raw responses. HTTPS and hostname checks do not stop IDOR/BOLA or cross-tenant data leaks.

## 12. Pre-Production Checklist

| Item | Verification question |
|---|---|
| Contract | Can `assetId`/`providerId` replace URLs? If URLs are needed, are scheme/host/port/media/size limits documented in OpenAPI? |
| Trust | Are URLs from bodies, files, redirects, HTML parsers, and jobs all treated as untrusted and re-verified in workers? |
| Policy | Is the URI parsed properly? HTTPS only? Exact host allowlist? Blocks userinfo, fragments, non-standard ports, IP literals? |
| Egress | Is policy enforced at socket connect or via a mandatory proxy? Blocks private/loopback/link-local/reserved IPv4/IPv6 with no worker bypass? |
| Redirects & DNS | Are redirects off by default? No re-resolution TOCTOU? Checks all records, CNAME/IPv6, and TLS hostname/SNI? |
| Resource limits | Are connect/read/job deadlines, byte caps, media/content validation, quotas, concurrency, and retry budgets enforced? |
| Identity | Are JWT/scopes, tenant isolation, job/asset permissions, minimal service identity, and non-forwarding of secrets enforced? |
| Errors | Are 400/401/403/422/429 distinguished from upstream failures? Does Problem JSON hide internal network info? |
| Testing | Have unit URL, redirect, DNS rebinding, private IPv4/IPv6, oversized body, timeout, job authz, and real egress tests run? |
| Operations | Are bounded-cardinality metrics, deny audits, alerts, runbooks, and an emergency fetcher kill switch in place? |

## 13. Foundational References

- **OWASP SSRF Prevention Cheat Sheet:** URL/IP/domain validation cases, DNS rebinding defense, network segmentation, and allowlists.
- **OWASP API Security Top 10 (2023), API7 — Server Side Request Forgery:** SSRF in modern APIs when servers fetch user-supplied URLs.
- **CWE-918 — Server-Side Request Forgery:** vulnerability definition and scenarios leading to unintended outbound requests.
- **RFC 3986 — URI Generic Syntax:** scheme, authority, path, query, fragment structure, and common URI parsing pitfalls.
- **RFC 9110 — HTTP Semantics:** status codes, redirects, and HTTP method semantics.
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` error response format.
- **Java `java.net.URI` and `java.net.http.HttpClient` documentation; Spring Security & Spring MVC reference:** URI handling, redirects, timeouts, authn/authz, and validation for the version in use.

An application-layer URL check in the controller cuts common mistakes, but the decisive SSRF boundary sits at the **actual outbound connection**. A strong design narrows destination selection per business rules, re-verifies in workers, blocks invalid network paths at connect time, refuses uncontrolled redirects, and treats all data fetched from the Internet as untrusted input.
