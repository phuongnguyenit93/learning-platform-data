# HTTP Request Smuggling and Aligning Parsing Between Proxies and Tomcat

**HTTP request smuggling** is a class of vulnerabilities that arises when two consecutive components along the request path — typically a **front-end reverse proxy/load balancer** and **Apache Tomcat behind it** — interpret HTTP message boundaries **differently**. One component treats certain bytes as belonging to the current request, whereas another component may treat part of those bytes as the start of the next request. When backend connections are kept open and reused, such disagreement can cause distinct requests to become spliced or misrouted.

The core issue does not lie in a Servlet mishandling parameters, but in **HTTP message framing** between parsers. It must be addressed at every HTTP receiving and forwarding point: CDN, WAF, reverse proxy, gateway, service mesh, and Tomcat's HTTP Connector. A `Filter` running after Tomcat has finished parsing a request cannot reliably fix byte-boundary disagreements at the protocol layer.

This lesson covers the root causes, common mismatch patterns, the HTTP/1.1–HTTP/2 relationship, hardening layers, observability, and safe defensive testing in authorized environments. Never send intentionally malformed HTTP messages to production systems or systems you are not authorized to test.

## 1. Visualizing the architecture and trust boundaries

A typical Tomcat deployment:

```mermaid
flowchart LR
    C[Browser / HTTP client] -->|HTTPS| P[CDN / WAF / Reverse proxy]
    P -->|HTTP/1.1 or HTTPS| T[Tomcat Connector]
    T --> V[Valve / Catalina]
    V --> F[Servlet Filter chain]
    F --> A[Servlet / WAR Application]
```

At every hop, the receiving component must determine **whether the message has ended**, parse headers according to specification, and forward the request unambiguously. If both the proxy and Tomcat agree on a single boundary for an HTTP request, user A's request data cannot unexpectedly bleed into user B's request simply from parser disagreement.

When two tiers disagree, especially when the proxy uses **connection pooling/keep-alive** toward Tomcat, leftover data can remain on the backend socket and alter how the downstream component reads the next request.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Front-end proxy
    participant T as Tomcat
    participant A as App
    C->>P: Ambiguous HTTP message boundaries
    Note over P: Parser P determines end point A
    P->>T: Forwards bytes/body per P's interpretation
    Note over T: Parser T determines end point B
    Note over P,T: If A differs from B: desynchronization
    T->>A: Request as recognized by Tomcat
    A-->>T: Response
```

This is a **mechanism diagram**, not an exploitation example. Actual behavior depends on the parsers, connection state, timeouts, buffering, intermediate hops, and active mitigations.

## 2. Distinguishing HTTP message framing from application parsing

**Message framing** answers the question: "At which byte does an HTTP request end?" For instance, HTTP/1.1 generally determines body length from headers and transfer coding rules. Parsers must delimit the request line, header section, body, and the point where reading the next request on the connection is permitted.

**Application parsing** is how the application interprets the payload inside an already-framed request, such as JSON, form fields, multipart files, cookies, or path parameters.

| Layer | Processing component | Example work |
|---|---|---|
| Network/TLS | LB, proxy, or Tomcat HTTPS Connector | Accept socket, TLS handshake, read bytes |
| HTTP framing | Proxy HTTP parser and Tomcat Connector | Determine start line, headers, body, and message length |
| HTTP routing | Proxy/Catalina | Select Host, Context, Servlet mapping |
| Servlet API | Tomcat | Construct `HttpServletRequest`, `HttpServletResponse` |
| Application | Filter, Servlet, framework | Authentication, validation, JSON parsing, business logic |

A Servlet Filter can inspect `Content-Type` or the size of the body already provided by Tomcat, yet normally **no longer sees raw byte framing as observed by the proxy**. Therefore, do not rely on a Filter to fix inconsistencies between `Transfer-Encoding` and `Content-Length` upstream of the Container.

## 3. How does HTTP/1.1 determine where a body ends?

In HTTP/1.1, key valid framing rules include:

- A request with a valid `Content-Length` and no transfer coding has a body sized by the corresponding octet count.
- With a valid `Transfer-Encoding` ending in `chunked` as the final transfer coding, the body is delimited by chunk framing; the parser must consume the entire message before reading the next request.
- A request without a body under framing rules may end immediately after the header section.
- Conflicting, malformed, unusually duplicated, or indeterminate lengths must be handled per the HTTP specification and a policy of **early rejection** at the trust boundary.

Example of a **completely normal request** with an unambiguous body:

```http
POST /api/orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json
Content-Length: 13

{"item":"A1"}
```

`Content-Length` counts **octets**, not Java Unicode characters. With UTF-8, a non-ASCII character may take multiple bytes. Never let a proxy infer byte length from character counts after decoding content.

With chunked encoding, the message carries self-describing length chunks and a terminating marker. If proxy and backend do not enforce the same validity rules, keep-alive connections risk boundary drift.

## 4. When can two layers disagree in parsing?

Input patterns to examine in defensive design:

| Scenario | Discrepancy risk |
|---|---|
| `Content-Length` and `Transfer-Encoding` both present in conflict | One tier prioritizes/strips a different header than the other |
| Multiple inconsistent `Content-Length` headers | Parsers may pick different values or reject differently |
| Malformed or non-standard `Transfer-Encoding` | Proxy and backend may recognize transfer coding differently |
| Non-standard whitespace, header syntax, or line endings | One tier normalizes while the other rejects or parses differently |
| Oversized headers or inconsistent truncation | Request deemed valid by proxy may be parsed differently by backend |
| Early response before request body is fully consumed | Backend connection drain/close state must stay consistent |
| Downgrade from HTTP/2 or HTTP/3 to HTTP/1.1 | Gateway must synthesize valid HTTP/1.1 framing from original stream framing |

Not every malformed request is exploitable. A sound defensive setup **rejects ambiguous messages** before forwarding them into a backend connection pool.

A signal worth investigating is when the proxy logs one request while the backend records a different request count, path, status, or processing sequence than expected.

## 5. `Content-Length` and `Transfer-Encoding`: the classic source of disagreement

`Content-Length` indicates body byte count under appropriate framing rules. `Transfer-Encoding` indicates body transfer coding in HTTP/1.1; when the final coding is `chunked`, length is determined by chunk framing rather than simply relying on `Content-Length`.

When a single HTTP/1.1 message declares both in a conflicting way, that is untrustworthy and can relate to request smuggling. The HTTP specification defines rules for handling such cases, yet **defensive edge policies should prioritize rejecting ambiguity** rather than trying to "guess client intent."

Two labels common in research are:

- **CL.TE:** the front-end parser determines the message boundary from `Content-Length` while the backend parser uses `Transfer-Encoding`.
- **TE.CL:** the front-end parser uses `Transfer-Encoding` while the backend parser uses `Content-Length`.

These labels describe **parser discrepancies**; they do not mean every Tomcat version is vulnerable in a fixed way. Real outcomes depend on software versions, header acceptance policies, proxy normalization, timeouts, and connection reuse mechanics.

**Operational principle:** do not try to fix CL/TE discrepancies by tuning `maxPostSize` or adding field checks inside a Servlet; fix them at the parsers/edge and deploy patched implementations.

## 6. Duplicate headers, whitespace, and normalization

Some headers may appear multiple times under HTTP rules, yet **not every header is eligible for value merging**. `Content-Length` is a special message-framing field. Conflicting values must be handled strictly, never by arbitrarily choosing the "first value" or "last value" and continuing.

Controls to enforce:

1. Header names are matched case-insensitively per HTTP.
2. Invalid characters, spaces, tabs, and line endings in headers should not be "helpfully fixed" inconsistently between proxy and Tomcat.
3. Reject malformed, negative, out-of-range length fields or lengths conflicting with actual framing.
4. Never merge `Transfer-Encoding` or `Content-Length` like ordinary application headers.
5. Never forward an ambiguous request to the backend hoping the backend will sort it out.
6. If a gateway normalizes requests, **reconstruct** a valid downstream message with coherent framing; never preserve conflicting length metadata simultaneously.

Be careful with proxy-inserted headers as well. For instance, `Connection` and its list of hop-by-hop headers carry specific HTTP/1.1 semantics; end-to-end and hop-by-hop headers must never be conflated across tiers.

## 7. HTTP/2 does not use HTTP/1.1 framing

HTTP/2 divides requests into **frames over streams**. Message boundaries do not rely on scanning `CRLF` and chunks like HTTP/1.1 parsers. However, when a CDN/LB receives HTTP/2 and forwards to Tomcat over HTTP/1.1, the proxy must **translate the stream into a valid HTTP/1.1 message**.

```mermaid
flowchart LR
    B[HTTP/2 Client] -->|HEADERS / DATA frames| E[Edge H2 parser]
    E -->|Gateway synthesizes H1 request| H[Tomcat HTTP/1.1 parser]
    H --> S[Servlet]
```

Defensive requirements at the translation point:

- Validate pseudo-headers and field names/values per HTTP/2 rules.
- Block inappropriate HTTP/1.1 hop-by-hop headers from passing through HTTP/2.
- `TE` in HTTP/2 has narrow scope (primarily `trailers`) and must never be blindly translated into a `Transfer-Encoding` header that corrupts HTTP/1.1 framing.
- If a `Content-Length` header is present in HTTP/2, ensure it matches the actual stream data rather than emitting a downstream request whose declared length mismatches actual bytes.
- Strip or reject invalid metadata rather than "soft-fixing" it into divergent interpretations.

Enabling HTTP/2 on the public endpoint **does not automatically eliminate request smuggling** if the backend still speaks HTTP/1.1 and the gateway translates improperly.

## 8. HTTP/3, service meshes, and multi-hop paths also require consistency

HTTP/3 runs over QUIC and uses framing distinct from HTTP/1.1. A system may accept HTTP/3 at the CDN, forward HTTP/2 to ingress, and finally speak HTTP/1.1 to Tomcat. Every protocol transition is a point where message boundaries must be verified.

Example:

```text
HTTP/3 Client
  -> CDN (HTTP/3 termination)
  -> API Gateway (HTTP/2)
  -> Service mesh / ingress (HTTP/1.1)
  -> Tomcat Connector (HTTP/1.1)
```

Do not inspect only "Nginx and Tomcat" when CDNs, WAFs, cloud load balancers, or ingress controllers also sit in the path. Any intermediate hop may reinterpret headers, reserialize bodies, or pool connections.

Every tier needs a clear configuration owner and logging, and you must document:
- Client-facing and backend-facing protocols at each hop.
- Which tier strips/rewrites framing metadata.
- Which tier opens/pools backend connections.
- Which component acts as the final HTTP parser before the application.

## 9. Why does backend connection reuse amplify impact?

Proxies commonly maintain a pool of HTTP/1.1 connections to Tomcat to cut TCP/TLS handshake overhead and raise throughput. A single backend connection can serve sequential requests from different clients per the proxy's pooling policy.

When parsers disagree on where a message ends, unconsumed or misinterpreted bytes can spill into the **subsequent** request on the same socket. That is why the condition is called "desynchronization."

In defense, check how the proxy:

- Closes or discards the backend connection after any request deemed malformed.
- Avoids reusing sockets that may hold unverified leftover bytes.
- Handles incomplete request bodies and client disconnects.
- Tears down/closes the connection when upstream returns a framing error.
- Avoids divergent processing paths for identical input types.

**Disabling keep-alive or connection reuse can mitigate some desync conditions**, yet does not replace fixing the parser and can degrade performance. Do not treat it as a permanent remediation or a guarantee that every smuggling variant disappears.

## 10. Potential impact in Tomcat applications

When an attacker successfully exploits parser disagreement, potential risks include:

- A request gets routed to a different context than the one inspected by the proxy.
- Bypassing routing, authentication, or path-based policies enforced **only at the proxy**.
- Cache poisoning or mismatched response mapping.
- Response data exposure or cross-client content confusion in certain front-end/back-end topologies.
- Triggering 400/502/503 errors, closed connections, response timeouts, and service disruption.
- Proxy logs and Tomcat logs losing one-to-one correspondence, hampering incident investigation.

These are **potential consequences**, not guaranteed outcomes of every malformed request. You do not need to simulate exploitation in production to justify hardening.

Also understand that Servlet security constraints and Filters inside Tomcat do not replace framing checks. Application security controls operate only after the Connector has framed the request into a Servlet object.

## 11. Overall hardening principles

A defense-in-depth strategy includes:

1. **Patch and keep aligned** HTTP parsers across every hop (CDN/gateway/proxy/ingress/Tomcat).
2. **Reject ambiguity:** deny requests with conflicting framing or invalid HTTP syntax.
3. **Normalize at responsible edges:** when translating H2/H3 to H1, synthesize a single valid downstream message.
4. **Never trust client-supplied framing or forwarding metadata** across boundaries without validation.
5. **Limit exposure:** Tomcat backend accepts traffic only from trusted proxies; prevent WAF/edge bypass.
6. **Manage keep-alive and errors:** close/discard backend connections whose stream state is uncertain after malformed input.
7. **Unified observability:** edge-generated correlation IDs, parser error logs on both proxy and Tomcat, timeout and request-count metrics.
8. **Regression testing** in staging with curated invalid-protocol cases that do not impact real users.

No single config flag guarantees "immunity to all request smuggling." What matters is **mutual agreement on every message** and rejecting inputs that cannot be unambiguously interpreted.

## 12. Reverse proxy configuration: controlling HTTP boundaries

Illustrative Nginx example with a single loopback backend and proxy request buffering:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    client_max_body_size 10m;
    client_body_timeout 30s;
    large_client_header_buffers 4 8k;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_request_buffering on;

        proxy_set_header Host app.example.com;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

**Meaning of the limits**:

- `client_max_body_size` caps large bodies to protect resources; **does not fix CL/TE bugs by itself**.
- `client_body_timeout` limits how long a client holds a connection while dripping body data slowly; does not resolve parser ambiguity.
- `large_client_header_buffers` caps oversized headers; size appropriately for upstream.
- `proxy_request_buffering on` lets Nginx receive/buffer the body before forwarding upstream under supported conditions; it is **not a standalone patch** for all desync issues.
- `proxy_http_version 1.1` selects the upstream protocol version; must be tested alongside buffering and keep-alive.
- Edge-generated `X-Request-ID` helps correlate logs. When a single edge faces clients directly, overwrite forwarded metadata to prevent header spoofing; multi-tier topologies require explicit trust policies.

This is a **boundary template**, not a complete Nginx config for every version nor proof of immunity. True parser fixes come from patched proxy versions, standards-compliant HTTP validation, and end-to-end testing.

When the proxy resides on another host, do not use `127.0.0.1` for Tomcat's address. Use the dedicated backend IP, lock access with firewalls/NetworkPolicies, and consider backend TLS re-encryption per system requirements.

## 13. Tomcat Connector configuration and its limits

Example Tomcat HTTP Connector accepting connections only from a co-located proxy:

```xml
<Connector address="127.0.0.1"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000"
           maxHttpRequestHeaderSize="8192"
           maxHeaderCount="100" />
```

Illustrative attributes:
- `address` restricts the listening interface; pair with topology-appropriate firewalls/NetworkPolicies.
- `connectionTimeout` bounds certain connection/request wait states as supported by the Connector.
- `maxHttpRequestHeaderSize` and `maxHeaderCount` cap header sizes/counts; exact attribute names and defaults can vary across Tomcat versions.

**This is not a "request smuggling protection" toggle.** Running a supported Tomcat release and ensuring its parser accepts/rejects inputs strictly per the HTTP specification matters far more than merely tuning timeouts or header sizes.

Never enable options that accept non-standard HTTP syntax just to accommodate a legacy client without assessing divergence from the proxy. Several Connector request-parsing attributes have been renamed, changed defaults, or removed across Tomcat branches; always verify documentation for your **running version** before copying configs.

`maxPostSize` is a limit with specific semantics when parsing certain parameter bodies, **not** a general cap on all raw request bodies, nor does it resolve framing ambiguity. `maxSwallowSize` governs how Tomcat drains remaining body bytes after early rejection/completion in certain flows; do not treat it as a CL/TE fix.

## 14. Normalization and rejection policy at the proxy

A defensive policy can be expressed in pseudocode (not implemented as a Servlet Filter):

```text
receive HTTP request at the trusted edge
  |
  +-- parse start line / headers strictly
  |
  +-- reject malformed framing, conflicting lengths,
  |   unsupported transfer codings and invalid header syntax
  |
  +-- if translating H2/H3 to H1:
  |      synthesize one valid H1 message with coherent framing
  |
  +-- forward only an unambiguous request to Tomcat
  |
  +-- if stream state becomes uncertain:
         do not reuse that backend connection
```

Avoid "picking one non-standard interpretation," such as the proxy ignoring one length header while Tomcat still honors it. When a relay or gateway regenerates framing headers, the output must match the actual body bytes transmitted.

Defensive strictness does not guarantee every legacy client sending non-standard syntax can keep sending broken HTTP. For invalid inputs, a controlled `400` rejection is generally far safer than lenient handling that invites parser divergence.

## 15. Do not attempt to fix framing in a Servlet Filter

A Servlet API `Filter` receives `ServletRequest` only after Tomcat's HTTP parser has already delimited the request. If a request was mis-framed at the Connector, the Filter cannot reliably reconstruct bytes the proxy treated as another message.

Avoid these as primary defenses:

- A Filter inspecting `request.getHeader("Content-Length")` to guess raw stream length itself.
- A Filter reading the entire body to "check if a second request is inside"; this breaks streaming/multipart and happens too late.
- Regexes in Controllers looking for `Transfer-Encoding` strings inside JSON bodies.
- Adding only text-based WAF rules while multiple hops continue normalizing and parsing differently.
- Merely toggling a Connector limit and assuming parser mismatch is resolved.

Filters remain vital for authentication, authorization, CSRF, validation, and logging **after valid HTTP framing**. However, the hardening in this lesson must be applied at the protocol, proxy, and Connector layers.

## 16. HTTP request smuggling differs from path and Host disagreements

Beyond message framing, proxies and Tomcat can also diverge on **URL normalization**, percent-encoding, path traversal, separators, `;` path parameters, Host/authority, or Unicode.

That is a related **routing/parser differential** class, though not identical to request smuggling:

- Classic request smuggling concerns **boundaries between messages** on a connection.
- Path/Host normalization mismatches can cause **a single** request to be routed or authorized differently between edge and backend.
- H2/H1 gateways can exhibit both message framing risks and authority/host mapping risks.

Security design must inspect both. For example, if the proxy blocks `/admin` yet Tomcat resolves an equivalent encoded path differently, that poses an authorization bypass risk. Do not conflate symptoms and remediations of the two classes.

Sensitive authorization should be enforced at the application/container rather than solely at the proxy; at the same time, edge and backend must agree on path decoding and routing.

## 17. Early responses, client aborts, and unread bodies

A related synchronization scenario occurs when Tomcat or the application sends an early response before the client finishes transmitting the request body, such as rejecting authentication or an oversized body.

What matters is **the state of remaining bytes on the connection**:

1. The parser accurately knows how much body remains under valid framing.
2. Components decide whether to drain (swallow) the remainder or close the connection.
3. Leftover bytes must never be interpreted as the next request on a reused socket.
4. Proxy and Tomcat must align on connection close/keep-alive behavior and timeouts.
5. Client disconnects mid-upload must be handled without corrupting subsequent requests.

On Tomcat, attributes such as `maxSwallowSize` can affect draining remaining bytes in certain flows; never set extreme values or `-1` carelessly. Evaluate resource exhaustion risks and test proxy/backend interaction together.

This is why spikes in 400/413/502 during early-rejected uploads require checking connection state, not just Servlet validation logic.

## 18. Observability: comparing proxy logs and Tomcat logs

During incidents, compare signals from both parsers:

| Signal | Proxy/edge | Tomcat/backend |
|---|---|---|
| Received request count | Requests on client-facing interface | Requests actually recorded by Tomcat parser |
| Path/Host | Post-normalization at proxy | Path/Host routed by Tomcat |
| HTTP version | H2/H3/H1 client-side | Typically H1 or H2 at Connector |
| Status | 4xx/5xx from proxy or upstream | 4xx/5xx from Tomcat/Servlet |
| Request body | Proxy limits/buffering/timeouts | Tomcat limits and parser behavior |
| Connections | Upstream reused/closed | Backend TCP keep-alive and closure |
| Request ID | Edge-generated ID | Propagated ID per trust policy |

Generate a **correlation ID at a trusted proxy**, propagate it to the application, and log it across tiers. Avoid trusting client-supplied IDs directly without validation/sanitization.

Increase visibility into these events:
- Malformed request / HTTP parsing errors.
- Abnormal connection closures following request bodies.
- Proxy 400, 502, 503, 504, or upstream protocol errors.
- Request timeouts / body read timeouts.
- Significant gaps between edge and backend request counts after accounting for health checks/retries.
- Errors tied to a specific HTTP version, proxy route, or release deployment.

Never log sensitive bodies/cookies/tokens just to "collect evidence." If byte-level captures are needed for investigation, perform them in staging or under IR procedures with strict retention, access control, and data masking.

## 19. Diagnosing system structure before concluding a bug

A reliable investigation sequence:

1. Map every hop from client to Tomcat, including CDN, WAF, gateway, ingress, and sidecars.
2. Record the HTTP version of each hop, where TLS terminates, and where protocols translate.
3. Inspect proxy and Tomcat versions/configs; flag missing parser security patches.
4. Identify where `Content-Length` or `Transfer-Encoding` is parsed, normalized, stripped, or regenerated.
5. Correlate malformed-request logs, upstream timeouts, and connection closures.
6. Test bodyless, fixed-length, chunked, and HTTP/2-downgraded cases in an authorized environment.
7. Compare request counts, statuses, paths, and correlation IDs; do not assume every failed request appears in application access logs.
8. Inspect proxy backend connection pooling/keep-alive and whether sockets are reused after errors.
9. Validate fixes in staging; regression-test both valid and malformed requests.
10. Roll out with monitoring and rollback; never enable "loosen parser" flags mid-incident.

Do not jump to "Tomcat has a smuggling bug" from isolated 400/502 responses. Similar symptoms often stem from client disconnects, oversized headers, body timeouts, proxy health-check failures, or recent deploys.

## 20. Safe testing in staging

Test only on systems you administer or are authorized to test. Use **HTTP protocol conformance suites and negative tests** in an isolated lab rather than sending exploit smuggling payloads to production.

Lab design:

- Run Nginx/ingress matching production versions alongside a test Tomcat with comparable configuration.
- Zero real users, real credentials, production sessions, or sensitive backend data.
- Expose two safe endpoints `/health` and `/echo-safe` returning only status, build ID, and a server-generated request marker.
- Test valid HTTP/1.1 requests with and without bodies; inspect both proxy and Tomcat logs.
- Run **defined negative conformance cases** covering bad framing, header conflicts, H2→H1 translation, and client aborts; expected outcome is safe rejection/closure.
- When testing protocol translation, use a controlled test harness verifying request counts and connection lifecycles without accessing any other request's data.
- Test keep-alive/reuse across baseline request sequences to verify the server never splices valid requests.
- Collect statuses, error logs, and metrics rather than storing traffic payloads.
- After fixes, rerun both **positive tests** (normal requests unharmed) and **negative tests** (ambiguous inputs rejected).

The objective is not proving an exploit or reading another client's data, but verifying **no two interpretations of a message exist** and every invalid input is blocked at the proper layer.

## 21. Testing normal HTTP requests as a baseline

Example sending strictly valid requests to a staging system you manage:

```bash
# Bodyless request checking HTTPS and response headers.
curl --fail-with-body -i \
  https://staging.example.internal/health

# Normal JSON request; curl sets an appropriate Content-Length.
curl --fail-with-body -i \
  -H "Content-Type: application/json" \
  --data '{"id":"sample-1"}' \
  https://staging.example.internal/echo-safe
```

`curl --fail-with-body` depends on curl version; substitute an equivalent flag for your installed tool. Never craft request smuggling exploit payloads against production. Baselines help separate basic connectivity issues from malformed-input rejections.

For HTTP/2, verify whether clients actually negotiate H2 or H1 using supported tools; note that public connections may use H2 while proxy-to-backend still uses H1. Testing only H1 from a browser misses H2→H1 downgrade risks.

## 22. Anti-patterns to avoid

| Anti-pattern | Why it is dangerous | Better alternative |
|---|---|---|
| Updating only Tomcat while ignoring proxy/CDN | Edge parser can still mis-frame backend requests | Patch every hop and regression-test end-to-end |
| Setting only `maxPostSize`, `maxSwallowSize` | Does not resolve framing disagreement | Fix parsers; reject invalid messages |
| Detecting CL/TE in a Servlet Filter | Servlet receives requests post-parsing | Validate at HTTP parsers/edge |
| "Fixing up" ambiguous headers | Two tiers may diverge after normalization | Reject or reserialize strictly per standard |
| Allowing direct client access to backend Connector | Bypasses edge controls and changes parser path | Firewall/NetworkPolicy, trusted proxies |
| Using WAF regex as the sole control | WAF and backend can normalize differently | Parser validation and patches |
| Disabling backend keep-alive and calling it patched | Mitigates only some cases at performance cost | Fix root cause and test pooling |
| Disabling all HTTP/2 as a "fix" without investigating | May miss H1 bugs and cause regressions | Identify hop/mismatch type and patch properly |
| Trusting client-provided `X-Forwarded-*` | Enables scheme/IP spoofing, misleads logs and auth | Strip/overwrite at trusted edge |
| Testing malformed traffic in production | Risks disrupting live requests or leaking data | Isolated lab/staging and authorized test procedures |

## 23. Role of patch management and supported versions

HTTP parsers are security-critical components. Both Tomcat and reverse proxies have patched request-handling discrepancies across multiple software generations; never rely on an old tutorial to assume your running version is safe.

Maintenance workflow:

1. Record exact versions of Tomcat, JDK, and every proxy/CDN/ingress involved.
2. Track official security advisories and release notes for each vendor.
3. Prefer supported branches with active parser patches; avoid long-EOL branches.
4. Test compatibility before upgrading: stricter header validation can reject legacy clients sending non-standard requests.
5. Deploy in groups, watching 400/502/504 rates and latency post-patch.
6. Never disable strict parser enforcement simply because an old test sends malformed HTTP; fix the client/test case whenever possible.

Never label a single CVE or config flag as the "final fix" without checking exact release advisories and running versions.

## 24. Responding to suspected request smuggling incidents

If metrics and logs suggest request desynchronization:

1. Trigger the incident response workflow and scope investigation to managed systems.
2. Preserve version metadata, timestamps, routes, proxy/backend error logs, and configuration snapshots **free of secrets**.
3. Identify hops and connection-reuse paths potentially involved; look for signs of cross-client data mismatch.
4. Reduce exposure by blocking malformed requests at the edge, updating parser configs, and deploying patched versions via change control.
5. Depending on severity, temporarily reduce connection reuse/close backend connections on error as a short-term measure, evaluating performance impact.
6. Check for signs of session/token leakage and anomalous authentication events; rotate credentials/sessions if security policy requires.
7. Validate fixes in staging using conformance and negative cases, then roll out with monitoring.
8. Conduct root-cause review to prevent regressions across other gateways or projects.

If data or credential leakage is suspected, coordinate with the security team per incident policy; never paste raw user HTTP traffic into insecure support channels.

## 25. Hardening checklist for Tomcat behind a reverse proxy

- [ ] Architecture diagram documents every HTTP hop and protocol version in/out of each hop.
- [ ] Proxy/CDN/ingress/Tomcat are all on supported versions with current security patches.
- [ ] Front-end rejects ambiguous HTTP framing, invalid header syntax, and non-compliant requests.
- [ ] H2/H3 → H1 gateways emit valid, consistent downstream messages.
- [ ] `Content-Length` and `Transfer-Encoding` are never interpreted under conflicting rules across tiers.
- [ ] Headers are intentionally normalized or rejected rather than softly altered per hop.
- [ ] Tomcat backend Connector accepts connections only from authorized proxies.
- [ ] Backend connections after malformed requests/timeouts are never reused with ambiguous stream state.
- [ ] Timeouts, header/body sizes, and resource limits are sized to need and never confused with smuggling patches.
- [ ] Application authorization remains enforced inside Tomcat/the app, not solely at the edge.
- [ ] Forwarded headers are sanitized/overwritten; `RemoteIpValve` trusts only designated proxies.
- [ ] Logs include cookie/token-free request correlation, with metrics for 400/502/504, parser errors, and upstream closures.
- [ ] Positive/negative tests cover H1, H2 downgrade, and request body framing in staging.
- [ ] Patch/rollback plans, security advisory tracking, and incident procedures are active.

## 26. Knowledge self-check

1. What disagreement between a proxy and Tomcat gives rise to HTTP request smuggling?
2. Why does `HttpServletRequest` not allow a Filter to repair every raw TCP framing error?
3. How do `Content-Length` and `Transfer-Encoding` delimit message boundaries?
4. What two mismatches do CL.TE and TE.CL describe?
5. Why is translating HTTP/2 down to HTTP/1.1 a critical safety checkpoint?
6. Why should a backend connection not remain pooled if full consumption of the request body cannot be confirmed?
7. Are `maxPostSize`, `maxSwallowSize`, and `maxHttpRequestHeaderSize` patches for request smuggling?
8. Why are enabling a WAF or writing a Servlet Filter insufficient by themselves to prevent parser disagreement?
9. With CDN → ingress → Tomcat, why inspect all three parsers instead of Tomcat alone?
10. How can edge logs and Tomcat logs be correlated without logging raw `JSESSIONID` values?
11. Which measures are suitable for short-term incident mitigation, and what constitutes the long-term fix?
12. Design a staging lab verifying that the front-end rejects ambiguous message framing without affecting real users.

## 27. Conclusion

HTTP request smuggling occurs when **proxies and Tomcat disagree on the boundaries of an HTTP request**. Causes usually involve `Content-Length`, `Transfer-Encoding`, header syntax, or protocol transitions from HTTP/2/HTTP/3 to HTTP/1.1; risk grows when backend connections are reused with unclear read state. Defense requires **patching parsers at every hop, rejecting ambiguous messages, normalizing/reserializing strictly at gateways, protecting backend Connectors, and monitoring connection state**. Connector limits, buffering, and Servlet Filters protect other dimensions, yet **never replace consistent message framing**. Conformance-suite testing in staging and monitored rollouts are the safe path to eliminating parser differentials in production Tomcat environments.
