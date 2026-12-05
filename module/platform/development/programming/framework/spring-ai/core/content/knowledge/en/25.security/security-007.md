# Controlling URLs and Media Files to Reduce SSRF Risk

Spring AI applications often accept images, documents, or audio from users to send to models. This data may be uploaded directly or referenced by URL. If the backend fetches a URL supplied by a user, a model, or a document, an attacker can exploit the application server as a proxy to reach internal networks. This is the Server-Side Request Forgery (SSRF) risk category.

SSRF can occur before Spring AI even calls the model: the backend downloads an image, PDF, or content from a URL to construct a `Resource` and attach it to `Media`. The risk also arises when the application fetches URLs returned by a model, follows redirects to other destinations, or allows a provider to fetch external URLs on the application's behalf. Therefore, you must control URLs, the fetching process, and media files before passing them into the AI pipeline.

## 1. SSRF in AI-Integrated Applications

SSRF occurs when a server-side component issues a request to an address controlled by an untrusted source. Without destination restrictions, the backend can be tricked into accessing:

- Internal services reachable only from the server's network.
- Cloud infrastructure or container environment metadata endpoints.
- Non-public admin interfaces, database proxies, or service discovery endpoints.
- Loopback, private network, link-local, or special-purpose IP ranges.
- A hostname that initially looks public but redirects or resolves via DNS to an internal address.

In Spring AI applications, common pathways include:

1. A user submits an image URL and the backend downloads it to construct `Media`.
2. A user submits a PDF, audio, or video URL for the backend to fetch and process.
3. A model returns a URL in its response or tool arguments; the backend automatically fetches it.
4. A retrieved document contains a URL and the pipeline automatically fetches the referenced resource.
5. The application forwards an unvalidated URL to a provider API for the provider to fetch the media directly.

Using Spring AI `Media` does not inherently cause SSRF. The risk arises in whichever component actually accesses the URL. Clearly identify whether the backend, a proxy, an MCP server, or the provider is fetching the data, and enforce policies at that exact boundary.

## 2. Safe Flow for URLs and Media

A pipeline should validate the URL before issuing any network request and inspect the content after downloading:

```mermaid
flowchart TD
    A[URL or file from user] --> B[Authenticate user and check permissions]
    B --> C[Validate URL or upload metadata]
    C --> D{Destination permitted?}
    D -->|No| X[Reject]
    D -->|Yes| E[Bounded outbound fetch]
    E --> F[Check status, redirect, size, and MIME]
    F --> G[Check magic bytes and decode media]
    G --> H[Scan/strip metadata per policy]
    H --> I[Create validated Resource]
    I --> J[Spring AI Media and Prompt]
    J --> K[Model processing]
```

The core rule is never to pass a raw URL string straight from a request into an HTTP client or `ResourceLoader`. URLs must go through a fetcher with explicit policies; received bytes must pass format, size, and content checks before reaching the model.

## 3. Allow Only Necessary Schemes, Hosts, and Ports

If the use case only needs images from a partner CDN, configure a specific host allowlist. A baseline policy typically:

- Allows only `https`.
- Allows only the default or approved port, typically 443.
- Rejects URLs containing username/password (`userinfo`).
- Rejects URLs missing a hostname or non-absolute URIs.
- Rejects IP literals if the use case only permits approved hostnames.
- Matches hostnames strictly against the allowlist; never use boundaryless string checks like `endsWith("example.com")`.
- Caps URL length and the number of URLs per request.
- Disallows schemes such as `file:`, `ftp:`, `gopher:`, or custom schemes unless explicitly needed and controlled.

For example, `images.partner.example` may be permitted, whereas `images.partner.example.attacker.invalid` must be rejected. Suffix string matching without proper hostname boundary checks can allow spoofed domains.

## 4. Enforcing URL Policies on the Backend

You can encapsulate URL rules into a shared component used across all media-fetching flows:

```java
import java.net.IDN;
import java.net.URI;
import java.util.Locale;
import java.util.Set;

import org.springframework.stereotype.Component;

@Component
class MediaUrlPolicy {

    private static final Set<String> ALLOWED_HOSTS = Set.of(
            "images.partner.example",
            "cdn.example.net"
    );

    URI validate(String rawUrl) {
        if (rawUrl == null || rawUrl.isBlank() || rawUrl.length() > 2048) {
            throw new IllegalArgumentException("Invalid URL.");
        }

        final URI uri;
        try {
            uri = URI.create(rawUrl).normalize();
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid URL.");
        }

        if (!uri.isAbsolute()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawUserInfo() != null
                || uri.getHost() == null
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("URL not permitted.");
        }

        String host;
        try {
            host = IDN.toASCII(uri.getHost(), IDN.USE_STD3_ASCII_RULES)
                    .toLowerCase(Locale.ROOT);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid hostname.");
        }

        if (host.endsWith(".")) {
            host = host.substring(0, host.length() - 1);
        }

        if (!ALLOWED_HOSTS.contains(host)) {
            throw new IllegalArgumentException("Host is not in allowlist.");
        }

        return uri;
    }
}
```

The host list in this example is illustrative; production must load it from managed, reviewed configuration. Exact matching after IDN normalization prevents many hostname spoofing tricks. Never dynamically add user-supplied hosts to the allowlist.

This code is an input-validation layer and does not on its own prevent DNS rebinding or guarantee that the socket connects to the checked IP. Combine it with network-layer DNS/egress controls as covered below.

## 5. Blocking Internal IP Addresses and DNS Rebinding

A hostname allowlist is best when domains are known in advance. If a use case must accept flexible hostnames, inspect DNS resolution results and block all non-public or unapproved addresses, including:

- IPv4 private, loopback, link-local, unspecified, multicast, reserved, and carrier-grade NAT ranges.
- IPv6 loopback, link-local, unique-local, multicast, and special-purpose ranges.
- IPv4-mapped IPv6 or address representations that can bypass IPv4-only filters.
- Any address belonging to internal networks, VPNs, VPCs, Kubernetes clusters, or organizational management ranges.

Do not check only the first DNS address. A hostname can return multiple A/AAAA records; evaluate every address that could be used. Some helper APIs like `InetAddress.isSiteLocalAddress()` do not cover all special IP ranges and should not be treated as a complete SSRF filter.

### DNS Rebinding

In DNS rebinding, a hostname can resolve to a public IP when the application checks it, yet return an internal IP when the HTTP client connects moments later. Resolving DNS just to check and letting the client resolve again introduces a TOCTOU (time-of-check to time-of-use) gap.

Appropriate mitigations include:

1. Prefer a fixed hostname allowlist.
2. Use an outbound proxy or egress gateway capable of validating destinations after DNS resolution and at connection time.
3. Block internal, loopback, link-local, metadata, and management ranges/ports at the firewall.
4. If IP pinning is necessary, ensure TLS still verifies the certificate against the original hostname and sets SNI/Host headers properly; never swap the URL to an IP and disable TLS verification.
5. Re-validate every redirect target before opening the next connection.

Never write a naive IP filter with a few conditions and treat it as the sole defense. Egress network policy is a critical defense layer because it applies even if application URL logic has a bug.

## 6. Redirects Must Be Controlled

An allowlisted URL can return an HTTP redirect pointing to another hostname or IP. If the HTTP client follows redirects automatically, the second request can hit a disallowed destination.

For media fetching:

- Disable automatic redirects unless genuinely needed.
- If redirects must be supported, cap the hop count tightly and re-validate scheme, host, port, and DNS/IP on each hop.
- Never allow redirects to downgrade from HTTPS to HTTP.
- Never forward credentials, cookies, or auth headers to another host.
- Reject redirects to IP literals, non-allowlisted hostnames, or internal addresses.
- Record blocked redirects as metadata without logging URLs containing tokens or sensitive query parameters.

Example configuring Reactor Netty not to follow redirects automatically:

```java
import java.time.Duration;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient httpClient = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(5));

WebClient mediaWebClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .codecs(codecs -> codecs.defaultCodecs().maxInMemorySize(5 * 1024 * 1024))
        .build();
```

The `maxInMemorySize` limit in the example is 5 MiB and should be tuned per use case. This configuration controls redirects and codec decode memory; it does not replace URL allowlists, DNS/egress filtering, status checks, or file content verification.

## 7. Limiting Media Download Requests

Even a valid URL can return oversized payloads or respond very slowly. A safe fetcher must bound:

| Limit | Purpose |
| --- | --- |
| Connect timeout | Avoid waiting indefinitely when a connection cannot be established |
| Response/read timeout | Bound time spent waiting for data |
| Total request duration | Bound the full download and any redirects |
| Content-Length | Reject early when declared size exceeds threshold |
| Actual body size | Catch missing/spoofed Content-Length or chunked transfers |
| Redirect count | Prevent long redirect chains or loops |
| URLs per request | Prevent one request from triggering excessive outbound fetches |
| Concurrent fetches | Protect connection pools, threads, and memory |

Never trust `Content-Length` reported by a remote server. It can be absent or misreport actual bytes. Always enforce body limits while reading, including for chunked responses.

Accept only policy-permitted success HTTP statuses, verify `Content-Type`, and validate byte content. Do not automatically retry repeatedly on 403, 404, or unsupported formats; retries are only appropriate for well-defined transient errors.

## 8. Verifying MIME Type and Actual Content

The `Content-Type` header or file extension does not prove actual content. An attacker can serve an HTML file or arbitrary data labeled `image/png`.

Before constructing `Media`, the backend should:

1. Read the declared MIME type and check it against an allowlist.
2. Verify magic bytes or file signatures using a proper file-identification library.
3. Decode with a dedicated parser/library to verify the file is genuinely valid.
4. Check image dimensions, pixel count, frame count, audio duration, or PDF page count.
5. Enforce limits on decompressed/decoded data to prevent decompression bombs or image bombs.
6. Scan for malware when required by file type and system policy.
7. Reject corrupted files, unsupported formats, or structurally anomalous files.

For example, a 200 KB JPEG can declare huge pixel dimensions that force a decoder to consume massive memory. Checking compressed file size alone is insufficient; bound decoded dimensions as well.

## 9. Controlling Direct File Uploads

Direct uploads are usually easier to control than fetching arbitrary URLs because the backend receives the bytes directly in the request. Nevertheless, uploaded files remain untrusted data.

In Spring Boot, a controller can accept `MultipartFile`, but never promote `getOriginalFilename()` or `getContentType()` into trust decisions. You must:

- Authenticate the user and verify upload permissions.
- Enforce request size limits at both the reverse proxy/gateway and the application.
- Verify actual bytes, MIME signatures, and decodability.
- Generate new filenames on the backend; never use client-controlled names or paths as storage paths.
- Store temporary files outside the web root with minimal filesystem permissions.
- Bound pixels, frames, duration, page counts, and post-decode size.
- Delete temporary files on success, failure, timeout, or client cancellation.
- Never run arbitrary file parsers inside processes with broad access privileges.

If files are stored long-term, use object storage with explicit bucket policies, encryption, access controls, and retention periods. Download URLs should be generated by the application after verifying permissions, not supplied by users.

## 10. Create Spring AI Media Only from Validated Resources

Once data has been fetched or uploaded and validated, construct a backend-controlled `Resource` and wrap it in `Media`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.content.Media;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.core.io.Resource;
import org.springframework.util.MimeTypeUtils;

byte[] validatedImageBytes = mediaValidationService.validateImage(downloadedBytes);

Resource imageResource = new ByteArrayResource(validatedImageBytes) {
    @Override
    public String getFilename() {
        return "validated-image.png";
    }
};

UserMessage message = new UserMessage(
        "Describe the details observed in the image.",
        List.of(new Media(MimeTypeUtils.IMAGE_PNG, imageResource))
);
```

This example assumes `mediaValidationService` has verified signatures, decoding, dimensions, and file policies. The MIME type in `Media` must reflect the actual format after inspection or conversion. Never tag JPEG bytes as `IMAGE_PNG` merely because a filename ends in `.png`.

Prefer passing a `Resource` backed by controlled bytes or internal storage. Avoid building a `UrlResource` directly from a user URL and feeding it into the model pipeline without a dedicated fetch policy.

## 11. When the Provider Fetches Media URLs Directly

Some provider APIs accept image or document URLs instead of uploaded bytes. In that case, the provider accesses the URL from its own infrastructure. Distinguish clearly:

- If the backend fetches the URL first and sends bytes, the backend owns SSRF risk during the fetch step.
- If the backend passes a URL for the provider to fetch, verify whether the provider supports that URL, its access scope, and URL expiration; never assume the provider enforces the same SSRF policies as your application.
- If the URL contains an access signature (signed URL), that URL is a temporary credential; restrict permissions, expiration, and target object, and never log query strings.
- Never send internal URLs, URLs reaching private resources, or URLs containing embedded credentials.

When the provider must fetch media, a safer pattern is storing the file in application-managed object storage and issuing a short-lived signed URL scoped strictly to reading that single object. Use this only when the provider is authorized to reach that storage and data policies permit it.

## 12. URLs Returned by Models or Tools Are Also Untrusted

Models can generate URLs in answers, structured outputs, or tool arguments. This content remains untrusted data. Never automatically:

- Fetch every URL suggested by a model.
- Render model-generated markdown image URLs through a backend proxy.
- Open URLs in a server-side browser or HTTP client without applying policy.
- Follow redirects or send credentials to model-generated URLs.
- Invoke a `fetch_url` tool with a model-chosen destination without restrictions.

If the use case requires fetching a resource referenced by the model, route the URL through the same `MediaUrlPolicy` and controlled fetcher. The model has no authority to expand allowlists or alter network configuration.

## 13. Network Egress Protection

Application-layer checks should be reinforced by network policies:

- Block outbound traffic to loopback, private, link-local, multicast, metadata, and unnecessary management ranges.
- Allow the application to connect only to approved proxies or external services.
- Use an egress proxy to log and enforce centralized policies where supported by the architecture.
- Isolate the AI service's network segment from databases and control planes.
- Deny media-fetching processes broad access to internal services.
- Restrict DNS resolvers to organization-managed resolvers only.
- Monitor anomalous outbound destinations and drop non-compliant connections.

Network policy acts as defense-in-depth for bugs in parsers, URL validators, or HTTP libraries. Even if the application is exploited through another URL-loading path, an egress firewall can still block connections to internal resources.

## 14. Error Handling and API Responses

Classify errors by stage so clients receive appropriate responses:

| Error | Suggested Response | Internal Action |
| --- | --- | --- |
| Invalid scheme/host or outside allowlist | `400 Bad Request` or `422 Unprocessable Entity` | Reject prior to outbound request |
| Uploaded file exceeds limit | `413 Payload Too Large` | Abort processing and clean up temp files |
| Unsupported MIME/format | `415 Unsupported Media Type` | Do not call the model |
| Destination unreachable or timed out | `502 Bad Gateway` or appropriate retry status | Log error code without exposing internal IPs or DNS details |
| Corrupted media content | `422 Unprocessable Entity` | Record validation failure |
| AI provider rejects media | Normalized AI integration error | Check capability and format |

Never return internal IP addresses, DNS resolution results, stack traces, full signed URLs, or auth header details to users. Keep external messages concise; keep internal logs focused on error codes and correlation IDs with restricted access.

## 15. Testing SSRF and Media Validation

Tests should cover the URL parser, HTTP fetcher, network policy, and media decoder:

1. Valid `https` URLs targeting allowlisted hostnames are accepted.
2. Disallowed schemes, unexpected ports, `userinfo`, or malformed URLs are rejected.
3. Spoofed hostnames like `allowed.example.attacker.invalid` do not pass the allowlist.
4. Loopback, private, link-local, IPv6 local, and special-purpose IPs are blocked.
5. Hostnames resolving to multiple A/AAAA records where any IP is disallowed must be rejected.
6. DNS rebinding or DNS changes between check and connect are blocked at egress/pinning layers.
7. Redirects to non-allowlisted hosts or internal IPs are blocked.
8. Redirect loops or exceeding max hops are rejected.
9. Responses missing `Content-Length` or using chunked encoding still enforce actual body limits.
10. Timeouts, oversized bodies, error statuses, and mismatched `Content-Type` headers are handled.
11. Files with spoofed MIME types, invalid magic bytes, or parser errors are rejected.
12. Oversized pixel dimensions, overly long audio, excessive PDF pages, or anomalous compressed files are bounded.
13. URLs generated by models/tools pass through the exact same policy.
14. Query strings containing tokens or signed URLs never appear in logs.

Use mock HTTP servers and test DNS resolvers to simulate redirects, slow responses, changing DNS records, and large bodies. Never hit real internal addresses just to test policy; use test doubles and isolated environments.

## 16. Observing Without Exposing Sensitive URLs

Record metadata sufficient for investigation:

- Correlation ID, use case, and protected user/tenant scope identifiers.
- Scheme, normalized hostname or host group, without logging full query strings.
- Allowlist outcome, redirect count, DNS/connect/read timings, and HTTP status.
- Actual byte size, verified MIME type, media type, and decode outcome.
- Target model/provider and AI request status after media passes validation.
- Error codes, timeouts, retries, and rejection reasons.

Do not log signed URLs, query tokens, cookies, API keys, file contents, or sensitive transcripts by default. When URL correlation is needed, store a hash/fingerprint or sanitized resource ID instead of the full URL. Avoid putting high-cardinality URLs or user IDs into metric labels.

## 17. Self-Check

1. At which stages in a Spring AI multimodal pipeline can SSRF arise?
2. Why is exact hostname allowlisting safer than suffix string matching?
3. What gap does DNS rebinding exploit between check time and connection time?
4. Why must automatic redirects be disabled or re-validated at every redirect hop?
5. Why are `Content-Type` and file extensions insufficient to confirm valid media?
6. Which limits should be enforced when fetching media from a remote URL?
7. How do responsibilities and risks differ when the provider fetches a URL directly vs. when the backend fetches it?
8. Why must URLs generated by models or tools go through the same policy?
9. What additional protection layer does a network egress policy add beyond an application URL validator?

Controlling URLs and media is part of the security boundary when bringing external data into Spring AI. Validate schemes/hosts/ports, control DNS and redirects, bound outbound requests, verify actual bytes before creating `Media`, and enforce network-layer egress policies. Never let URLs from users, documents, tools, or models dictate which destinations the backend is allowed to reach.
