# SSRF Risks When APIs Accept URLs or Access External Resources

An e-commerce application wants to import product images from partner-supplied URLs. The API provides `POST /v1/product-images/import`, accepts a `sourceUrl` field, and uses the backend's HTTP client to fetch the image. The request is syntactically valid, the caller is logged in, and the URL looks like a web address. Can the backend simply issue a `GET` to that address immediately?

**No.** If the URL is controlled by the caller, the server can be tricked into sending requests to **destinations that the caller themselves has no permission to access**, such as internal services, admin ports, loopback addresses, or cloud metadata endpoints. This risk is called **Server-Side Request Forgery (SSRF)**. An API meant only to "fetch images from the Internet" can inadvertently become a gateway into private networks or a data-exfiltration channel.

This lesson belongs to the chapter **Protecting APIs Against Untrusted Input and Traffic** of the **INTEGRATION_API_FUNDAMENTALS** module. Per the module's goal, an API is a **communication contract between systems**: beyond request–response, data, and HTTP, we must define trust boundaries, error behavior, reliability, performance, and compatibility. This lesson focuses on how to **identify, prevent, and test against SSRF** in APIs that fetch URLs or actively connect to external resources.

> **Core Message:** A URL is **untrusted input** when supplied by a client, partner, webhook, or processed content. **Validating a URL string is not enough**; policies must protect the **actual network destination connected to**, redirects, DNS resolution, credentials, and any component capable of issuing unintended outbound requests.

The endpoints, hostnames, timeouts, error codes, and data in this lesson are **learning examples**, not a live production service. Security testing should only be performed in **environments you are authorized to test**, never against another organization's endpoints.

## 1. What Is SSRF and Why Can the Server Be Abused?

In a normal HTTP request, the client calls a published API. With a "fetch URL" feature, the client provides the **target for a second request** executed by the backend:

```mermaid
sequenceDiagram
    autonumber
    participant C as External Client
    participant A as Image Import API
    participant H as Server HTTP Client
    participant N as Network Target
    C->>A: POST /import {sourceUrl: "..."}
    A->>H: Create URL fetch request
    H->>N: HTTP request originating from server network
    N-->>H: Response
    H-->>A: Content / error
    A-->>C: Import result
    Note over A,N: If destination is uncontrolled, server may connect unintentionally
```

The trust paths differ clearly:

- The **external client** is only authorized to invoke the image import feature per contract.
- The **backend** may sit inside a VPC/private network with visibility to internal services, proxies, service discovery, or metadata endpoints that the client cannot reach directly.
- The **backend HTTP client** uses DNS, proxies, redirects, TLS, and credentials configured for the **server environment**, not the caller.
- **Response content** may be returned to the client, logged, stored, stripped for metadata, or passed to another parser.

If the backend takes `sourceUrl` and calls any address, the caller effectively "borrows" the **server's network connectivity privileges**, bypassing perimeter firewalls.

### 1.1. API Patterns Prone to SSRF

All of the following features can open outbound connection surfaces:

| Feature | Controllable Input | Where Does the Second Request Originate? |
|---|---|---|
| Import image by URL | `sourceUrl` in JSON | Server downloads and stores image |
| Generate link preview | URL in text or post content | Worker fetches title, image, favicon |
| Render web page to PDF | Source page URL | Renderer or headless browser opens URL and subresources |
| Configure webhook | Partner's `callbackUrl` | System sends POST events to URL |
| Endpoint checker / status monitor | Service host/URL to probe | Backend performs health checks |
| Remote CSV/XML/JSON import | `importUrl` | Background job fetches and parses file |
| Extract images from HTML/SVG/PDF | Referenced URLs/paths inside document | Parser/renderer may automatically fetch subresources |
| Fetch user/provider avatar/logo | URL in user profile | Server image proxy/cache |
| Sync document via URL | Path sent by integration system | Connector/ETL accesses URL |

The common factor is not **HTTP POST vs. GET**, but **a less-trusted party controlling the destination of a server-initiated operation**.

### 1.2. How SSRF Differs from Easily Confused Vulnerabilities

| Concept | Key Difference |
|---|---|
| **SSRF** | Backend is made to send requests to a destination controlled by an untrusted party. |
| **CSRF** | A user's browser is tricked into sending requests carrying their privileges/session to a target app. |
| **Open redirect** | An endpoint redirects clients to another URL; when **server-side fetch auto-follows redirects**, an open redirect can become a link in an SSRF chain. |
| **SQL injection** | Input breaks database query structure rather than controlling outbound HTTP targets. |
| **XXE** | XML parser processes external entities; if that triggers resource fetching, XXE can create an **indirect SSRF path**. |
| **LFI / local file read** | App reads local files without permission; URL schemes like `file:` can overlap, though not every SSRF reads local files. |

Risks can **chain together**, such as a user uploading an XML file whose parser fetches an external URL. Placing a policy solely at an image-import endpoint is insufficient if renderers, parsers, or workers can still make network calls.

## 2. Consequences: SSRF Is More Than Fetching the Wrong URL

### 2.1. Reading or Affecting Internal Services

A backend can often reach services listening only on **loopback**, private subnets, or a service mesh. If an external caller controls the URL, the server can reach those endpoints even when firewalls block direct Internet access.

Examples of target classes needing protection:

- Internal admin APIs, dashboards, control planes, and health endpoints.
- Databases or caches exposing HTTP administration ports.
- Cloud/platform metadata endpoints.
- Services protected only by "internal network" placement without independent authentication.
- Endpoints issuing temporary workload credentials.

Not every target returns data; some endpoints require tokens, mTLS, or special headers. **SSRF does not guarantee full exploitation**, yet it breaks the assumption that "only internal services can connect."

### 2.2. Exposing Credentials and Sensitive Data

If the backend attaches `Authorization`, `Cookie`, API keys, or internal headers to outbound requests, credentials can be leaked to untrusted destinations. Even without hitting a private network, the server can leak secrets by **forwarding headers to an attacker's host**.

If the API returns the fetched response verbatim, risk escalates: internal data may be **reflected back in responses**, saved files, or preview snippets. Even when the API only reports "success/failure," differences in error types, sizes, and response latency can leak reachability information.

### 2.3. Network Scanning and Resource Exhaustion

An unbounded fetch feature can be abused to:

- Probe multiple hostnames/ports to observe indirect outcomes.
- Send requests to slow services that stall workers.
- Download huge files, decompression bombs, or endless streams.
- Trigger numerous DNS lookups, TLS handshakes, redirects, and concurrent connections.
- Emit webhooks toward unapproved targets, generating unwanted traffic.

SSRF therefore impacts **security, availability, cost, and observability**, not merely whether a URL contains `localhost`.

### 2.4. Blind SSRF

In **blind SSRF**, the caller may not see the response body from the target directly. Yet the outbound request still occurs. Withholding the response body from the client is **not a complete defense**. The system still needs destination, credential, egress, and side-effect controls on outbound requests.

## 3. Identifying Trust Boundaries Using an API Example

Sample API:

```http
POST /v1/product-images/import HTTP/1.1
Host: api.catalog.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "productId": "prod_1042",
  "sourceUrl": "https://images.partner.example/catalog/prod_1042.jpg"
}
```

The **business contract** permits fetching images only from approved hosts, over HTTPS, within size and format limits. An implementation like:

```javascript
// ANTI-PATTERN — never use with client-controlled URLs
const response = await fetch(request.body.sourceUrl);
const data = await response.arrayBuffer();
await saveImage(data);
```

fails to establish any guardrails:

1. How is the URL parsed and normalized?
2. Which schemes, ports, and hostnames are allowed?
3. Do the DNS-resolved IP addresses fall within permitted destination ranges?
4. Can the HTTP client use a proxy or automatically follow redirects?
5. Could the server inadvertently send default credentials?
6. How are downloaded content size and duration bounded?
7. Can the worker reach the internal network even if application validation fails?

**"Authenticated caller"** must never justify skipping these steps. A legitimate user can still enter an unintended URL, or their account can be compromised.

### 3.1. Protective Boundary Diagram

```mermaid
flowchart LR
    C["Client / untrusted content"]
    A["API: validate schema<br/>and source list"]
    J["Least-privilege fetch job"]
    P["Egress proxy / network policy<br/>only approved destinations"]
    E["Permitted HTTP(S) sources"]
    N["Loopback / private network<br/>metadata / control plane"]
    C -->|"sourceUrl"| A
    A -->|"validated job"| J
    J -->|"outbound"| P
    P -->|"allow"| E
    P -. "deny" .-> N
```

**Application-layer checks and network-layer enforcement must complement each other.** If a code path forgets to invoke the validator, the egress policy must still block unauthorized connections. If an egress proxy only checks hostnames while allowing connections to internal IPs returned by DNS, that boundary is inadequate.

## 4. Why Naive URL String Filtering Fails

### 4.1. Hostname Differs from Raw URL String

A URL contains multiple components: scheme, authority, userinfo, host, port, path, query, and fragment. Searching for the substring `"partner.example"` anywhere in the raw URL **does not prove the target host** is `partner.example`.

Alternate URL notations, special characters, percent-encoding, Unicode domains, delimiters, or userinfo credentials can cause string checks and the HTTP client to interpret **two different hosts**.

**Design rules:**

1. Use a **maintained URL parser** with well-defined behavior for HTTP(S) URLs.
2. Accept only **absolute** URLs per the API profile; never concatenate relative URLs onto an internal base.
3. Inspect scheme, hostname, port, userinfo, and forbidden components **on the parsed result**, not by substring search on raw input.
4. Normalize hostnames/IDNA and compare against an **exact allowlist**, avoiding loose suffix matching.
5. Ensure the **same URL interpretation** across validator, redirect handler, proxy, and HTTP client; reject ambiguous forms.

### 4.2. Components That Cause Confusion

| Component | Conceptual Example | Safe Policy in Image Import API |
|---|---|---|
| Scheme | `https:`, `http:`, `file:`, `gopher:` | Only `https:` when contracted; reject other schemes. |
| Userinfo | `user:pass@host` | Reject URLs containing userinfo; never send credentials from URLs. |
| Port | `:443`, `:8080` | Permit only approved ports, e.g., default 443. |
| Host | Domain / IPv4 / IPv6 literal | Host must match approved catalog; example profile rejects caller-supplied IP literals. |
| Fragment | `#section` | Unneeded for server fetch; reject or strip per contract before policy evaluation. |
| Query | `?size=large` | Treat as untrusted data; limit length, never extract credentials. |
| Relative reference | `/admin` | Reject in absolute-URL profile; never join with internal host. |
| Redirect target | HTTP `Location` | Must be validated as a **new URL**; never auto-follow blindly. |

Never **decode repeatedly in a loop** until a string "looks valid": the validator and HTTP client may process percent-encoding differently. Define a single canonicalization method, reject inconsistent forms, and test parsers with edge inputs.

### 4.3. Host Allowlists Must Match Domain Boundaries Properly

Wrong:

```javascript
// Anti-pattern: substring match is not safe hostname validation
if (rawUrl.includes("partner.example")) {
  await fetch(rawUrl);
}
```

Better by design:

```text
Input URL
  -> parse URL per supported HTTPS profile
  -> extract canonical hostname from parser
  -> match against system-managed exact host allowlist
  -> enforce DNS + IP destination + egress policy
  -> connect to verified destination
```

If subdomains must be allowed, rules must clearly distinguish `host == example.test` from `host.endsWith(".example.test")`, control who can register subdomains, and avoid implicitly trusting every subdomain. **Wildcards over domains controlled by arbitrary users or partners** can expand the SSRF surface unexpectedly.

## 5. Internal IPs, Special-Use Addresses, and Metadata Systems

When a URL uses an IP literal or DNS resolves a domain name, the connection target can fall into **disallowed ranges**.

### 5.1. Address Classes to Include in Policy

| Class | Documentation Example / Range | Why Avoid Fetching from a Public API? |
|---|---|---|
| IPv4 loopback | `127.0.0.1`, `127.0.0.0/8` | Reaches processes on the host itself or its network namespace. |
| IPv4 private | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Reaches VPC/LAN and internal services. |
| IPv4 link-local | `169.254.0.0/16` | May reach configuration/metadata services in certain environments. |
| Shared/reserved/special-use | e.g., `100.64.0.0/10`, unspecified, or multicast | Never assume "not in RFC1918 means always safe." |
| IPv6 loopback | `::1` | Analogous to IPv4 loopback. |
| IPv6 unique local | `fc00::/7` | Internal IPv6 addresses. |
| IPv6 link-local | `fe80::/10` | Local link scope. |
| IPv4-mapped IPv6 | IPv4 addresses represented in IPv6 form | Must be unwrapped to effective IP before policy checks. |
| IPv6 unspecified/multicast/special-use | `::`, `ff00::/8`, and special classes | Not approved public Internet destinations. |

This table identifies **risk classes**, not a DIY "complete blocklist" function across all operating systems and IP versions. A stricter strategy for **public URLs** is connecting only to **explicitly approved networks**, backed by a maintained IP-classification library and egress gateway. Dual-stack infrastructure must handle **both A and AAAA records**.

### 5.2. Cloud Metadata Is an Especially Sensitive Resource

Many cloud/container platforms expose configuration or workload credentials via endpoints meant only for authorized local access. If a server fetches arbitrary URLs, an attacker may leverage the server's position to reach metadata or control-plane endpoints.

Defenses:

- Block/restrict outbound paths to **metadata and link-local destinations** per platform policy.
- Enable platform-provided metadata protections, such as requiring session tokens/dedicated headers where supported.
- Grant least-privilege IAM roles to workloads; assume metadata access could occur in other failure modes.
- Never forward environment credentials or headers to caller-specified hosts.
- Monitor denied egress attempts toward sensitive address groups.

**There is no single metadata address across all clouds, containers, and setups.** Know your specific deployment environment; test in authorized environments using safe simulated sinks rather than extracting live credentials as "test proof."

### 5.3. DNS Can Change After Validation

A dangerous flaw:

```text
1. Validator resolves host -> IP A, sees IP A is allowed.
2. Validator returns "OK".
3. HTTP client resolves host again on its own.
4. Actual connection goes to something other than IP A.
```

This is a form of **time-of-check to time-of-use (TOCTOU)** related to **DNS rebinding**. "Resolve once and check" cannot prevent it if subsequent connection steps use a different resolver or IP.

Safe design requires:

1. Enforcing policy on the **actual IP connected to**, not just the IP seen during validation.
2. Checking **every A/AAAA address the HTTP client might choose** and its selection/fallback logic.
3. Ensuring resolution and connection are not decoupled uncontrollably; consider an egress proxy/connector enforcing policy on the real connection target.
4. When connecting to a verified IP, still enforce TLS certificate/hostname verification, `Host`, and SNI per the valid URL; never disable certificate verification just because the IP was pre-selected.
5. Repeating the process on **redirects, retries to different targets, and subsequent fetches**.

### 5.4. CNAMEs, IPv4/IPv6, and Proxies

A domain may traverse CNAME chains before yielding A/AAAA records. Never inspect only the first record or trust a hostname simply because it appears in an allowlist. When an HTTP client prefers IPv6 or falls back to IPv4 on error, **every candidate target must pass policy**.

If an HTTP client picks up a proxy from environment variables, the proxy may resolve hostnames itself, rendering application-level IP checks ineffective over the final destination. **Disable unintended proxies** or route through a **dedicated egress proxy that actively enforces policy** on hostname, IP, port, and redirects. Ensure no alternate network path bypasses the proxy.

## 6. Redirects: Validating Only the First URL Is Not Enough

Suppose an endpoint allows fetching from `https://images.partner.example`. That server might return HTTP `302` with a `Location` header pointing to another host. If the HTTP client has **automatic redirect following** enabled, the next request may violate the initial allowlist.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Import API
    participant P as Egress policy
    participant H as Permitted host
    participant X as Other host / forbidden target
    C->>A: sourceUrl = URL on permitted host
    A->>P: Check initial destination
    P-->>A: Allow
    A->>H: GET URL
    H-->>A: 302 Location: new URL
    Note over A: Redirect must return to policy check
    A->>P: Check new URL/destination
    P-->>A: Deny if outside allowlist
    A-->>C: Error: unsupported source URL
    P -. "Block connection" .-> X
```

### 6.1. Two Sound Policies

**Policy A — Do not follow redirects.** Simpler and suited for APIs fetching images from a fixed source. On `3xx`, return a structured error or accept only a defined safe redirect set.

**Policy B — Controlled redirects.** At **every hop**, parse the new target URL, verify scheme/host/port, real DNS/IP, credentials, and network policy, and cap hop count and total time. If any hop fails → **do not connect to that destination**.

Validating `originalUrl` alone and letting the HTTP client follow arbitrary `Location` headers cannot be safe.

### 6.2. Credentials and Redirects

Never attach the import API's `Authorization` or user bearer tokens to outbound file fetches. If source credentials are required, use **credentials dedicated to that source**, provisioned on the server, sent solely to approved origins, and never carried across redirects to other hosts.

For redirects downgrading HTTPS to HTTP, the example security profile **rejects** them to avoid unprotected transmission.

### 6.3. Handle More Than Just 301/302

HTTP defines multiple redirect codes (`301`, `302`, `303`, `307`, `308`) differing in how method and body are preserved. If fetching only needs `GET`, restrict permitted outbound methods and **never let an unexpected redirect trigger a write request** to a new target.

## 7. Input Policy: Minimize URL Control

The safest solution is often **never letting callers choose arbitrary URLs in the first place**.

### 7.1. Replace URLs with Managed Source Identifiers

Instead of:

```json
{
  "sourceUrl": "https://somewhere.example/any/path"
}
```

design:

```json
{
  "provider": "approved-image-partner",
  "externalAssetId": "prod_1042-main"
}
```

The server builds the endpoint from a **system-owned provider registry**:

```text
provider = approved-image-partner
  -> origin: https://images.partner.example
  -> method: GET
  -> path template: /catalog/{validatedAssetId}
  -> allowed port: 443
  -> response policy: image/jpeg or image/png, <= 8 MiB
```

This enforces **minimal control**: the caller chooses a business entity, not the protocol, host, port, or network zone.

### 7.2. When Accepting URLs Is Unavoidable

Define a concrete profile rather than "any valid HTTP URL":

| Constraint | Illustrative Contract |
|---|---|
| URL | Absolute, canonical structure, max 2,048 characters |
| Scheme | `https` only |
| Host | Provider-managed **exact hostname** list |
| Port | 443 or explicitly registered port per provider |
| IP literal | Rejected in public image-import profile |
| Userinfo | Rejected |
| Redirects | Disabled; or max two hops with revalidation at each hop |
| DNS/IP | Only destinations approved by egress policy; loopback/private/link-local/special-use blocked in public profile |
| Outbound headers | Minimal allowlist; never forward inbound request tokens/cookies |
| Content | Media type and byte limits per use case; inspect actual content |
| Timeout | Bounded connect and total deadlines |
| Duplicate requests | Idempotency/deduplication when creating import jobs |

These numbers are **examples**, not universal safe thresholds. What matters is specifying constraints together with runtime and network enforcement.

### 7.3. What About Valid Use Cases Calling Internal APIs?

You cannot blindly block all private IPs if a legitimate task must call an **internal service**. However, that path should be a **dedicated connector with fixed destination configuration**, service identity, action permissions, and governed network rules—**not** a public `fetch?url=...` allowing clients to target arbitrary private hosts.

Separate the two capabilities cleanly:

- **Public URL importer:** connects outbound to approved Internet sources only, with zero internal credentials.
- **Internal service connector:** calls defined internal endpoints under dedicated workload identity and authorization, rejecting arbitrary host/port inputs from requests.

This separation makes auditing, egress policies, and risk assessment clear.

## 8. Enforce Across Multiple Layers, Not One Validator

| Layer | Role | If Missing |
|---|---|---|
| **API contract** | Limits which sources and purposes callers can specify | Callers send arbitrary URLs expecting backend magic |
| **Schema / URL parser** | Checks syntax, scheme, host, port, length, userinfo | Malformed or ambiguously parsed URLs slip through |
| **Destination allowlist** | Restricts to business-approved sources | Server connects to arbitrary Internet hosts |
| **DNS/IP policy** | Forbids unauthorized loopback/private/link-local/special-use connections | Permitted hostnames can resolve to forbidden networks |
| **Egress gateway / firewall** | Blocks at actual socket layer even when code has bugs | One unvalidated branch can reach internal hosts |
| **Redirect policy** | Re-checks every `Location` or disables redirects | Redirects steer requests outside allowlist |
| **HTTP client policy** | Blocks unintended proxies, header/credential forwarding, unexpected methods | Credentials or requests leak out of scope |
| **Download limits** | Timeouts, byte limits, content-type, decompression bounds | DoS, cost spikes, or dangerous parser loads |
| **Authz and quotas** | Only authorized callers can import, capped by quotas | Normal accounts spam expensive fetch tasks |
| **Logging / monitoring** | Tracks denials, allowed targets, anomalous traffic | Abuse goes unnoticed and hard to investigate |

**A single safeguard can fail.** Default-deny egress, feature-specific allowlists, and credential isolation are vital independent layers when handling untrusted data.

### 8.1. Never Treat One Custom Function as an "SSRF-Safe Guarantee"

The following example is **intentionally insufficient**:

```javascript
// ANTI-PATTERN: checks only initial hostname
const parsed = new URL(sourceUrl);
if (parsed.hostname === "images.partner.example") {
  return fetch(sourceUrl); // fetch may auto-follow redirects or re-resolve
}
```

Even with an exact `hostname` match, `fetch` can still follow redirects, re-resolve to unexpected IPs, or use a proxy. Never consider that code "SSRF fixed."

### 8.2. Safer Architectural Pseudocode

```text
function importExternalAsset(input, principal):
    authorize(principal, "asset.import", input.productId)
    validateRequestSchema(input)

    source = parseCanonicalHttpsUrl(input.sourceUrl)
    require source matches approvedProviderOriginAndPathPolicy
    require source has no userinfo, disallowed port or ambiguous syntax

    job = createIdempotentImportJob(input.productId, source, principal)

worker(job):
    response = controlledEgressClient.request(
        url = job.sourceUrl,
        method = GET,
        headers = safeOutboundHeaderAllowlist(),
        redirectPolicy = validateEveryHopOrDisable,
        destinationPolicy = approvedHostAndActualConnectedIp,
        tlsPolicy = verifyCertificateAndHostname,
        connectTimeout = configured,
        totalDeadline = configured,
        maxBytes = configured,
        noImplicitCredentialForwarding = true
    )
    require response complies with size/content policy
    scanAndParseInRestrictedEnvironment(response.bytes)
    storeValidatedAsset()
    recordAudit(job, outcome)
```

This is an **architectural pattern**, not an installable library. Names like `controlledEgressClient` and `approvedHostAndActualConnectedIp` represent **capabilities that must actually be implemented and tested**; merely naming functions this way does not secure egress.

### 8.3. Why Isolate the Worker?

Even when a URL is fetched safely, the downloaded file remains **externally controlled data**. Image decoders, SVG/PDF/HTML processors, or XML parsers can contain bugs or fetch secondary resources themselves:

- Workers should run with **least system privilege** and without unneeded secrets.
- Parsers/renderers should be **network-restricted** or have no network access when unnecessary.
- Disable external entities, active content, and remote resource loading unless needed.
- Process files within limits on size, depth, time, and memory.
- Never treat `Content-Type: image/png` as proof of safe file content.

If a headless browser renderer can load subresources, validating only the initial page URL **does not stop SSRF from images, scripts, CSS, or iframes**. Policy must apply to **every subrequest** made by the renderer.

## 9. Protecting Content Downloads: Timeouts, Size, and Format

An HTTP fetch to a valid destination can still cause **DoS** if the partner sends huge or ultra-slow content.

### 9.1. Per-Request Budgets

Sample contract for image import:

| Control Variable | Example | Effect |
|---|---|---|
| `maxUrlLength` | 2,048 characters | Bounds abnormal inputs |
| `maxRedirects` | 0 by default; max 2 if enabled | Stops long redirect chains |
| `connectTimeout` | 3 seconds | Prevents hanging on connect |
| `totalTimeout` | 15 seconds | Bounds stalled tasks, including slow-drip bodies |
| `maxTransferBytes` | 8 MiB | Prevents unbounded memory/bandwidth download |
| `maxDecodedBytes` | 16 MiB | Curbs decompression-bomb expansion |
| `maxConcurrentFetches` | Per tenant and worker pool | Bounds concurrency |
| `maxJobsPerMinute` | Per caller/tenant | Prevents repeated-request abuse |
| `allowedMediaTypes` | JPEG/PNG per business requirement | Narrows accepted formats and parsers |

Illustrative thresholds must align with real image sizes, network timing, cost, and SLAs. Never promise `totalTimeout=15s` if your backend/HTTP client lacks a way to abort slow downloads at the deadline.

### 9.2. Do Not Trust `Content-Length` or `Content-Type` Alone

A response may omit `Content-Length`, declare an inaccurate value, or use chunked transfer encoding. You must **enforce byte limits while streaming**, not just check headers before reading.

`Content-Type` can be arbitrarily set by the sender. For images/files, inspect permitted formats, file signatures where appropriate, structure, and parser limits; keep files quarantined until checks pass. If compression is accepted, bound both received bytes and **decompressed** bytes.

### 9.3. Protecting Asynchronous Queues

For large files or CPU-heavy processing, the endpoint may return `202 Accepted` with a job ID for status tracking. However, **enqueuing does not make SSRF disappear**: workers still need egress policies, validation, and least privilege.

Specifically determine:

- Are allowlist rules enforced at **enqueue time** and again at **worker connection time**?
- Does the job store the input URL securely with expiration, quotas, and tenant scoping?
- Do retries target only destinations still passing current policy without following disallowed redirects?
- Does idempotency/deduplication avoid spawning duplicate jobs for the same source on client timeouts?
- Do logs omit URLs containing secret tokens/queries outside policy?

## 10. Special Cases: Webhooks, Link Previews, and Documents with Embedded URLs

### 10.1. Outbound Webhook Registration

An API allowing partners to register callbacks:

```http
POST /v1/webhook-subscriptions HTTP/1.1
Host: api.platform.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "eventType": "reservation.confirmed",
  "callbackUrl": "https://hooks.partner.example/reservations"
}
```

The system will **send events** to `callbackUrl`, making this an **SSRF surface** even though the registration endpoint only stores the URL without fetching it immediately.

Additional controls beyond URL/egress checks:

- Verify the callback belongs to the partner or is approved per policy.
- Restrict event types, registration permissions, and sensitive data eligible to be sent.
- Sign outbound webhooks using per-subscriber secrets/keys if needed; never use internal credentials to call callbacks.
- Never attach inbound `Authorization`, user cookies, or admin headers.
- Prevent excessive redeliveries, design backoff/dead-letter handling, and enforce timeouts.
- Control redirects if callbacks return `3xx`; many systems choose **not to follow** redirects for webhooks.

**Webhook ownership verification does not replace egress controls**: a destination valid at registration time can later change DNS records or return redirects.

### 10.2. Link Previews

A URL pasted into a post can cause the system to fetch HTML, favicons, Open Graph images, or embedded assets. You must restrict **every spawned URL**, not just the initial URL. Process previews in workers lacking internal privileges and route fetches through a dedicated egress-guarded image proxy.

Generating previews inline during user requests causes unpredictable latency; consider offloading to async jobs, caching results per policy, and showing placeholders. Caches must prevent cross-tenant data mixing and avoid caching sensitive content indefinitely.

### 10.3. PDF, SVG, HTML, and XML

These formats can reference external resources or trigger complex behaviors. Verify:

- Does the HTML renderer load external scripts, iframes, CSS, fonts, or images from the network?
- Does the SVG contain external references or active content?
- Does the XML parser permit external entities or network resource resolution?
- Does the PDF converter load external images/URLs?
- Do file-processing dependencies use a different proxy/DNS configuration than the ingress HTTP client?

A strong safeguard is **running parsers without network access**, reading only locally fetched, validated, and stored bytes. If subresources must be fetched, enforce the **exact same URL and egress policies** on every subrequest.

## 11. API Contract: Inputs, Errors, and Retry Behavior

### 11.1. Example Request Schema in JSON/OpenAPI

OpenAPI 3.1 can document request shape, yet **cannot replace runtime DNS/egress policy**:

```yaml
type: object
required:
  - productId
  - sourceUrl
properties:
  productId:
    type: string
    minLength: 1
    maxLength: 64
  sourceUrl:
    type: string
    format: uri
    maxLength: 2048
    description: >
      Absolute HTTPS URL of an approved image source.
      Server checks scheme/host/port, redirects, and actual connection target.
      Userinfo, IP literals, and internal resources are rejected by this profile.
additionalProperties: false
```

`format: uri` helps tooling verify **URL syntax**, not which hostnames are trustworthy, how DNS might change, or where redirects lead. Never write a clean schema and then allow unrestricted `fetch(sourceUrl)` at runtime.

### 11.2. Errors Must Be Stable Without Leaking Internal Connectivity

| Condition | Usable HTTP Status in Example Contract | Application Error Code |
|---|---|---|
| Unparseable request JSON | `400 Bad Request` | `INVALID_REQUEST_JSON` |
| Malformed URL or unsupported scheme | `400` or `422` per convention | `INVALID_SOURCE_URL` |
| Syntactically valid URL outside allowed sources | `422 Unprocessable Content` or `403` by design | `SOURCE_NOT_ALLOWED` |
| Redirect leads to disallowed source | `422` or import error with same policy meaning | `SOURCE_NOT_ALLOWED` |
| Permitted source temporarily unreachable | `502 Bad Gateway` or appropriate code | `UPSTREAM_FETCH_FAILED` |
| Source fails to respond before timeout | `504 Gateway Timeout` or appropriate code | `SOURCE_TIMEOUT` |
| Downloaded file exceeds size limit | Appropriate application error; **`413` generally applies to request payloads sent to the server**, not as a mandatory default for oversized upstream responses | `SOURCE_FILE_TOO_LARGE` |
| Caller exceeds job quota | `429 Too Many Requests` | `IMPORT_RATE_LIMITED` |
| Job accepted for processing | `202 Accepted` | Not an error; returns job ID |

There is no **single standardized HTTP status** for every SSRF case. What matters is publishing consistent mappings that consumers can handle without inferring which internal hosts are alive.

### 11.3. Safe Problem Details Example

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7291

{
  "type": "https://api.catalog.example/problems/source-not-allowed",
  "title": "Unsupported import source",
  "status": 422,
  "code": "SOURCE_NOT_ALLOWED",
  "detail": "The URL does not satisfy the approved source policy."
}
```

This applies **Problem Details (RFC 9457)**. `code` is an API-defined extension, and `X-Request-Id` is a tracing convention. Never return:

```json
{
  "detail": "Connection to internal metadata address succeeded on port 80."
}
```

because it exposes network topology and lets callers probe targets. Internal logs may record **policy reasons and redacted traces** for authorized investigation.

### 11.4. Do Not Echo Full URLs in Error Bodies

URLs may contain tokens in query strings or personal information. Returning raw `sourceUrl` in error bodies, logs, or analytics spreads that data into other systems. Return **error codes, request IDs, and the offending field name**; if logging hosts, log only controlled canonical hosts under redaction policies.

### 11.5. Recovery and Retries

If the server returns `SOURCE_NOT_ALLOWED`, **retrying the same URL will not bypass policy** and should not be automated by clients. For `SOURCE_TIMEOUT` or `UPSTREAM_FETCH_FAILED`, bounded retries may be appropriate while accounting for:

- Source content changing between fetches.
- Whether an import job already succeeded before the response was lost.
- Idempotency/deduplication of asset storage by product and source.
- Quotas, backoff/jitter, overall timeout, and circuit breakers.
- URL policy **must be re-evaluated on every retry**.

A "retryable" error code never allows bypassing allowlists or retrying indefinitely.

## 12. Authorization, Tenancy, and Abuse Limits

### 12.1. Authorized Callers Can Still Trigger SSRF

The server must check that the principal holds `product-image.import` for the **verified `productId` and tenant**. Yet permission to import **does not grant permission to choose arbitrary outbound destinations**.

Model:

```text
allowImport =
    authenticatedPrincipal
    AND authorized(principal, "product-image.import", productId, tenant)
    AND validRequestSchema
    AND allowedSourcePolicy
    AND allowedEgressDestination
    AND withinResourceBudget
```

If one service serves multiple tenants, never allow tenant A to make workers use tenant B's credentials/proxies or read from tenant B's private storage.

### 12.2. Rate Limiting and Resource Fairness

Ingress rate limits only cap **job-creation requests**; workers can still expend heavy CPU/bandwidth on a single job. Implement:

- Job count and download-size quotas per caller/tenant.
- Concurrency caps on outbound connections.
- Total content-processing time/CPU budgets, not just HTTP handshake timeouts.
- Queue capacities, retry budgets, job TTLs, and dead-letter policies.
- Alerts when a caller repeatedly submits policy-rejected URLs.

Do not publish rigid immutable thresholds if operations may tune them dynamically; however, **ensure structured errors and consistent behavior** so consumers can adapt cleanly.

### 12.3. Access Control on Import Results

Downloaded images or extracted data must be stored and served strictly per tenant/product permissions. SSRF protection does not end at the network layer: if the API caches fetched responses and another tenant hits the wrong cache key, that causes an additional data leak. When caching, consider canonical URLs, tenant scoping, permissions, sensitive content, and retention limits.

## 13. Monitoring and Investigation Without Over-Collecting Secrets

### 13.1. Useful Events and Metrics

| Attribute | Example | Purpose |
|---|---|---|
| `requestId` / `jobId` | `req-7291`, `import-1042` | Correlate requests and jobs |
| `tenantId` / actor | `tenant-A`, `user-102` | Identify affected scope |
| `feature` | `product-image-import` | Distinguish SSRF surfaces |
| `policyOutcome` | `allowed`, `denied` | Measure safeguard effectiveness |
| `reasonCode` | `DESTINATION_BLOCKED`, `INVALID_SCHEME` | Analyze failures by cause |
| `destinationClass` | `approved-public`, `private`, `link-local` | Track trends without exposing sensitive destinations |
| `redirectCount` | `0`, `1`, `2` | Detect anomalous redirect behavior |
| `downloadBytes` / `elapsedMs` | Measured against limits | Alert on resource usage |
| `outcome` | `stored`, `rejected`, `failed` | Business reconciliation |

Never use **full URLs** containing queries, tokens, or private data as metric labels—that creates high cardinality and leaks secrets. You may log normalized hosts if permitted by policy, or log only hashes/managed source IDs. For blocked targets, do not turn events into a map of internal network topology.

### 13.2. Signals Worth Reviewing

- High rates of `SOURCE_NOT_ALLOWED` from the same caller/tenant.
- Repeated attempts shifting across `private`, `link-local`, or invalid schemes.
- Redirects pointing to hosts outside the source profile.
- Frequent timeouts, concurrent connections, or oversized files.
- Sudden destination IP changes for allowlisted sources.
- Workers attempting direct connections when policy mandates an egress proxy.
- Credential headers appearing in outbound telemetry or unintended logs.

These signals **do not automatically prove an attack**: partners can misconfigure URLs or old URLs may redirect after infrastructure migrations. Investigate in context without exposing detailed internal network information to callers.

## 14. Contract and Security Test Matrix

These tests run in an **authorized internal harness** using mock HTTP servers, mock DNS, or controlled egress sinks. The goal is verifying that **requests are blocked before connecting to forbidden targets**, never sending traffic to live metadata or third-party systems.

| ID | Scenario | Expected Verification |
|---|---|---|
| SSRF-01 | HTTPS URL matching approved origin/path, small valid image | Import succeeds; no inbound secret headers carried outbound. |
| SSRF-02 | URL missing scheme or relative URL | Validation fails; zero outbound requests made. |
| SSRF-03 | URL with off-profile scheme | Rejected before connecting. |
| SSRF-04 | URL containing userinfo | Rejected; credentials in URL never used. |
| SSRF-05 | URL specifying disallowed port | Rejected even if hostname matches. |
| SSRF-06 | URL using IP literal when profile requires hostname | Rejected. |
| SSRF-07 | Host contains partner substring without being an approved host | Does not pass allowlist. |
| SSRF-08 | Uppercase/IDN/percent-encoded hostname supported by parser | Normalized consistently or rejected if ambiguous; no dual interpretation. |
| SSRF-09 | URL with fragment or very long query | Handled per profile; query data omitted from error logs. |
| SSRF-10 | Mock DNS returns loopback address | Egress blocked even if host is in app allowlist. |
| SSRF-11 | Mock DNS returns private IPv4 | No connection to private target in public profile. |
| SSRF-12 | Mock DNS returns link-local or simulated metadata sink | No connection; no real credentials fetched. |
| SSRF-13 | Mock DNS returns IPv6 loopback/unique-local/link-local | Properly blocked on IPv6 paths. |
| SSRF-14 | DNS returns valid A record but forbidden AAAA | No fallback connection to forbidden IPv6. |
| SSRF-15 | DNS/address changes between validation and connect | No TOCTOU leading to forbidden connection. |
| SSRF-16 | Allowlisted host redirects to disallowed host | Redirect rejected before connecting onward. |
| SSRF-17 | Allowlisted host chains multiple redirects/hops | Hop and time limits enforced. |
| SSRF-18 | HTTPS redirects to HTTP | Rejected per profile. |
| SSRF-19 | Unintended environment proxy configured | Cannot bypass egress policy. |
| SSRF-20 | Invalid TLS certificate or hostname | Connection rejected; TLS verification never disabled. |
| SSRF-21 | Outbound HTTP client has default headers | Inbound `Authorization`, `Cookie`, or internal credentials not forwarded to unauthorized targets. |
| SSRF-22 | Response lacks `Content-Length` and streams endlessly | Streaming byte/deadline limits abort download. |
| SSRF-23 | Response claims image Content-Type with non-image body | Parser/validator rejects; not stored as valid asset. |
| SSRF-24 | Compressed content expands past limit | Processing stops at max decoded size without exhausting memory. |
| SSRF-25 | HTML/SVG/PDF contains secondary network references | Renderer/parser cannot connect outside policy. |
| SSRF-26 | Authenticated caller lacks import permission for product | Denied; fetch not enqueued. |
| SSRF-27 | Caller submits many parallel jobs exceeding quota | Quotas/worker budgets enforced; proper error codes returned. |
| SSRF-28 | Job retries after timeout while DNS/allowlist changed | Re-evaluates target and policy; no bypass. |
| SSRF-29 | API loses response after job enqueued | Idempotency/dedup prevents unintended duplicate jobs. |
| SSRF-30 | Egress proxy temporarily down | Worker fails closed instead of connecting directly. |
| SSRF-31 | Webhook callback changes DNS after registration | Invalid target still blocked when delivering events. |
| SSRF-32 | Endpoint rejects forbidden source | Does not disclose private IPs, internal ports, or service existence. |
| SSRF-33 | Blocked requests logged | Events carry reason codes without secret tokens or URL queries. |
| SSRF-34 | Tenant A creates job and tenant B tries to read result | Results never leak outside verified tenant. |
| SSRF-35 | Host uses multi-hop CNAME to forbidden target | Policy enforced on final connection target, not initial hostname alone. |

### 14.1. Given–When–Then Acceptance Criteria

```text
AC-SSRF-01: Block targets outside allowed networks
Given a test environment with mock DNS and a loopback HTTP sink
And   the import API allows only approved public HTTPS sources
When  a URL resolves to the loopback sink
Then  the job establishes no connection to the loopback sink
And   the API emits SOURCE_NOT_ALLOWED per contract
And   logs contain no credentials or sensitive network details

AC-SSRF-02: Redirects must be re-evaluated
Given a valid test HTTP source returning a redirect to a host outside the allowlist
When  the worker fetches the image from the initial URL
Then  the worker does not call the new target URL
And   the response carries a consistent policy error code

AC-SSRF-03: Never carry inbound credentials outbound
Given the caller uses Authorization: Bearer <inbound-token>
And   the importer fetches an approved URL at a public source
When  the server sends the outbound HTTP request
Then  the outbound request contains no inbound Authorization/Cookie
And   includes only allowlisted source headers

AC-SSRF-04: Enforce resource limits
Given a test source streaming a body beyond the byte limit
When  the worker receives the file
Then  the worker aborts the download per budget
And   does not save the asset as successful
And   the job reflects failure per contract
```

**Asserting HTTP `422` alone is insufficient.** You must prove via network sink/egress logs that **no connection reached a forbidden target**, no credentials were forwarded, and no secondary jobs caused unintended side effects.

## 15. Scenarios and Solutions

### Scenario A — Checking Only That URL Starts with HTTPS

A team writes `sourceUrl.startsWith("https://")` and calls `fetch`.

**Analysis:** HTTPS protects transport, not **authorized destinations**. An HTTPS URL can still target internal or untrusted hosts. Proper parsing, exact allowlists, DNS/IP policy, redirect control, TLS verification, and egress enforcement are required.

### Scenario B — Hostname Allowlist Exists Yet SSRF Still Occurs

The validator checks only `images.partner.example`; the HTTP client then resolves the host itself at connect time.

**Analysis:** A gap can open between check time and connection time. Enforce policies on the **actual address connected to**, governing A/AAAA records, proxies, and redirects; network policies should block private/link-local ranges even if app code fails.

### Scenario C — Approved Partner Returns HTTP Redirect

An allowlisted image host redirects to another hostname for CDN serving.

**Analysis:** A redirect target is not automatically trusted because the original host was trusted. If CDN usage is required, add the CDN origin to the approved policy and validate each hop; otherwise reject redirects. Never auto-follow without revalidation.

### Scenario D — App Only Returns "Image Import Succeeded"

The team believes hiding downloaded content removes SSRF risk.

**Analysis:** Blind SSRF can still make servers connect internally, trigger side effects, send credentials, or consume resources; success/failure differences can also leak information. Egress deny and source controls remain necessary.

### Scenario E — Relying on `Content-Length` to Avoid Large Files

Code checks only that `Content-Length` is under 8 MiB.

**Analysis:** The header may be missing or forged. Enforce limits on **streaming bytes**, total deadlines, decompression, and parser memory. Never persist files before validation passes.

### Scenario F — Webhook Callback Is a User-Entered URL

A partner adds a new webhook URL; the system POSTs order event payloads to it.

**Analysis:** This is an externally controlled outbound request. Require registration permissions, appropriate ownership verification, egress policies, redirect controls, header/event restrictions, signatures, and auditing. Never assume an address registered once stays safe forever.

### Scenario G — PDF Renderer Loads External Images

The API checks only the initial HTML URL, then generates a PDF with a headless browser.

**Analysis:** The HTML document can reference external resources. Restrict **all network subrequests** or run the renderer in a **networkless sandbox**; never inject internal cookies/tokens into rendered pages.

### Scenario H — Fetch Needs to Call a Service Inside the VPC

An internal integration workflow needs data from an approved private service.

**Analysis:** Do not turn on "allow all private IPs" on a public URL-import endpoint. Build a separate connector with **fixed targets, service identity, scopes, and network policies**, complete with authorization and auditing.

### Scenario I — Worker Bypasses Proxy on Network Error

The egress proxy fails, and the HTTP library falls back to direct Internet routing.

**Analysis:** This is **fail-open** behavior at the network boundary. Workers must reject/fail per policy rather than bypassing the proxy. Network configuration must block direct outbound paths outside scope.

### Scenario J — URL Carries Source Token in Query String

A partner sends an image URL with an access token in the query; ops logs the full URL into traces when fetching fails.

**Analysis:** Risk of leaking secrets into logs, metrics, and support tickets. Use dedicated source-access mechanisms or short-lived URLs if needed, and **redact sensitive queries**; never echo full failing URLs in Problem Details. Consider key rotation if tokens were logged.

## 16. Pre-Flight Checklist Before Letting an API Call External URLs

1. **Business need:** can arbitrary URLs be replaced by `providerId`, `assetId`, or a fixed-target connector?
2. **Input provenance:** do URLs originate from clients, partners, webhooks, databases, HTML/XML/PDF files, or secondary parsers? Are all treated as untrusted where appropriate?
3. **URL parser:** absolute HTTPS URLs only per profile, no userinfo, unusual ports, IP literals, or ambiguous formats?
4. **Allowlist:** matches system-managed exact hostnames/origins/paths rather than arbitrary substrings or wildcards?
5. **DNS/IP:** are IPv4, IPv6, CNAMEs, mapped addresses, DNS rebinding, and actual connected IPs controlled?
6. **Egress:** is there a default-deny gateway/firewall preventing bypass via environment proxies or direct sockets?
7. **Redirects:** auto-follow disabled or every hop revalidated for scheme/host/port/DNS with credential forwarding blocked?
8. **Metadata/secrets:** are link-local/control-plane ranges blocked and inbound bearer/cookie/API-key headers never forwarded?
9. **Download resources:** are connect/total timeouts, max bytes, decompression, MIME, parser sandboxes, and subrequests bounded?
10. **Authorization/quotas:** who may create imports or register webhooks, which tenant may read results, and are rate/concurrency budgets enforced?
11. **Background jobs:** are enqueues, retries, idempotency, and allowlist/DNS changes between runs re-checked?
12. **Errors:** are HTTP statuses and error codes stable without exposing internal addresses/ports or secret-bearing URLs?
13. **Observability:** do events/metrics track reason codes, anomalous egress alerts, and actor/tenant audits without logging secrets?
14. **Testing:** does a mock-network harness prove **zero connections** to forbidden private/link-local/redirect targets and zero header leaks?
15. **Contract changes:** are adding providers/hosts, changing redirect policies, MIME limits, or moving workers evaluated as both security and compatibility changes?

## Remember

**SSRF occurs when a less-trusted party controls a request sent by the server to another destination.** A syntactically valid URL sent over HTTPS by a logged-in user is **not automatically safe**. The goal is not merely string validation, but controlling the **actual connection destination, redirects, DNS, secondary subrequests, credentials, and resources consumed by workers**.

In integration API design, **minimize URL choice**, prefer managed sources/connectors, apply independent allowlists and network egress policies, block private/link-local/metadata ranges in public profiles, never forward secrets, and bound downloads and parsing. When testing, verify **zero prohibited connections** rather than checking error statuses alone. A clear contract paired with layered defenses keeps the API useful for external integrations without turning the server into a doorway to internal assets.
