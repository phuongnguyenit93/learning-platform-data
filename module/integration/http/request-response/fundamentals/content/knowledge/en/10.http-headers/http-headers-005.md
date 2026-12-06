# Host, Date, Server, and User-Agent: Roles and Trust Boundaries

In HTTP, a header field can be useful for **routing a request**, **recording when a message was created**, or **identifying software participating in the exchange**. However, seeing a value in a header does not mean that value has been verified. The four fields `Host`, `Date`, `Server`, and `User-Agent` are classic examples: they serve different purposes and have different **trust boundaries**.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. To fully understand the HTTP request–response journey through URLs, methods, status codes, headers, bodies, protocol versions, and connections, you must read each field's role accurately, evaluate it in the context of proxies/caches/redirects, and avoid making security decisions based on unverified data.

After this lesson, you will be able to:

- Explain how `Host` specifies the target authority of an HTTP/1.1 request, and distinguish it from URLs, TLS SNI, and proxy-forwarded fields.
- Distinguish `Date` (message generation time) from `Last-Modified`, `Expires`, and `Age`; understand how clock skew affects cache analysis.
- Understand `Server` as self-declared information about the response-handling software, not verified proof of the actual server or version.
- Understand `User-Agent` as self-declared client software identification, not user identity, access rights, or proof that a request is from a bot.
- Inspect and validate these fields across HTTP/1.1, HTTP/2, and HTTP/3; detect missing/malformed/duplicate values in a client → proxy → origin flow.

## 1. Placing the Four Fields Side by Side

| Field | Usually Sent By | Primary Role | Mandatory? | How Much Can It Be Trusted? |
|---|---|---|---|---|
| `Host` | Client in an HTTP/1.1 request | Specifies the target authority (host and optionally port) of the request | **Mandatory** in a valid HTTP/1.1 request; must appear on exactly one line | Request data that must be **validated and checked against target config**, not proof the caller owns the hostname |
| `Date` | Server or message generator, usually in responses | Time the message was originated in UTC | Has sending rules depending on role/status/clock; not assumed in every response | Sender-declared timestamp; may suffer clock skew or be added/modified by intermediaries |
| `Server` | Server in a response | Hints at software that processed the request and generated the response | **Optional** | Self-declared metadata only; may be hidden, altered, or added by a reverse proxy |
| `User-Agent` | Client in a request | Hints at name/version of software creating the request | **Optional** | Client-supplied; can be spoofed or omitted, does not prove identity |

Only `Host` is directly involved in determining the **target authority** of an HTTP/1.1 request. The other three primarily provide **descriptive information**. Although some of them may be used in logging, caching, or compatibility analysis, they should not be treated as authoritative identity sources.

Hypothetical exchange example:

~~~http
GET /health HTTP/1.1
Host: api.example
User-Agent: TrainingClient/1.0
Accept: application/json

HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Server: ExampleGateway/2.1
Content-Type: application/json
Content-Length: 11

{"ok":true}
~~~

These are **two messages paired for illustration**, not a single one-way byte stream on the wire: the client sends the request first, and the server returns the response afterward. The body `{"ok":true}` is 11 ASCII bytes long, matching `Content-Length: 11`.

In the example:

1. `Host` indicates the target the client intends to reach at the HTTP/1.1 level.
2. `User-Agent` states the client **self-identifies** as `TrainingClient/1.0`.
3. `Date` states the response generator **declares** when the message originated.
4. `Server` states the response sender **self-identifies** as `ExampleGateway/2.1`.

None of these four fields independently proves that a user is logged in, the request is authorized, or the server is actually running the software/version listed in `Server`.

## 2. Host: Target Authority of an HTTP/1.1 Request

### 2.1. Why Is Host Needed?

A single IP address can host many websites or APIs. When a request arrives at a shared endpoint, the server needs to know which **logical host** the client is targeting to select the right virtual host, application, or route.

~~~http
GET /catalog HTTP/1.1
Host: shop.example

~~~

If `admin.example` shares the same infrastructure, looking only at the destination IP cannot tell which host the client requested. `Host` carries the authority associated with the request's target URI. Its value can include a port:

~~~http
Host: api.example:8443
~~~

For literal IPv6 addresses, square brackets are required to distinguish colons inside the address from the port separator colon:

~~~http
Host: [2001:db8::10]:8443
~~~

**`Host` is not a full URL.** It contains no scheme `https://`, no path `/catalog`, and no query `?page=2`. In HTTP/1.1, the request target on the start-line together with `Host` (and connection context) contributes to determining the target URI.

### 2.2. When Is Host Mandatory and When Must It Be Rejected?

Under HTTP/1.1, a client **MUST** send `Host` in every HTTP/1.1 request, and a server must reject with `400 Bad Request` if:

- `Host` is missing.
- There are **multiple `Host` lines**, even with different casing (e.g., `Host` and `host`).
- The `Host` value fails required syntax validation.

Invalid request example:

~~~http
GET /profile HTTP/1.1
Host: api.example
host: admin.example

~~~

Do not pick “first line wins” or “last line wins”. Both lines have the same field name because HTTP field names are **case-insensitive**. With multiple `Host` lines, the correct behavior for an HTTP/1.1 server is to reject the request.

Similarly, `Host: https://api.example/path` has the wrong data type because `Host` must carry host/port in valid authority syntax, not a full URI.

### 2.3. Distinguishing Host from Request Target, Origin, and Referer

Consider:

~~~http
GET /v1/items?limit=10 HTTP/1.1
Host: api.example
Origin: https://portal.example
Referer: https://portal.example/dashboard

~~~

| Component | Question It Answers |
|---|---|
| Request target `/v1/items?limit=10` | Which path/query on the target is the client requesting? |
| `Host: api.example` | What is the target authority of the HTTP/1.1 request? |
| `Origin: https://portal.example` | From which origin did the request originate in browser/CORS context? |
| `Referer: https://portal.example/dashboard` | What referring page/URL is the client declaring? |

`Origin` and `Referer` can be controlled, omitted, or modified by client policies; they **do not replace `Host`** in determining the target host, nor are they proof that the caller is authenticated.

### 2.4. HTTP/1.1 Proxy Receiving an Absolute-Form Request

When a client uses an HTTP/1.1 forward proxy, the request-target may use **absolute-form**:

~~~http
GET http://api.example:8080/items HTTP/1.1
Host: wrong.example

~~~

Under HTTP/1.1, a proxy receiving absolute-form **must take the authority from the absolute request-target**, ignore the incoming `Host` for determining the target host, and regenerate an appropriate `Host` when forwarding. This example illustrates why a proxy needs a consistent rule; it is not a good request pattern for applications to send intentionally.

Origin servers typically handle origin-form request targets such as `/items` with `Host: api.example:8080`. Proxies/gateways must obey the rules of each request-target form when relaying messages.

## 3. Trust Boundaries of Host and the Risk of Host Header Injection

**Host can influence routing, yet it remains data supplied by the request sender.** A sender can craft raw HTTP requests, bypassing browser UI assumptions. Therefore, an application must never treat this value as a verified hostname or a trusted address for constructing user-facing links.

### 3.1. A Dangerous Absolute-URL Construction Scenario

Suppose an API builds a password-reset link with flawed logic:

~~~text
resetLink = "https://" + request.headers["Host"] + "/reset?token=" + token
~~~

A sender can deliberately supply a different hostname in `Host`. If the system fails to validate authority and interpolates this raw input into links sent to users, the link may point to a third-party-controlled domain. This is **Host header injection / poisoning** at the application layer.

Proper approach:

1. Define an **allowlist of valid hostnames** per service/tenant at the gateway and application; validate host and port explicitly.
2. For sensitive absolute URLs (account recovery, OAuth callbacks, transactional emails), prefer a **configured public base URL** or a validated tenant-routing mechanism.
3. Never interpolate unvalidated `Host` data directly into `Location` response headers, HTML, email links, or callbacks.
4. Ensure reverse proxies and origins agree on how authority is determined, handling duplicates, invalid values, port formatting, and forwarded fields consistently.

**Note:** Passing over HTTPS does not make the `Host` value a hostname owned by the sender. TLS authenticates the TLS peer via certificate checks, while client-chosen HTTP headers must still be validated at the HTTP layer.

### 3.2. Host, TLS SNI, and Forwarded Are Three Separate Sources

Infrastructure may observe:

- **TLS SNI**: the server name presented by the client during TLS setup so the receiver can choose a certificate/TLS context. SNI is not an HTTP header.
- **Host** or **`:authority`**: the authority targeted by the HTTP request. It may not match SNI in certain configurations or abnormal cases.
- **`Forwarded: host=...`** or **`X-Forwarded-Host`**: intermediary-proxy claims about the original host.

`Forwarded` and `X-Forwarded-Host` values can also be spoofed by external clients if the edge layer does not strip/overwrite them. Applications should only trust them when the **request source is a trusted proxy**, proxies are explicitly configured, and there is a normalization policy for hop count, port, and valid hosts. Never assume every header starting with `X-Forwarded-` was created by a trustworthy proxy.

### 3.3. Discrepancy Between Proxy and Origin

~~~mermaid
flowchart LR
    A[Client] --> B[Reverse proxy]
    B --> C[Origin application]
~~~

If a proxy routes by one hostname while the origin constructs links using another or interprets two `Host` lines under different rules, users may experience wrong redirects, wrong cache keys, or inconsistent access control. Check **the effective value at each hop** and identify where authoritative normalization/trust decisions happen.

Never rely on `Host` alone to prove user identity, API principal, or resource authorization: use independent **authentication and authorization**.

## 4. Date: Message Origination Time, Not an Authoritative Timestamp

### 4.1. What Does Date Mean?

`Date` is a time field representing **when the message was originated**. In a response, the response generator supplies a timestamp so other systems understand the message's temporal context. Example:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Content-Type: text/plain
Content-Length: 2

OK
~~~

The value above uses the standard **IMF-fixdate** form of HTTP-date with `GMT`, representing UTC. Another standard example:

~~~http
Date: Sun, 06 Nov 1994 08:49:37 GMT
~~~

Do not write local timezones such as `GMT+7` or reformat dates as `29/11/2026 16:00` in the `Date` field. When emitting HTTP timestamps, senders must use standard HTTP-date syntax; recipients may need to recognize certain legacy date formats for compatibility per the standard.

`Date` usually appears in responses, yet should not be read as “response-only”; in specialized applications, user agents may also send `Date` in requests when meaningful to the server.

### 4.2. Date Differs from Last-Modified, Expires, and Age

| Field | What Does the Data Describe? | Quick Distinction |
|---|---|---|
| `Date` | Time the message was originated | “When was this response generated?” |
| `Last-Modified` | Time the origin believes the resource representation was last modified | “When did this representation change?” |
| `Expires` | Absolute timestamp caches can use when determining when a response becomes stale | “Until what time may it be considered fresh?” |
| `Age` | Estimated age of the response in seconds, usually provided by intermediary caches | “How old is this response copy in the caching system?” |
| `Cache-Control` | Directives such as `max-age`, `no-cache`, `no-store` | “How is it allowed to be stored and reused?” |

Example within the same response:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Fri, 27 Nov 2026 11:30:00 GMT
Cache-Control: public, max-age=120
ETag: "guide-v3"
~~~

This is **not contradictory**: the resource could have been last modified on Nov 27 while the response was generated on Nov 29. `max-age=120` refers to maximum fresh age under the cache model; it is not a promise that the resource will remain unchanged for 120 seconds.

### 4.3. Relationship to Caching

A cache should not simply subtract `Date` from its local clock and assume the result is always accurate. Age and freshness calculations under HTTP Caching also account for:

- `Age` provided by intermediary caches, if present.
- Timestamps recorded at the cache when the response was requested/received.
- Potential clock skew across systems.
- `Cache-Control`, `Expires`, `Vary`, validators, and reuse conditions.

If `Date` is in the future relative to the cache's clock, it does not mean the response was literally created in the future; one of the clocks may be skewed or an intermediary may have added/modified the value. A valid cached response must be evaluated using HTTP's age and freshness algorithms, not simply “recent Date = trustworthy”.

### 4.4. Must Every Response Have Date?

HTTP Semantics specifies when an origin server should/must send `Date` based on having a reliable clock and the response type. You cannot immediately conclude a request was attacked just because `Date` is absent; certain responses or environments have exceptions, and intermediaries may add `Date` when appropriate.

**Date is not a signed timestamp certificate.** Senders may have wrong clocks or record inaccurate times; proxies can regenerate responses, and CDNs can serve stored cached entries. Use controlled logging systems and synchronized clocks for auditing rather than treating the `Date` header as independent proof of time.

## 5. Server: Software Information on the Response-Generating Side

### 5.1. What Does Server Convey?

`Server` is a response field providing information about the software the sender describes as having handled the request and produced the response. Example:

~~~http
HTTP/1.1 200 OK
Server: ExampleWebServer/4.2
Content-Length: 0

~~~

Information may include product tokens, versions, or comments; the level of detail is chosen by the system. `Server` is **optional**, and many systems provide minimal information or omit it completely.

Real-world observations:

- Responses passing through a load balancer may show the **gateway's** token rather than the origin application.
- A reverse proxy may **add, replace, or remove** the `Server` field when forwarding.
- A server may return a generic token without exposing its deployment stack.
- Systems often span multiple software layers, so a single `Server` string cannot describe the full request-handling infrastructure.

### 5.2. Do Not Deduce Identity or Security Posture from Server

Suppose a response contains:

~~~http
Server: ExampleProxy/2.0
~~~

This **does not prove**:

1. The actual software behind it is `ExampleProxy`.
2. The reported version matches the deployed binary.
3. The server has a vulnerability associated with that version.
4. The response came from a server you trust unless you verify the connection target and corresponding authentication mechanism.

Even if `Server` names real software, the build may be patched, repackaged, or sitting behind another layer. For security assessments or operations support, verify using **authoritative system sources**: inventory, deployment metadata, logs, configs, and authorized checks.

### 5.3. Why Limit Version Disclosure?

Overly detailed product/version information can help outsiders fingerprint technology stacks. Consequently, production deployments often consider reducing `Server` field detail. However, **hiding `Server` is not a vulnerability patch**: services still require security updates, proper configuration, and access controls.

For internal application version monitoring, do not rely on public `Server` headers as your sole source. Use controlled telemetry or deployment metadata to avoid exposing unnecessary detail externally.

## 6. User-Agent: Self-Declared Client Software Identification

### 6.1. What Is User-Agent Used For?

`User-Agent` is typically sent by clients in requests to describe the software originating the request:

~~~http
GET /api/items HTTP/1.1
Host: api.example
User-Agent: TrainingClient/1.0 (lesson-example)
Accept: application/json

~~~

Applications may use this information for:

- Analyzing compatibility and bugs affecting specific client groups.
- Tailoring guidance/diagnostics during user support.
- Observing client distribution in logs or telemetry when handled appropriately.

`User-Agent` is **optional**; a client may omit it, send a minimal value, or send a browser-like string. Product names/versions and comments inside the string carry no authentication authority.

### 6.2. User-Agent Can Be Spoofed

A custom client can send:

~~~http
User-Agent: ExampleBrowser/99.0
~~~

even without using that browser at all. A server has no way from the **`User-Agent` field alone** to prove which real software or human user is on the other side.

Therefore:

- Do not use `User-Agent` as **authentication** or **authorization**.
- Do not treat a “crawler” string as proof that the request came from a verified bot identity.
- Do not rely on `User-Agent` as the sole anti-fraud, rate-limiting, or access-granting mechanism.
- When determining format capabilities, use **content negotiation** (`Accept`, `Accept-Encoding`, etc.) or protocol/application-defined capability negotiation rather than guessing from product names.

Bot-protection systems may use multiple signals, yet conclusions should never rest solely on `User-Agent`. Even real devices can allow applications to customize this string.

### 6.3. User-Agent Differs from Accept, Origin, and Authentication

| Field | Role | What It **Does Not** Prove |
|---|---|---|
| `User-Agent` | Client self-declares software | Does not prove who the user or client is |
| `Accept` | Client states media types it is ready to receive | Does not prove the application uses a specific software name |
| `Accept-Encoding` | Client states accepted content codings | Does not prove browser/OS version |
| `Origin` | Request origin context per applicable rules | Does not prove identity or access rights |
| `Authorization` | Carries credentials per auth scheme | Must be **verified** by auth mechanisms; header presence does not grant access |

For APIs, a request with `User-Agent: ExampleBrowser/99.0` and `Accept: application/json` still indicates the client is asking for JSON. Do not override `Accept` rules just because `User-Agent` “looks like a browser”.

### 6.4. Privacy Aspects of Storing User-Agent

User-Agent strings can reveal configuration details or contribute to **fingerprinting** when combined with other signals. When logging or analyzing traffic, limit retention duration, access scope, and unnecessary detail; do not automatically turn every User-Agent string into a user-tracking key.

If client-type statistics are needed, aggregate into appropriate buckets and avoid storing full raw strings in systems that do not need them.

## 7. Trust Boundaries When All Four Fields Appear Together

### 7.1. What Can Be Verified vs. What Is Merely a Hint?

In HTTPS:

- The TLS connection can authenticate the **TLS peer** based on certificates and the client's validation config.
- `Host` or `:authority` is the **requested HTTP target**; it must still satisfy allowed-host policies at the receiving layer.
- `Date` is declared by the message originator; it serves as a time hint and supports caching workflows, not a digitally signed timestamp.
- `Server` and `User-Agent` describe **self-declared** software on each side; neither is proof of identity.

TLS does not turn all header values into objective truth. Even when bytes are protected over a connection hop, a sender can still transmit inaccurate values or intentionally self-declare something different from reality.

### 7.2. Role of Reverse Proxies

Systems often have multiple TLS termination points and multiple HTTP hops:

~~~mermaid
flowchart LR
    C[Client] --> E[Edge / CDN]
    E --> P[Reverse proxy]
    P --> O[Origin application]
~~~

| Field | What a Proxy Might Affect | What the Application Must Check |
|---|---|---|
| `Host` | Rewrite or normalize authority when forwarding per config | Allowed hosts, ports, virtual host/tenant routing, and proxy trust |
| `Date` | Forward from origin, add when appropriate, or return cached copies | Do not use as sole audit log; account for `Age`/cache |
| `Server` | Swap token for gateway software, drop/hide original string | Do not infer origin version from public responses |
| `User-Agent` | May forward intact, log, or transform depending on implementation | Always treat as untrusted request input, never for authorization |

When debugging, distinguish the **value at the edge** from the **value reaching the origin**. For instance, a browser sends `Host: api.example`, while application logs show `Host: api.internal` because the proxy rewrote authority for internal routing. That can be expected configuration behavior. Risk arises when the application uses that internal host to construct public URLs or trusts a forwarded field that external clients can inject.

### 7.3. Logs and Headers Have Different Trust Levels

If an incident requires knowing:

- **Which host was routed?** Inspect ingress/reverse proxy configuration, SNI, validated/normalized authority, and per-hop logs.
- **When was the response generated?** Check synchronized system clocks and controlled logs; use `Date` as supplementary reference.
- **What is the server version?** Check deployment metadata/inventory; `Server` is merely a hint.
- **Which actual client application sent the request?** Use authentication credentials, app attestation/distribution, and trustworthy telemetry where available; `User-Agent` only aids diagnostics.

Do not log secrets such as `Authorization` or `Cookie` merely to verify these four fields.

## 8. HTTP/1.1 vs. HTTP/2 and HTTP/3

Field semantics are preserved at the HTTP layer, while authority determination and wire representation differ.

| Aspect | HTTP/1.1 | HTTP/2 and HTTP/3 |
|---|---|---|
| Request target | Request target and `Host` | Typically uses pseudo-headers `:scheme`, `:authority`, `:path`, and `:method` |
| Header names | May be upper/lowercase; compared case-insensitively | Field names transmitted in lowercase, e.g., `user-agent` |
| `Date` | Visible in responses as a text line | Still an HTTP semantic field named `date` in the field block |
| `Server` | `Server: ...` line in responses | `server` field if provided by sender |
| `User-Agent` | `User-Agent: ...` line in requests | `user-agent` field if provided by client |
| Connection/framing management | `Connection`, `Transfer-Encoding` per HTTP/1.1 | HTTP/1.1 connection-specific fields not forwarded verbatim; uses frames/streams |

Example of an HTTP/2 **logical field block** (not compressed wire bytes):

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /health
user-agent: TrainingClient/1.0
accept: application/json
~~~

A corresponding response might contain:

~~~text
:status: 200
date: Sun, 29 Nov 2026 09:00:00 GMT
server: ExampleGateway/2.1
content-type: application/json
~~~

`:authority` is a **pseudo-header** defined by HTTP/2/3, not a regular field name with a `:` character usable arbitrarily in HTTP/1.1. When both `Host` and `:authority` appear, clients/gateways must obey the protocol version's consistency rules; never treat two conflicting values as two valid targets.

In HTTP/2 and HTTP/3, regular field names **must be lowercase on the wire**, yet values such as the `User-Agent` product token or `Server` string do not need to be lowercased.

## 9. Practicing Reading Headers in Java (Without Sending Network Requests)

Java 11+ provides `java.net.http.HttpRequest` and `HttpHeaders` for working with HTTP fields. The example below constructs an application request and simulated response fields:

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Map;

public class HostDateAgentDemo {
    public static void main(String[] args) {
        URI target = URI.create("https://api.example/health");
        HttpRequest request = HttpRequest.newBuilder(target)
            .header("User-Agent", "TrainingClient/1.0")
            .header("Accept", "application/json")
            .GET()
            .build();

        // HTTP target is the authority in the URI used by the client.
        System.out.println(request.uri().getHost()); // api.example
        System.out.println(request.headers()
            .firstValue("user-agent").orElse("(not set)"));

        // Simulated response headers, no network connection.
        HttpHeaders response = HttpHeaders.of(
            Map.of(
                "Date", List.of("Sun, 06 Nov 1994 08:49:37 GMT"),
                "Server", List.of("ExampleGateway/2.1")
            ),
            (name, value) -> true
        );

        // Field names are case-insensitive.
        String dateText = response.firstValue("date").orElseThrow();
        String serverText = response.firstValue("SERVER").orElseThrow();

        // Parse an HTTP-date value in IMF-fixdate form.
        ZonedDateTime date = ZonedDateTime.parse(
            dateText, DateTimeFormatter.RFC_1123_DATE_TIME
        );

        System.out.println(date.toInstant());
        System.out.println(serverText);
    }
}
~~~

Notes for real-world programs:

1. `request.uri().getHost()` returns the host of the URI the program intends to access; it is **not proof** the remote peer is a trusted application if TLS/DNS/policy verification is skipped. HTTP clients may generate `Host` or `:authority` automatically and restrict manual overrides.
2. `HttpHeaders.firstValue` retrieves only one value; if a field allows multiple meaningful values, use `allValues` and an appropriate parser. Duplicate `Host` in HTTP/1.1 must be handled at the parser/server layer, not by picking the first value.
3. `DateTimeFormatter.RFC_1123_DATE_TIME` illustrates parsing standard date syntax as shown; a complete HTTP parser may need to support legacy `obs-date` formats for RFC 9110 compatibility.
4. `date`, `SERVER`, or `User-Agent` names can be looked up case-insensitively; each field's **value** still has its own syntax and meaning.

When generating URLs in a Java server application, never construct hostnames from unvalidated headers. Use a configured `publicBaseUri` or a trusted tenant/host resolution step before using that value.

## 10. Diagnosing the Four Fields in Common Incidents

### 10.1. Redirect Points to an Unexpected Domain

**Symptom:** A `302` response contains `Location: https://wrong.example/login`. The incoming gateway request had `Host: api.example`, yet the origin received or used a different `X-Forwarded-Host` value.

**Investigation:** Sample requests/responses at each hop; compare `Host`, authority, trusted proxy config, how `Location` is constructed, and public base URLs. Never assume `X-Forwarded-Host` came from a proxy.

**Resolution:** Validate allowed hostnames at the edge; configure a canonical public URL source; only trust forwarded fields from permitted hops.

### 10.2. Cache Serves Unusual Results

**Symptom:** Responses have a `Date` far from current time, high `Age`, or unexpected `Cache-Control`; some clients receive stale entries.

**Investigation:** Inspect `Date`, `Age`, `Cache-Control`, `Expires`, `Vary`, validators, and system clocks. Do not diagnose solely from `Date`.

**Resolution:** Apply HTTP caching rules to compute age and freshness; verify proxy/CDN config; check clock skew.

### 10.3. Mistakenly Thinking Origin Runs the Wrong Software Version

**Symptom:** `Server` in public responses reports `ExampleGateway/2.1`, while deployment inventory says the backend app is `ApiService/5.0`.

**Explanation:** The header may reflect the **gateway** or a rewritten string rather than the backend. Check controlled deployment metadata instead of jumping to a version-mismatch or vulnerability conclusion.

### 10.4. API Differentiates Clients Based on User-Agent

**Symptom:** The server returns JSON for some User-Agents yet HTML for other strings, even though both requests have `Accept: application/json`.

**Investigation:** Is content negotiation relying excessively on `User-Agent`? Does the client truly accept only JSON? Does the response include `Vary` matching the request fields that actually drove variant selection?

**Resolution:** Prefer `Accept*` fields and explicit capability negotiation; avoid turning `User-Agent` into an authorization check or sole bot-detection rule.

## 11. Common Mistakes and Fixes Table

| Misunderstanding or Bad Implementation | Risk | Correct Principle |
|---|---|---|
| Trusting any `Host` in a request | Hostname poisoning in redirects/links, wrong tenant or route | Validate authority against allowed-host config and trust boundaries |
| Accepting two `Host` lines in HTTP/1.1 and picking one | Different layers may route differently | Requests with multiple `Host` lines must be rejected with `400` |
| Treating `Origin`/`Referer` as `Host` | Wrong target or broken CORS and routing logic | Distinguish target authority from request origin/context |
| Trusting every `X-Forwarded-Host` | Clients can spoof the original host | Only trust fields generated by controlled, configured proxies |
| Treating `Date` as when the client received the response | Wrong under slow networks, caching, or clock skew | `Date` relates to message origination time; compare with logs/`Age` |
| Equating `Date` with `Last-Modified` | Confuses resource modification time with validator | The two fields describe two different events |
| Using `Server` to authenticate the server | Easily spoofed; proxies alter values | Authenticate connection/target via proper mechanisms |
| Using `Server` to conclude exact CVEs/patch status | May misidentify version, binary, or origin | Check inventory, config, and authorized inspections |
| Using `User-Agent` as proof of identity | Trivially spoofed, breaks access control | Use independent authentication/authorization |
| Choosing content format solely by `User-Agent` | Response does not match actual client needs | Use `Accept`, `Accept-Encoding`, and negotiation info |
| Logging full User-Agent details indefinitely | Increases fingerprinting/privacy risks | Limit collection, access, and retention duration |
| Manually setting `Host` in HTTP/2 with HTTP/1.1 syntax conflicting with `:authority` | Conflicting fields, protocol violation | Use HTTP/2/3-compliant client/gateway APIs |

## 12. Practice Exercises with Solutions

### Scenario A — Virtual Hosts and Request Validation

~~~http
GET /orders HTTP/1.1
Host: shop.example
HOST: admin.example

~~~

**Question:** Can the server pick `shop.example` because it is on the first line?

**Solution:** No. These are **two lines with the same `Host` name** in HTTP/1.1. The server must reject with `400 Bad Request`. Casing differences do not create two independent fields.

### Scenario B — Host and Origin

~~~http
POST /api/payment HTTP/1.1
Host: payments.example
Origin: https://store.example
Content-Length: 0

~~~

**Question:** Which host is the request sent to under HTTP/1.1? Does `Origin` mean the request must be routed to `store.example`?

**Solution:** The target authority is `payments.example` per `Host` and the request-target. `Origin` declares the source context; it does not replace target authority. The server still needs to enforce appropriate security/CORS rules and not trust `Origin` as user authentication.

### Scenario C — Date and Last-Modified

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Fri, 27 Nov 2026 11:30:00 GMT
Cache-Control: max-age=120
~~~

**Question:** Is there a contradiction because `Last-Modified` is earlier than `Date`? Can we conclude the stored copy is always fresh for 120 real seconds from the moment the device receives the response?

**Solution:** No contradiction: the resource was modified before the response was generated. `max-age=120` is a cache directive applied under the age/freshness model; you must account for `Date`, `Age`, measurement timestamps, and other conditions rather than naively counting from receipt time.

### Scenario D — Does the Server Header Prove the Version?

~~~http
HTTP/1.1 200 OK
Server: ExampleProxy/3.0
Content-Length: 0

~~~

**Question:** Can we conclude the origin application runs exactly `ExampleProxy 3.0` and has a vulnerability from that release?

**Solution:** No. `Server` is merely self-declared data in the response, which may be altered or hidden by proxies. Check deployment inventory, patch level, and the actual system before drawing conclusions.

### Scenario E — Does User-Agent Authenticate the User?

~~~http
GET /admin HTTP/1.1
Host: api.example
User-Agent: InternalAdminClient/1.0

~~~

**Question:** Because the value says `InternalAdminClient`, can the server skip authentication?

**Solution:** No. Any client can set this string. Access permissions must rely on verified auth and authorization mechanisms, not `User-Agent`.

### Scenario F — HTTP Version Changes

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /health
user-agent: TrainingClient/1.0
~~~

**Question:** Is this an HTTP/1.1 header missing `Host`?

**Solution:** No. This is a logical representation of an HTTP/2 or HTTP/3 field block; the `:authority` pseudo-header carries authority info per protocol rules. Do not impose HTTP/1.1's mandatory start-line/`Host` form onto this representation.

### Scenario G — Trustworthy Time for Auditing

A response passing through a CDN has `Date` at `09:00 GMT`, and the client receives it at `09:08 GMT`; `Age` reports `450` seconds.

**Question:** Should we record that the response was generated at `09:08 GMT` just because that is when the client received it?

**Solution:** No. `Date` relates to message creation time, `Age` estimates cache age, and client receipt time is a separate event. For auditing, use time-synchronized logs and trustworthy infrastructure records, cross-checking cache values per RFC 9111 rules.

## 13. Quick Reading Checklist for the Four Fields

When viewing a request or response in browser developer tools, curl, proxy logs, or a Java HTTP client, ask:

1. **`Host` / `:authority`:** Which protocol does the request use? What target authority is requested? Are there duplicate, malformed, or non-allowlisted hosts/ports? Did a proxy rewrite authority?
2. **`Date`:** Is this **origination** time or **receipt** time? Are clocks trustworthy? Are a CDN/cache and `Age` involved? Is it being confused with `Last-Modified` or `Expires`?
3. **`Server`:** Who could have added/modified this field? Does it describe a proxy or the origin? Is there independent evidence of software/version?
4. **`User-Agent`:** Is the value self-declared or verified by another mechanism? Does application logic depend on it for auth, content negotiation, or bot detection?
5. **Full message context:** Do URL, method, status, `Accept*`/`Content-*`, body, cache, and HTTP version align with your interpretation?

**Bottom line:** `Host` helps HTTP locate the right target yet remains input requiring validation; `Date` is a useful timing signal rather than certified timestamp proof; `Server` and `User-Agent` are self-declared software metadata. Only by reading them alongside request-target, status, representation, proxies, caching, and connection layers can you analyze requests and responses accurately.

## 14. Standards References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): general rules for HTTP fields, target URI, Date/Server/User-Agent, cache-related fields, and request–response semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): `Host` field, origin-form/absolute-form request targets, routing, and invalid request checking.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): `:authority`, pseudo-headers, lowercase field names, and HTTP semantics mapping.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field representation, pseudo-headers, and transport in HTTP/3.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Date`, `Age`, freshness, cache directives, and response age calculation.
- [IANA HTTP Field Name Registry](https://www.iana.org/assignments/http-fields/http-fields.xhtml): look up field names and their corresponding normative documents.
