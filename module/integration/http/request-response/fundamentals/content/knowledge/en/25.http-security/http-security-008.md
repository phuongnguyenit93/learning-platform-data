# SSRF: Control Boundaries When a Server Calls URLs from External Input

## 1. What Is SSRF and How Does It Directly Relate to HTTP Request-Response?

**Server-Side Request Forgery (SSRF)** is a vulnerability class where an external actor can cause **a server** to send requests to a destination that the system never intended to allow that actor to choose. The input is typically a URL, hostname, remote resource path, or parameter convertible into a connection target.

At the HTTP level, "server fetches data from a URL" looks like a normal HTTP client: parsing the URL, resolving DNS, opening a connection, sending method and headers, receiving status code, headers, and body, and possibly following redirects. The crucial security difference is that **the server has a different network position, identity, and access privileges than the user submitting the URL**. An endpoint reachable only from the server's internal network may be unreachable from the Internet.

For example, a preview-generating app receives JSON:

```http
POST /api/previews HTTP/1.1
Host: app.example.test
Content-Type: application/json

{"url":"https://images.example.test/photo/42.jpg"}
```

Upon receiving the request, the app may issue a second request:

```http
GET /photo/42.jpg HTTP/1.1
Host: images.example.test
Accept: image/*
```

These two requests have **two different senders**. The first comes from the browser to the application; the second is sent by **the application server**. If the second URL can be chosen freely, the application risks being turned into a proxy to services the browser is not allowed to access.

After this lesson, you should be able to:

- Identify untrusted data flows causing the backend to issue HTTP requests.
- Distinguish the initial input URL from **the actual IP address connected to** and new targets after redirects.
- Explain the impact of DNS, HTTP methods, 3xx statuses, headers, bodies, timeouts, and connections on SSRF.
- Design multi-layer controls: target identification, URL parsing, DNS/IP policy, connections, HTTP clients, and egress networking.
- Read log indicators and design safe SSRF tests in authorized environments.

## 2. Threat Model: Who Picks the Target, Who Actually Sends the Request?

General flow:

```text
User / external system
       │
       │ POST /preview { "url": "..." }
       ▼
Web application (holding private network access)
       │
       │ Parse URL → DNS → choose IP → connect → HTTP GET
       ▼
Actual target (public website, internal service,
               loopback, metadata service, ...)
       │
       │ HTTP response: status + headers + body
       ▼
App returns image, preview, error, or stores result
       │
       ▼
User / external system
```

To assess a flow, ask:

1. **Who controls the target information?** Does the user pick the entire URL, hostname, path, port, or only an ID from a server-managed list?
2. **Where can the backend connect?** Public Internet, internal subnets, loopback, admin endpoints, cloud metadata services, DNS, or proxies?
3. **Under what privileges does the request run?** Does it automatically attach cookies, Authorization, service tokens, mTLS certificates, or cloud identities?
4. **Where does the response go?** Returned verbatim to the user, only image/metadata extracted, cached, or observable only via timing?
5. **Does the HTTP client automatically handle redirects or proxies?** The final target may be far removed from the initial URL.

SSRF does not require the user to see response contents. If no response is returned yet the request is still dispatched, it may be **blind SSRF**; impact depends on network behavior and the target service.

### Features Commonly Requiring Review

| Feature | Data Influencing Target | Why Risky |
| --- | --- | --- |
| URL preview, link unfurling | User-pasted URL | Server fetches HTML, favicons, Open Graph metadata. |
| Fetching images/PDFs/CSVs from URLs | Entered link or links inside documents | Backend downloads resources and may follow secondary links. |
| Webhooks and callbacks | Event delivery URL | System sends requests to addresses registered by partners. |
| Feed readers, importers | Feed URL, item URLs | Remote content may contain additional URLs to fetch. |
| HTML-to-PDF rendering or website screenshots | Rendered HTML/CSS/URLs | Renderers may load stylesheets, fonts, images, or nested URLs. |
| Proxies, gateways, URL health checkers | Input host/URL | Server may forward requests outside intended scope. |

Check **indirect URLs** too: valid HTML may embed images and CSS pointing elsewhere; public JSON may contain URLs fetched next.

## 3. Distinguishing URL Data from Network Access Rights

A URL describes a resource, not authorization to access it. Example:

```text
https://media.example.test:443/previews/42.png?size=small#top
└scheme┘ └─────host──────┘port└────path────┘└─query┘└fragment┘
```

- **Scheme** specifies the protocol, typically restricted to `http` and `https`; never let libraries accept `file`, `gopher`, `ftp`, `data`, or exotic schemes if the feature only needs HTTP.
- **Host** is the logical name for DNS resolution or an IP literal; a benign-looking name says nothing about the final socket address.
- **Port** is the connection port; out-of-scope admin or service ports must be blocked even when the host looks familiar.
- **Path and query** are HTTP data sent to the origin; they can carry tokens or drive endpoint behavior, so they also need business policies.
- **Fragment** (after `#`) is not sent in the HTTP request-target to the origin; it is not a server-side control or validation mechanism.
- **Userinfo**, if present in URLs, can mislead human readers inspecting addresses. Services needing only public URLs should generally strip or reject URLs with userinfo.

In HTTP/1.1, applications send request-targets as path and query alongside a `Host` header. In HTTP/2 and HTTP/3, authority is normally expressed via the `:authority` pseudo-header. Across all versions, **the actual address TCP/QUIC connects to** is distinct from the displayed hostname string.

A common control flaw is substring-matching **the entire URL** to conclude the host is allowed. Parse the URL with a consistent library, extract **the normalized host component**, and then apply policy. Account for case sensitivity, trailing dots on domains, internationalized domain names (IDN/Punycode), bracketed IPv6 addresses, percent-encoded characters, and alternative IP notations.

## 4. First Control Boundary: Selecting Targets by Business Logic

The strongest defense starts with asking: **does this feature really need to accept an arbitrary URL?**

### Pattern A — Selecting a Server-Managed ID

Suppose an image service only needs partner logos. Instead of having clients pass arbitrary URLs:

```json
{"partnerId":"partner-17"}
```

The backend looks up a server-side config table:

```text
partner-17 → https://assets.partner.example.test/logo.png
```

The client selects **the business object**, while hostname, scheme, port, and path live in managed configuration. This drastically shrinks the SSRF surface.

### Pattern B — Controlled Destination Allowlist

If URLs must be accepted, configure allowed hostnames or origins. For hosts, match exact names or suffixes **strictly along DNS label boundaries**. Permitting `cdn.example.test` and approved subdomains does not mean accepting any string containing `example.test`.

For webhooks delivering to many customers, a static allowlist may be impractical. Combine scheme/port policies, destination IP checks, DNS/connect-address verification, redirect restrictions, egress filtering, quotas, and registered-endpoint governance.

**Note:** an allowlist supplied by the user inside the same request creates no trust boundary. Users must not alter policy to bless the target they just entered.

### Pattern C — When Flexible Public URLs Are Required

For example, a preview service fetching images from arbitrary public websites. There is no closed hostname list; you must apply all remaining control layers and recognize that "public Internet only" is not completely equivalent to "only safe resources." Public services can still exhibit side effects or proxy onward.

## 5. Second Boundary: DNS and the Actual IP Address Called

After parsing the URL, the client must determine which address the host points to. This can involve multiple `A`/`AAAA` records, `CNAME` aliases, DNS caches, internal resolvers, proxies, or time-varying results.

An external domain can resolve to an **unauthorized address**. Therefore:

- Never assume a public-looking domain implies a public destination IP.
- Evaluate **all** A/AAAA addresses returned by the resolver, rather than checking only the first address.
- Apply policies to both IPv4 and IPv6, as well as special IP representations.
- Validate **the destination address of the established connection**; do not merely validate DNS once and let the HTTP client re-resolve later.
- If using an outbound proxy, enforcement must occur **where the target is actually chosen/connected**, since the backend may only see the proxy's IP.

### Target Ranges Typically Blocked in Public-Internet-Only Services

| Address Type | Example or Illustrative Range | Risk |
| --- | --- | --- |
| Loopback | `127.0.0.0/8`, `::1/128` | Services listening solely on the host itself. |
| IPv4 private | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Admin APIs, databases, or internal network services. |
| Link-local | `169.254.0.0/16`, `fe80::/10` | Link-local traffic; several platforms host metadata endpoints here. |
| IPv6 Unique Local | `fc00::/7` | Private networks in IPv6 environments. |
| Multicast, unspecified, broadcast, reserved | e.g., `0.0.0.0`, `::`, and special-purpose ranges | Not valid public Internet targets for this feature. |
| IPv4-mapped IPv6 or alternate notations | IPv4 addresses mapped into IPv6 format | Classify by underlying target address to avoid bypassing IPv4 rules. |

This table lists **representative groups**, not an exhaustive list to copy blindly to production. Use accurate, up-to-date IP classification per IANA Special-Purpose Address Registries, layered with rules specific to your VPCs, VPNs, NATs, peering, and organizational endpoints. Even a **global/unicast** IP does not automatically prove that service is authorized by business logic.

### DNS Rebinding and Time of Check

Suppose the system validates DNS when receiving the URL and sees an allowed IP, yet when the HTTP client opens a socket it queries DNS again and gets an internal IP. The initial check has lost validity for the real connection.

```text
T0: validate URL → DNS(host) = IP_A (allowed)
T1: HTTP client runs DNS(host) = IP_B (disallowed)
T2: opens socket to IP_B
```

This is a **time-of-check/time-of-use (TOCTOU)** issue; DNS rebinding is one technique capable of changing addresses between resolutions. Proper control couples resolution, IP selection, and connection together or verifies the actual peer IP at egress, backed by network-layer blocking.

Never resolve an IP in app code to validate it and then pass the hostname string back into an HTTP client without controlling which IP the client picks. Nor can DNS TTL length alone solve the entire problem.

## 6. Third Boundary: HTTP Redirects Can Change the Target

HTTP `3xx` responses typically carry a `Location` header. HTTP clients can follow the new URL automatically. Thus checking only the input URL is incomplete:

```text
User-supplied URL
  │  GET /old
  ▼
Allowed target A
  │  HTTP/1.1 302 Found
  │  Location: https://another.example.test/new
  ▼
New target B — must be validated as a brand-new destination
```

Target B can change hostname, scheme, port, IP address, and trust domain. If B redirects again, every hop must be re-evaluated.

Common status codes:

| Status | Meaning in Redirect Handling | SSRF Point to Remember |
| --- | --- | --- |
| `301 Moved Permanently` | Resource moved permanently; clients may convert POST to GET per compatibility rules. | New URL must be re-validated. |
| `302 Found` | Temporary redirect; some clients convert POST to GET. | Do not guess next-hop method without knowing the exact client. |
| `303 See Other` | Points to another resource; typically fetches target via GET/HEAD. | Re-validate URL and outgoing headers. |
| `307 Temporary Redirect` | Temporary redirect preserving method and body when auto-followed. | Can retransmit sensitive bodies if misconfigured. |
| `308 Permanent Redirect` | Permanent redirect preserving method and body. | Control both destination and forwarded data. |

Safe policy typically **disables auto-following redirects** if the feature doesn't require them. If redirects are required, implement manual handling with a hop cap, re-validating scheme/host/port/DNS/IP/connection **at every hop**, disallowing HTTPS→HTTP downgrades unless strictly warranted, and never forwarding cookies, tokens, `Authorization`, or sensitive headers across origins.

`Location` headers can be relative URLs. Resolve them against the current URL using the same URL library; never use ad-hoc string concatenation.

## 7. Fourth Boundary: The HTTP Client and Server Privileges

When the backend opens a connection to a target, several HTTP details can heighten SSRF impact:

- **Method:** GET typically fetches resources, yet internal endpoints may still trigger side effects; never assume GET is harmless by default. POST/PUT/DELETE can mutate state if the app forwards client-supplied methods.
- **Headers:** Never forward inbound `Cookie`, `Authorization`, API keys, internal tokens, or identity headers into unintended outbound requests. `Host`/`:authority`, SNI, and TLS certificate validation must match the approved target.
- **Body:** Backend-sent requests might carry user data, app-transformed data, or accidentally attached secrets. Bound size and data scope.
- **Response:** Status `200` does not prove a target is safe; `401`/`403` can still disclose service existence. Response bodies, headers, and timing can leak data if returned verbatim to callers.
- **`Content-Type`:** Checking `Content-Type: image/png` is insufficient; the remote side controls that header. When images are expected, verify actual content, limit size, and decode via safe libraries.
- **Timeouts and connection pools:** Slow connections, endless streams, huge bodies, or redirect loops can exhaust resources. Bound DNS/connect/read/overall timeouts, redirects, response sizes, and protect connection pools.
- **Proxies:** HTTP proxies or environment configs may perform DNS and TCP connects on the app's behalf. If validation and connection occur in different places, adjust enforcement architecture accordingly.
- **Caching:** Never cache responses fetched from arbitrary targets under keys missing URL/user context; avoid turning caches into distribution channels for misappropriated sensitive data.

### Common Misconception: Status Codes Are Not Target Policy

A `302`, `403`, or `500` reflects **the target server's reply**. It does not certify the target was authorized to be called. SSRF policy must decide **before opening connections** and remain active across target hops.

## 8. Common SSRF Forms and Limits of Evidence

**Direct (non-blind) SSRF:** Backend fetches a caller-influenced resource and returns the body or processed output to the caller. Choosing a disallowed target can expose data.

**Blind SSRF:** Backend calls the target without returning the body; indicators may be observable callbacks in authorized test environments, timing differences, errors, or server logs.

**SSRF via nested resources:** Initial URL is valid, yet returned HTML/CSS/JSON/PDF triggers the renderer or importer to fetch further URLs. Controls must apply to *every generated request*, not only the first.

**SSRF via redirect:** A validated destination returns `Location` pointing to a forbidden target; the HTTP client auto-follows if unhardened.

**SSRF via URL parser differential:** Two components interpret host or authority differently due to URL syntax, encoding, or normalization. One layer permits based on the string it sees, while another connects to a different host.

**SSRF via DNS/network routing:** Host resolves to a public IP during validation yet connects to a private IP, or traffic traverses proxies/NATs/VPCs to out-of-scope resources.

Separate **exploitable conditions** from **proof of exploitation**. An accepted URL alone does not prove the backend connected. Nor does an unusual status code prove data or responses leaked.

## 9. Potential Impacts

| Impact Group | General Mechanism | Dependent Conditions |
| --- | --- | --- |
| Internal service access | Backend connects to unexposed APIs, dashboards, or services | Network reachability, existing endpoint, missing target controls. |
| Metadata or identity leaks | Backend accesses runtime environment resources | Platform metadata mechanisms, permissions, and protections. |
| Side effects on other services | Backend sends requests to mutating/triggering endpoints | Method, headers, auth, and target endpoint. |
| Resource scanning via side channels | Distinguishing timeouts, connection errors, statuses, or response sizes | Observability exposed by app; network behavior. |
| Response leaks to users or caches | App returns/stores responses from disallowed sources | Body handling, caching policies, authz, and logging. |
| Resource exhaustion | Fetching giant payloads, slow servers, or deep redirect chains | Timeouts, quotas, rate limits, body limits, connection pools. |

SSRF can be critical when backends hold broad privileges or sit in resource-rich networks. However, **not every SSRF exposes secrets**; impact must be assessed from architecture, permissions, reachable targets, and actual response handling.

## 10. Designing Multi-Layer Controls

For an external URL to become a valid request, every layer must answer a clear question:

| Layer | Question to Control | Measures |
| --- | --- | --- |
| Business | Is the user allowed to pick this target? | Prefer server-configured IDs, target registries, system-managed allowlists. |
| URL parser | What exact scheme, host, port, and userinfo are these? | One standard parser; reject ambiguous/malformed input; canonicalize before policy checks. |
| DNS/IP | Which addresses may this host resolve to? | Check all A/AAAA, classify special-purpose IPs, control DNS and organizational endpoints. |
| Connection | Which IP and port does the socket/proxy actually hit? | Bind IP selection to connect, verify peer, default-deny egress proxy/firewall. |
| Redirect | Is the new target still valid? | Disable auto-redirects or re-evaluate entire policy at each hop. |
| HTTP request | Which method, headers, body, and secrets will backend send? | Business-fixed methods, strip caller credentials/tokens, verify TLS per host. |
| HTTP response | How are body, status, and headers handled? | Bound bytes/time, validate content, avoid reflecting raw unnecessary data. |
| Operations | Are policy denials/bypasses observable? | Logs with correlation, normalized target, and denial reason; periodic testing. |

### The Network Egress Layer Has an Independent Role

Application URL filters can have bugs or be bypassed on another code path. Network policies, firewalls, and egress proxies must block access to private ranges or disallowed targets **from the URL-fetching workload itself**. Where possible, isolate fetch services with allowlisted destinations/ports, minimal credentials, and no network path to internal control planes.

For cloud-hosted services, apply provider-specific metadata protections, least-privilege IAM roles, network controls, and admin endpoint protections. Never treat "app-level URL filtering" as the sole layer of defense.

### Principles When Using Proxies

If the backend connects through a proxy that can reach anywhere, blocking private IPs on the backend host isn't enough. The proxy must **enforce the same policy against the final target**. Clearly assign which component owns DNS, IP selection, and deny logging.

## 11. Pseudocode: Controlled Processing of Input URLs

The following illustrates architectural flow, **not a complete production HTTP client**. IP/connection checks must be built using appropriate libraries and egress infrastructure:

```text
function fetch_preview(untrusted_url, caller):
    assert caller_may_use_preview()

    current_url = parse_uri_strictly(untrusted_url)
    hops = 0

    while true:
        if hops > MAX_REDIRECTS:
            reject("redirect limit exceeded")

        target = normalize_and_validate_target(current_url)
        # validate target.scheme in {https} (or allow http only if needed)
        # reject userinfo, invalid authority, unsupported port, etc.
        # match host/origin against server-owned business policy

        candidates = resolver.resolve_all_A_and_AAAA(target.host)
        if candidates is empty:
            reject("unresolvable target")
        if any candidate violates destination policy:
            reject("disallowed destination")

        # Network layer must also enforce destination policy.
        # Connect to a chosen permitted IP without silently resolving
        # the hostname again to a different IP.
        connection = approved_connector.connect(
            selected_ip_from=candidates,
            port=target.port,
            tls_name=target.host,
            enforce_peer_ip_policy=true
        )
        verify_tls_certificate_for(target.host, connection)

        response = http_request(
            connection=connection,
            method=GET,
            path_and_query=target.path_and_query,
            host_or_authority=target.host,
            allowed_headers={Accept: "image/*"},
            no_credentials_from_caller=true,
            redirect_mode=MANUAL,
            total_deadline=REQUEST_DEADLINE,
            max_response_bytes=MAX_BYTES
        )

        if response.status is redirect:
            next_url = resolve_location_against(
                current_url, response.headers["Location"])
            close_or_release_connection_safely(connection)
            current_url = next_url
            hops = hops + 1
            continue

        require_expected_response_type_and_size(response)
        return safely_processed_preview(response.body)
```

**Key points when applying this:**

- Validating the initial URL **is insufficient**; the loop must revalidate after `Location`.
- The IP and port passed to `connect` must belong to the validated set; if the HTTP client resolves DNS a second time, verify actual connected sockets or block at egress.
- TLS certificates must be verified against the permitted hostname, not arbitrarily replaced by an IP literal. Never disable TLS verification just to connect by IP.
- The pseudocode rejects if **any** returned address is invalid: a simple fail-closed policy. Systems may adopt another policy, yet must ensure every *potentially reachable* address satisfies constraints.
- Real code must manage pools, response streaming, DNS timeouts, HTTP/2 connection reuse, proxy behavior, and safe connection closing/releasing.
- Where redirects aren't needed, drop the loop entirely and set redirect mode to `NEVER`, which is simpler.

## 12. Observability and HTTP Error Handling

Suppose a client enters an out-of-policy URL. The backend should reject **before sending outbound requests**. Return `400 Bad Request` for malformed URLs, `403 Forbidden` when disallowed by policy, or `422 Unprocessable Content` when syntactically valid yet violating business rules. Exact status choices follow API design; **never use status codes to disclose internal IPs, network topology, or secrets**.

If a permitted URL fails upstream, return `502 Bad Gateway` or `504 Gateway Timeout` depending on cause and gateway role. Distinguish DNS, TLS, connect, response parse, byte limit, and timeout errors in **internal logs**; do not necessarily return those verbatim details to callers.

A *simulated* observation log:

```text
trace=preview-8 caller=tenant-21 url_scheme=https
target_host=images.example.test target_port=443
dns_candidates=[public-ip-1] connected_peer=public-ip-1
redirect_hops=0 outbound_method=GET upstream_status=200
bytes_read=16384 decision=ALLOW duration_ms=83

trace=preview-9 caller=tenant-21 url_scheme=https
target_host=internal-target.invalid target_port=443
dns_candidates=[private-ip-1] decision=DENY_PRIVATE_ADDRESS
outbound_connect_attempted=false
```

In real systems, log connection identifiers and IPs sanitized per log policy. Never log raw URLs containing query tokens, userinfo, `Authorization` headers, cookies, or sensitive bodies. Useful metrics include: denials by reason, timeouts, redirect limit breaches, upstream error rates, downloaded byte volumes, and connection failures.

**SSRF investigations must correlate two requests:** the inbound fetch request and the server-generated outbound request. Looking only at inbound access logs misses DNS decisions, connected IPs, redirects, and origin statuses.

## 13. Testing in an Isolated, Authorized Environment

Build a test harness with a simulated public HTTP server, simulated redirect server, and services reachable only on a lab network. Hostnames under `.test` and `.invalid` are illustrative; configure lab resolvers to return controlled addresses. Never use unauthorized external systems as test targets.

| Test Case | Input or Scenario | Expected Outcome |
| --- | --- | --- |
| Valid URL | HTTPS to allowlisted origin and permitted IP | Fetch succeeds; response size bounded. |
| Unsupported scheme | Non-HTTP(S) URL scheme | Rejected before connecting. |
| URL with userinfo or malformed authority | Input parser receives unsupported syntax | Rejected consistently. |
| Host resembling allowlist without matching DNS label | Host string embeds allowed domain in invalid position | Rejected via parsed host. |
| Loopback/private/link-local IP | Target points to disallowed network range | Rejected before connect, including IPv6. |
| Mixed DNS records | Hostname returns both valid and forbidden A/AAAA | Never connects to forbidden IP; fail-closed policy may reject entire hostname. |
| DNS change after check | Resolver returns different IP before connect | Connects only to verified IP, or egress blocks new IP. |
| Redirect to forbidden target | Allowed origin returns 302 with out-of-policy Location | Does not auto-follow to forbidden target. |
| Multi-hop or circular redirect | Redirect loop in lab | Stops at hop limit; releases connections. |
| Large/slow resource | Simulated server streams body over quota or stalls | Cancels on byte/timeout limit; frees resources. |
| Cross-origin header forwarding | Redirect from origin A to origin B | Does not forward internal Authorization/cookies to B. |
| Nested URLs in HTML/PDF | Renderer generates sub-requests for CSS/images | Same egress policy enforced on all secondary resources. |
| Outbound proxy | Client sends via lab proxy | Proxy still validates final target and blocks forbidden targets. |
| HTTPS with pinned domain and IP | Connects to allowed IP of approved host | SNI/certificate still verified against hostname. |

During tests, capture simultaneously: parsed URL, observed DNS results, actual connected IP, `Host`/`:authority`, TLS SNI, redirect count, upstream status, and egress decision. **A unit test checking only the URL validation function does not prove safety** if the real HTTP client or proxy can still pick another destination.

For automated testing, useful *properties* include:

1. Every outbound connection has proof of policy approval **at connection time**.
2. Each redirect triggers a fresh allow/deny evaluation.
3. No request from an arbitrary URL-fetch flow carries secrets or credentials beyond those configured for that specific target.
4. Malformed or ambiguous URLs are rejected consistently across all HTTP client call paths.
5. On error, all connections, streams, and byte buffers are released within resource limits.

## 14. Distinguishing SSRF from Similar-Sounding Vulnerabilities

| Issue | Actor Issuing the Risky Request | Key Point |
| --- | --- | --- |
| **SSRF** | **Server** sends request to controlled or disallowed target | Boundary between external input and backend network privileges. |
| **CSRF** | Logged-in user's **browser** sends unintended request | Abusing browser sessions and privileges against an app. |
| **Open redirect** | App returns Location sending browser/client elsewhere | Unintended navigation risk; can combine with SSRF if backend auto-follows redirects. |
| **HTTP request smuggling** | Multi-tier HTTP parsers disagree on message boundaries | Inconsistent HTTP framing, independent of outbound URL selection. |
| **Command injection** | Input alters OS commands executed | Shell/command parsing, not inherent to HTTP URL fetching. |

A system can suffer multiple flaws simultaneously. For instance, auto-following open redirects can bypass an SSRF filter checking only the first URL. Still, **diagnose the exact broken boundary** to fix the root cause.

## 15. Case Study Exercises

### Case 1 — Valid-Looking URL Whose DNS Points to Private Network

An image service enforces `https` and checks that the hostname looks like a public domain. It then passes the raw hostname to an HTTP client. DNS returns an IP inside the app's subnet.

**Question:** Is checking "URL starts with HTTPS" enough?

**Analysis:** No. HTTPS ensures protocol layer and TLS authentication when properly deployed; it does not prove the target IP is authorized. Evaluate DNS/IPs, control connect addresses, and enforce egress policies.

### Case 2 — Validates Input URL Yet Auto-Follows Redirects

Backend allows only `media.example.test`. That server returns `302 Found` to another host and the HTTP client auto-follows it.

**Question:** Which check is missing?

**Analysis:** Missing re-evaluation at each redirect target. Disable redirects if unneeded; if needed, parse and validate the new URL, DNS/IP, port, connection, and headers before each hop.

### Case 3 — Blocked Private IPs in App Code Yet Uses a Proxy

The app checks DNS and IP before calling the HTTP client. The HTTP client sends traffic through an outbound proxy, which resolves DNS and connects using the supplied hostname.

**Question:** Why is the app-level check insufficient?

**Analysis:** The proxy chooses the actual connection IP. Enforce target policies at the proxy/egress layer and align policies with the app. DNS results seen by the app don't guarantee the proxy uses the same IP.

### Case 4 — Is Using GET Completely Safe?

A preview service sends only GET requests and never echoes response bodies. Developers conclude SSRF is impossible.

**Question:** Is that conclusion right?

**Analysis:** No. GET is still a server-originated request; internal services can leak existence via status/timing or expose state-changing GET endpoints. Suppressing bodies mitigates direct response leaks, not SSRF or blind SSRF.

### Case 5 — Initial URL Is a Public HTML Page

A renderer validates only the initial page URL, then fetches every image, font, and stylesheet referenced by that page.

**Question:** Which requests need control?

**Analysis:** Every request generated by the renderer, including embedded resources and their redirects. Enforce policy on the shared fetch/egress layer; validating only the initial URL is insufficient.

## 16. Design and Operations Checklist

When reviewing any feature calling external URLs, check step by step:

1. Can free-form URLs be replaced by server-configured IDs/targets?
2. If accepting URLs, does the parser clearly extract scheme, host, port, and userinfo while rejecting ambiguous syntax?
3. Are hosts compared against allowlists using **parsed hostname components**, never raw full-URL substrings?
4. Are all DNS candidates and connected IPs governed, covering IPv4, IPv6, and special-purpose ranges?
5. If DNS changes, proxies are used, or connection pools reuse sockets, does policy still hold at the **actual** target?
6. Are redirects disabled or re-validated across every hop and associated header?
7. Are credentials, cookies, methods, bodies, timeouts, byte limits, and content formats governed per business needs?
8. Does workload egress block disallowed targets even if app code fails?
9. Do logs correlate inbound requests with each outbound request and allow/deny reason without leaking secrets?
10. Do tests cover DNS changes, nested URLs, redirects, IPv6, proxies, and resource-exhaustion errors?

## 17. Summary and Normative References

SSRF emerges when **a backend's request-issuing privileges** are steered by **untrusted destination data**. Across the HTTP request-response journey, control goes beyond parsing a valid URL: track the parsed hostname, all DNS results, actual connected IP, port, redirects, methods, headers, responses, and network rights. The sturdiest design narrows target choices by business logic, enforces policy at connection time, locks down egress, and tests the full flow.

Further reading:

- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): architectural SSRF controls and destination policies.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI components and relative URI resolution.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, status codes, redirects, headers, and HTTP semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP message representation and transport across versions.
- [IANA — IPv4 Special-Purpose Address Registry](https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml) and [IPv6 Special-Purpose Address Registry](https://www.iana.org/assignments/iana-ipv6-special-registry/iana-ipv6-special-registry.xhtml): baseline address classifications by purpose; must combine with deployment-specific network policies.
