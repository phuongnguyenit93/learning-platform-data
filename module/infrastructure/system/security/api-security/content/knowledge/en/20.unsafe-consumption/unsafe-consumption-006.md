# Limiting Redirects, Response Size, and Nested Payloads

An API can properly authenticate callers and thoroughly enforce authorization yet still be exhausted by oversized data or responses. An endpoint that fetches content from a client-supplied URL can be led across multiple redirects to internal services; an upstream can return gigabyte-sized bodies or compressed data that expands massively; a JSON payload nested thousands of levels deep can overflow parser stacks or exhaust CPU and memory. This falls under **unsafe consumption of APIs**: consuming resources from requests, responses, or dependent services without imposing proper bounds.

The three control areas covered in this lesson are:

- **Redirects:** hop counts, destinations, and method/credential changes across each hop.
- **Response size:** actual byte counts, decompressed size, headers, duration, and resources while reading responses.
- **Nested payloads:** depth, element counts, field lengths, and data-structure complexity.

Limits must be enforced across multiple layers: gateway/reverse proxy, HTTP client, parser, service, and network infrastructure. Limiting `Content-Length` alone or setting only a timeout is insufficient to protect the full processing flow.

## 1. Why Are Redirects, Response Size, and Nested Payloads an Attack Surface?

Consider an endpoint that lets users submit a URL to generate a document preview:

```http
POST /api/v1/previews HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "url": "https://files.example.net/document"
}
```

The server calls that URL, receives the response, decompresses it if needed, parses the content, and builds a preview. A single request can trigger an entire chain of resource consumption:

1. The URL returns `302` to another host; the server keeps following redirects.
2. The new destination returns another redirect, forcing the server to open multiple connections.
3. The response has a huge `Content-Length` or omits the header altogether.
4. The compressed body is small, but decompresses into gigabytes.
5. The JSON/XML content has deep nesting or an enormous number of nodes.
6. Parsers and renderers keep allocating large object graphs, images, or documents in memory.

Outcomes can include SSRF, exhausted connection pools, high CPU, heap exhaustion, long-held threads, growing work queues, or surging external service costs. An attacker does not even need to send one large request; many small requests can trigger expensive operations simultaneously.

## 2. Bounding Redirects with an Explicit Policy

A redirect is an HTTP response instructing the client to send a request to another URI. Common statuses include `301`, `302`, `303`, `307`, and `308`. HTTP clients can follow redirects automatically, but library defaults rarely align with an application's security policy.

An endpoint fetching external URLs should enforce an explicit redirect policy:

- Disable automatic redirects if every destination must be inspected.
- Allow only a small number of hops, such as at most 3 or 5; base the exact number on business needs.
- Detect redirect loops and bound total duration for the entire chain.
- Permit only required schemes, typically `https`; reject downgrades from HTTPS to HTTP.
- Validate host, port, DNS, and IP addresses at every hop, not just the initial URL.
- Never forward `Authorization`, cookies, API keys, or secret headers to a different origin.
- Allow only methods and content types appropriate to the function; for resource fetching, prefer `GET` only.
- Never let a redirect alter permission scope or turn a read operation into a side-effecting request.

If the business flow does not need redirects, reject all redirect responses. Disabling redirects is the simplest and most controllable option for many URL-fetching endpoints.

### Understanding Differences Among Redirect Statuses

| Status | Typical client behavior | Key caveat |
|---|---|---|
| `301 Moved Permanently` | Permanent redirect; some clients convert POST to GET | Do not rely on automatic library behavior for requests with bodies |
| `302 Found` | Temporary redirect; POST handling varies across clients | Define an explicit method policy |
| `303 See Other` | Typically switches to GET (except HEAD) | Original request body is not resent as a normal POST |
| `307 Temporary Redirect` | Preserves method and body | Can resend payloads to a different origin |
| `308 Permanent Redirect` | Preserves method and body | Can resend payloads to a different origin long term |

When an HTTP client follows redirects automatically, it may decide method, body, headers, and credential handling on its own. For APIs handling sensitive data, control redirects manually or allow only tested behavior.

### Bounding Hop Count and Total Duration

Bounding per-request timeouts is not enough if each hop consumes nearly the full timeout. For example, 5 redirects with a 10-second timeout each can tie up a worker for nearly 50 seconds. Enforce all of:

- `maxRedirects`: maximum number of redirects.
- Connect timeout: time to establish a connection.
- Response/read timeout: time waiting for data or gaps without receiving more data.
- Overall deadline: maximum time for the entire redirect chain and body read.
- Max response headers: limit on header count and total header size.

The overall deadline must propagate across every hop and must never reset on redirect. Once the deadline expires, abort the request and close the connection/stream.

## 3. Validating Every Redirect Target to Prevent SSRF

Do not validate only the first URL. Each redirect response can route the server to a different host, port, or IP. Every new destination must pass the exact same policy checks as the initial URL.

A validation sequence may include:

1. Parse `Location` into a valid URI, handling both absolute URIs and relative URIs against the current base URI.
2. Normalize scheme, hostname, port, and path consistently.
3. Verify the scheme against an allowlist; reject `file:`, `ftp:`, `gopher:`, and unsupported schemes.
4. Verify hostname and port against business allowlists.
5. Resolve DNS and inspect all returned IP addresses.
6. Reject loopback, private, link-local, multicast, unspecified, and special-use ranges under IPv4/IPv6 policy.
7. Connect to the exact validated IP or use an egress proxy enforcing the same policy to mitigate DNS rebinding/TOCTOU.
8. Re-validate all subsequent redirects and never send credentials across disallowed origins.

Examples of destinations to block depending on environment include `127.0.0.1`, `::1`, RFC1918 ranges, IPv6 unique-local, link-local, and cloud metadata endpoints. Do not block only a single fixed metadata hostname; enforce network range controls and actual egress paths.

### DNS Rebinding and TOCTOU

A hostname can resolve to a public IP during validation and then switch to an internal IP at connection time. If the application checks DNS once while the HTTP client resolves it again later, an attacker can exploit the gap between check and use.

Mitigations:

- Check all A/AAAA records and reject if any disallowed address appears.
- Bind the validated resolution result to the actual socket connection, or use an egress proxy that enforces destination policy at connect time.
- Handle CNAME chains and re-resolution per policy; do not inspect only the initial hostname string.
- Check IPv4-mapped IPv6 addresses and non-standard IP representations.
- Never allow clients to select proxies, resolvers, or arbitrary `Host` headers.
- Combine application allowlists with firewall/network policies blocking outbound traffic to internal networks and metadata.

Validating URL strings with regex is insufficient. Validate the parsed URI, DNS resolution results, and the exact address the socket connects to.

### Never Forward Credentials Across Different Origins

When redirecting from `https://service-a.example` to `https://service-b.example`, never automatically forward `Authorization`, `Cookie`, `Proxy-Authorization`, API keys, or headers carrying internal data. The safe default is stripping credentials whenever the origin changes; if the new target needs credentials, retrieve separate credentials per policy and target audience.

An origin consists of scheme, host, and port. Comparing hostnames alone is insufficient if port or scheme changes. Never forward client certificates or proxy credentials in ways that accidentally extend identity to another target.

## 4. Response Size: Never Trust Content-Length

`Content-Length` is useful for rejecting obviously oversized responses early, but it is not an authoritative source for body size:

- The header may be absent on streaming or chunked responses.
- A server can misreport it or send an amount inconsistent with actual bytes.
- The body may be compressed, making wire bytes far smaller than decompressed data.
- Some HTTP clients decompress automatically and hide the original wire size from the application.
- A response can stream infinitely or trickle slowly without tripping per-chunk limits.

Therefore, count actual bytes while reading the stream and enforce limits both before and after decompression. If `Content-Length` exceeds the limit, reject early; if it is smaller or absent, keep counting bytes until the stream ends.

### Multi-Layer Limits

| Limit | Goal |
|---|---|
| Max response header bytes/count | Prevent oversized or excessive headers |
| Max wire bytes | Bound data transferred from upstream |
| Max decoded bytes | Bound data after decompression |
| Max expansion ratio | Detect abnormal compression expansion |
| Max body read duration | Avoid holding resources indefinitely |
| Max idle/read timeout | Terminate stalled streams |
| Max concurrent fetches | Cap simultaneous connections/tasks |
| Max buffered bytes | Cap data retained in RAM |

Limits should be tuned by content type. A thumbnail image, a PDF document, and a CSV report have very different legitimate sizes. Never pick a single huge limit across all endpoints merely to avoid user errors.

## 5. Preventing Decompression Bombs and Over-Compressed Responses

A tiny gzip response can decompress into huge volumes of data. If an application bounds only wire bytes, an attacker can use a compression bomb to exhaust heap, CPU, or temporary disk space.

Apply these controls:

- Bound compressed bytes and decompressed bytes independently.
- Bound the expansion ratio when the format and library allow safe measurement.
- Bound decompression duration and concurrent decompression streams.
- Support only required content encodings; reject unsupported encodings.
- Avoid multi-layer automatic decompression or unbounded encoding chains.
- Cap archive entry counts, total decompressed size, and individual entry sizes when processing ZIP/TAR files.

Never decompress entire payloads into RAM. Prefer streaming, write to quota-bounded temporary storage, check limits continuously during decompression, and delete temporary files on both success and failure.

## 6. Validating Content-Type and Actual Format

Never treat an upstream-declared `Content-Type` as proof that content is safe. A server can return HTML, JSON, XML, PDF, or binary payloads with wrong or intentionally misleading headers.

Define a content-type allowlist per feature:

- Endpoints expecting only JSON should reject HTML/XML and unsupported content types.
- PDF preview endpoints should accept only verified PDF formats, parsed by updated libraries under resource limits.
- Image uploads/fetches should inspect signatures/magic bytes and decode using safe libraries rather than trusting file extensions.
- Never automatically render external HTML/JavaScript within the main application's origin.
- Prevent arbitrary MIME sniffing; serve downloaded responses with appropriate `Content-Disposition` and `X-Content-Type-Options: nosniff`.

If fetched content is stored and later served to users, isolate the file-serving origin from the main application, enforce separate access controls, and consider malware scanning based on your threat model.

## 7. Nested Payloads: Limiting Depth and Complexity

A JSON payload that is small in bytes can still construct an extremely expensive structure if deeply nested or packed with nodes:

```json
{
  "node": {
    "node": {
      "node": {
        "node": {
          "value": "..."
        }
      }
    }
  }
}
```

A payload can cause issues through:

- Deep object/array nesting overflowing parser or recursive code stacks.
- Huge counts of fields, array items, or nodes inflating memory and traversal time.
- Very long strings or numbers with millions of digits consuming CPU/RAM.
- Repeated nested objects causing validation and mapping to allocate many copies.
- References or aliases in formats supporting references creating complex or cyclic structures.
- Duplicate JSON keys causing parsers or gateway/backend layers to interpret requests differently.

Do not set only a body-size limit. A 500 KB payload containing tens of thousands of tiny objects or extreme depth can still impose severe load.

### Limits for JSON

A JSON policy may specify:

| Property | Illustrative limit |
|---|---:|
| Decompressed request body | 1 MB |
| Nesting depth | 32 levels |
| Total tokens/nodes | 20,000 |
| Elements in an array | 1,000 |
| Fields in an object | 100 |
| String length | 8,000 characters |
| Number token length | 64 characters |

These are illustrative values only. Real limits must fit the schema and use case. Batch endpoints may need tighter bounds; legitimate imports can use dedicated upload/job flows rather than raising body limits across the entire API.

Reject duplicate keys or define explicit handling so gateways, validators, and backends do not interpret the same JSON with different values. Never let a parser ignore certain fields while the authorization layer reads different ones.

## 8. Controlling XML, YAML, Multipart, and Archives

Nested payloads are not limited to JSON. Every format has distinct risks:

| Format | Risks | Key controls |
|---|---|---|
| XML | XXE, entity expansion, deep nesting | Disable DTDs/external entities, enable secure processing, bound depth/nodes/bytes |
| YAML | Alias/anchor expansion, dangerous object construction | Safe constructor, disable untrusted tags, bound aliases/depth/nodes |
| Multipart | Too many parts, oversized fields, abnormal filenames/paths | Bound total request, part count, field size, file size, and filenames |
| ZIP/TAR | Zip bombs, archive traversal, huge entry counts | Bound entry count, total decompressed size, ratio, and path canonicalization |
| GraphQL | Deep/complex queries, repeated aliases | Depth limits, complexity/cost analysis, pagination, and timeouts |

For XML, disable external entities and DTDs when not required by the business flow. For YAML, use safe parsing modes only; never allow external payloads to instantiate arbitrary classes or objects. For archives, never write entries using raw paths; canonicalize and verify paths stay inside the target directory after decoding, while blocking symlinks and path traversal.

## 9. Limiting Complexity by Schema and Business Rules

Parsers understand syntax only. Applications must enforce business meaning and operational cost:

- Item counts in batches do not exceed allowed limits.
- Every referenced ID has a valid type and belongs to the caller's scope.
- Nested object depth matches the domain model.
- Clients cannot submit arbitrary relation trees or expand every relation.
- Filter, sort, and projection fields belong to an allowlist.
- Queries cannot specify unbounded depth or join counts.
- Nested operations enforce caps on side effects and total cost.

For example, an order creation endpoint might allow up to 50 items. If a client sends 50 items where each has a child array of thousands of elements, capping only the top-level items is insufficient. Define limits for every nested collection and for the request's total node/operation count.

For GraphQL, limiting query byte size is insufficient because a short query can request deeply nested data or multiply work via aliases. Enforce depth limits, complexity/cost limits, pagination, and resolver concurrency; analyze queries before execution.

## 10. Streaming Responses Instead of Unbounded Buffering

A common mistake is loading the entire response into a `byte[]` or `String` before checking its length. By then, memory has already been consumed before the limit executes.

Safe processing pattern:

1. Check status, headers, and `Content-Length` if present for early rejection.
2. Open the response stream and read chunk by chunk.
3. Accumulate actual byte count; abort immediately once the limit is exceeded.
4. If decompressing, count both compressed and decompressed bytes.
5. Enforce deadlines/read timeouts during reading.
6. Write into a bounded buffer or quota-enforced temporary file instead of holding huge payloads on the heap.
7. Pass to the parser only after content type, size, and policy checks pass.
8. Close streams and responses and delete temporary files across all success/failure paths.

If an API must relay large data to a client, stream it with backpressure and total byte/duration bounds. There is no need to buffer the entire response in memory. However, still verify permissions, content type, and caching policy before returning data externally.

## 11. Reactor Netty WebClient Configuration Example

With Spring WebFlux, you can configure an HTTP client to disable automatic redirects, enforce timeouts, and limit codec buffering:

```java
@Bean
WebClient externalFetchClient() {
    HttpClient httpClient = HttpClient.create(
            ConnectionProvider.builder("external-fetch")
                .maxConnections(50)
                .pendingAcquireMaxCount(100)
                .build())
        .followRedirect(false)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
        .responseTimeout(Duration.ofSeconds(5));

    return WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .codecs(codecs -> codecs.defaultCodecs()
            .maxInMemorySize(2 * 1024 * 1024))
        .build();
}
```

This configuration is illustrative; include Reactor Netty and Spring WebFlux dependencies/imports compatible with your project version. `followRedirect(false)` forces the application to make redirect decisions explicitly; `responseTimeout` does not replace the overall deadline for the entire workflow; `maxInMemorySize` caps data buffered by codecs in matching execution paths rather than acting as a global byte limit for all streaming responses. `maxConnections` and `pendingAcquireMaxCount` limit connection pool pressure and do not replace per-client rate limiting.

When reading large responses, use streaming APIs and count bytes yourself. Calling `bodyToMono(String.class)` or `bodyToMono(byte[].class)` typically buffers data to materialize the final value; avoid it for responses without strict upper bounds.

### Controlled Redirect Handling Flow

This can be modeled in pseudocode:

```text
currentUri = validateInitialUri(inputUrl)
deadline = now + overallTimeout

for hop from 0 to maxRedirects:
    assert deadline not expired
    validate scheme, host, port and DNS/IP for currentUri
    request = build GET without forwarding credentials to new origin
    response = send with auto-redirect disabled and bounded timeouts

    if response is not redirect:
        validate status, headers and content type
        stream body while counting wire/decoded bytes
        stop when any size/deadline limit is exceeded
        return bounded result

    if redirect is not allowed or hop == maxRedirects:
        reject response

    nextUri = resolve Location against currentUri
    validate nextUri from the beginning
    close current response
    currentUri = nextUri

reject redirect limit exceeded
```

The pseudocode highlights that every hop must be re-validated. In production implementations, ensure DNS/IP validation is tied to the actual connection or enforced at an egress proxy; simply calling `InetAddress.getAllByName()` and letting the HTTP client re-resolve later leaves a TOCTOU window.

## 12. Enforcing Limits at Gateway, Application, and Network Layers

Do not place the entire burden on a single layer:

| Layer | Appropriate limits |
|---|---|
| CDN/WAF/API gateway | Request body size, header size, rate limits, timeouts, connection counts, upload limits |
| Application server | Schema validation, nesting depth, element counts, business cost, concurrency |
| Outbound HTTP client | Redirect policy, connect/read/overall timeouts, response bytes, content encoding |
| Parser/decoder | Depth, token/node count, string/number length, archive expansion |
| Network/egress | Destination allowlists, blocking private/metadata ranges, outbound restrictions |
| Worker/queue | Queue length, job concurrency, deadlines, retry counts, dead-letter policies |
| OS/container | CPU, memory, file descriptors, ephemeral storage, and process limits |

Gateways can reject oversized bodies before requests reach the application, yet lack full visibility into each payload's business cost. Applications understand schemas and permissions, yet rely on network egress policies to block internal connections. Each layer reinforces the others.

## 13. Handling Errors When Limits Are Exceeded

Choose status codes aligned with the limit type to guide clients on whether to fix requests or retry:

| Scenario | Typical HTTP status | Suggested error code |
|---|---:|---|
| Request body exceeds limit | `413 Content Too Large` | `REQUEST_BODY_TOO_LARGE` |
| Nesting depth or node count exceeds schema limit | `400` or `422` per contract | `PAYLOAD_COMPLEXITY_LIMIT_EXCEEDED` |
| Upstream response too large when server fetches on behalf of caller | `502` or contract-defined fetch error | `UPSTREAM_RESPONSE_TOO_LARGE` |
| Redirects exceed hop limit | `502` or contract-defined policy error | `REDIRECT_LIMIT_EXCEEDED` |
| Redirect target blocked by policy | `400`, `403`, or contract-defined fetch error | `REDIRECT_TARGET_NOT_ALLOWED` |
| Upstream wait timed out | `504 Gateway Timeout` | `UPSTREAM_TIMEOUT` |
| Concurrent request limit exceeded | `429` or `503` depending on enforcement layer | `CONCURRENCY_LIMIT_EXCEEDED` |

Never return internal URLs, blocked IPs, DNS resolution results, or firewall details to callers if doing so assists internal network probing. Return a generic message indicating the destination is not permitted. Internal logs retain reason codes and request IDs for investigation.

When the server fetches a URL on behalf of a client, an oversized upstream response is an upstream processing failure; avoid returning `413` as if the client's own request body exceeded limits, unless the contract explicitly defines it as a client-requested operation limit.

## 14. Protecting Retries and Asynchronous Tasks

A fetch request can time out after upstream has finished processing, or a worker can crash mid-download. Uncontrolled retries can spawn many connections and repeatedly download the same huge resource.

Apply these controls:

- Cap retry attempts and use exponential backoff with jitter.
- Retry only transient failures; never retry policy-blocked schemes/hosts or limit-exceeded payloads.
- Maintain an overall deadline across retries rather than resetting timeouts per attempt.
- Use idempotency keys or job IDs for operations with side effects.
- Limit queue depth and concurrent workers.
- Cancel fetches when the client cancels the request if business logic permits, avoiding wasted upstream work.
- Persist job state and clean up temporary data upon retry or failure.

Retries must never bypass redirect, response size, or nested payload policies. Every retry attempt must obey the same or stricter bounds.

## 15. Testing Redirects, Response Size, and Nested Payloads

Testing should cover valid paths, boundaries, and malicious inputs. Use a mock HTTP server in test environments to control redirects, headers, and bodies.

| Category | Test cases |
|---|---|
| Redirect count | 0 hops, exact max hops, and one over max hops |
| Redirect loop | A redirects to B, B redirects back to A |
| Redirect scheme | HTTPS to HTTP, `file:`, unsupported schemes |
| Redirect host | Non-allowlisted host, different port, IP-literal hostname |
| DNS/IP | Loopback, private, link-local, local IPv6, CNAME to blocked IP, multiple A/AAAA records |
| DNS rebinding | DNS returns public IP during check then switches to internal IP before connect |
| Credential forwarding | Cross-origin redirect strips `Authorization`/cookies/API keys |
| Redirect method | `301/302/303/307/308` do not alter method/body outside policy |
| Response size | Large `Content-Length`, spoofed small `Content-Length`, missing header, chunked, and mid-stream limit overflow |
| Compression | Gzip/brotli expansion, unsupported encoding, multi-layer compression |
| Timeouts | Slow connect, slow headers, slow body, stalled stream, and expired overall deadline |
| Headers | Too many headers, oversized headers, or malformed values |
| Nested JSON | Depth over threshold, huge arrays, excessive nodes, overly long strings/numbers, duplicate keys |
| XML/YAML | XXE, entity expansion, alias expansion, extreme depth, and disallowed tags |
| Multipart/archive | Too many parts, large files, zip bombs, archive path traversal |
| Concurrency | Multiple large concurrent fetches, full connection pool, and exceeded queue limits |
| Cleanup | Streams/connections/temp files closed and deleted on success, failure, or cancellation |

Tests must assert not only status codes but also bytes read, open connection counts, timings, queue behavior, memory behavior, and side effects. For DNS rebinding, test at the actual resolver/egress-proxy layer; mocking a URL parser alone is insufficient.

## 16. Monitoring Resource Consumption

Useful metrics include:

- Redirects per request, rejected redirects, and hop-limit breaches.
- Target host/scheme/port categories per allowlist, without logging queries containing secrets.
- Compressed bytes, decoded bytes, expansion ratios, and responses truncated by limits.
- Connect duration, header receipt duration, body read duration, and overall duration.
- Requests rejected due to nesting depth, node count, string length, or body size.
- HTTP client connection pool usage, pending acquisitions, timeouts, and connection resets.
- CPU, heap, garbage collection, temporary storage, queue depth, and worker concurrency.
- Retries, cancellations, and jobs sent to dead-letter queues.

Never log raw URLs with query tokens, `Authorization` headers, cookies, or sensitive bodies. Log scheme, normalized host, port, route template, reason code, request ID, and measured sizes. Handle host/IP logging according to data privacy policies and log access controls.

Configure alerts when average redirect counts spike, response expansion ratios climb, many requests fail due to oversized bodies, connection pools saturate, heap/CPU rises, or queues back up. A single event does not always indicate an attack; correlate with identity, tenant, endpoint, and usage patterns.

## 17. Checklist for Limiting Redirects, Response Size, and Nested Payloads

- [ ] Redirects are disabled or manually controlled by allowlist and max hop count.
- [ ] Every `Location` is parsed, normalized, and re-verified for scheme/host/port/DNS/IP from scratch.
- [ ] DNS rebinding/TOCTOU protections and egress policies block internal/metadata networks.
- [ ] `Authorization`, cookies, API keys, and credentials are never forwarded across origins.
- [ ] Connect timeout, read timeout, overall deadline, header limits, and concurrency limits are configured.
- [ ] `Content-Length` is never trusted alone; actual stream bytes are counted.
- [ ] Compressed bytes, decoded bytes, expansion ratio, and temporary storage are bounded.
- [ ] `Content-Type` and actual format are checked against allowlists.
- [ ] JSON/XML/YAML/multipart/archives bound depth, nodes, fields, items, strings, numbers, and entries.
- [ ] GraphQL or nested queries enforce depth/cost limits and pagination.
- [ ] Parsers and decoders avoid unbounded buffering.
- [ ] Retries enforce backoff, attempt limits, overall deadlines, and proper idempotency.
- [ ] Queues, workers, connection pools, CPU, memory, and temporary storage are bounded.
- [ ] Tests cover redirect loops, cross-origin redirects, DNS rebinding, decompression bombs, and extreme nested payloads.
- [ ] Logs/metrics detect abuse without recording tokens, URL secrets, or sensitive bodies.

## Conclusion

Redirects, response sizes, and nested payloads can amplify a tiny request into many connections, massive byte volumes, vast object graphs, or heavy computation. Control every redirect and resolved destination IP, never forward credentials across origins, count streaming bytes both before and after decompression, and limit depth and complexity across all payload formats. Combining overall deadlines, concurrency limits, egress policies, parser constraints, testing, and monitoring keeps API consumption from clients and upstreams within a predictable resource budget.
