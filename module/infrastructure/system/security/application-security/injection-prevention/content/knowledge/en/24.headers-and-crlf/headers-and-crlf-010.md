# Proxy Normalization: Harmonizing HTTP Header Interpretation to Prevent CRLF Injection and Security Discrepancies

## 1. Overview

**Proxy normalization** is the practice of **defining, controlling, and verifying how intermediary proxies interpret, normalize, or forward HTTP requests/responses** before data reaches the application or client. In modern systems, a request can traverse **CDNs, WAFs, API gateways, load balancers, reverse proxies, service meshes, and application servers**. Each component has its own HTTP parser, header policies, encoding behavior, and routing rules.

Multiple components may all "comply with HTTP" to some extent yet still **interpret ambiguous or malformed inputs differently**. If the WAF sees a different request from the one the backend uses for authorization, or if the proxy and application server delimit requests differently, attackers can seek ways to **bypass policies, smuggle/mix request content, trigger cache poisoning, or manipulate unintended headers**.

In the **Headers and CRLF** chapter, proxy normalization also connects directly to **CRLF injection**: carriage return `\r` (CR, U+000D) and line feed `\n` (LF, U+000A) act as line delimiters in HTTP/1.x syntax. An untrusted value must never become a **new header line** or alter the header/body section boundary.

This lesson belongs to module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: studying injection vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax; scope includes SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with defenses via parameterization, output encoding, testing, and context-aware configuration. Here, the target interpreter is the **HTTP parser and the proxy/backend chain**, not a SQL interpreter.

**Core message:** It is not "normalize everything as aggressively as possible," but rather **accept only HTTP messages with unambiguous meaning, establish one consistent representation at the trusted boundary, never trust client-claimed proxy headers, and reject ambiguous input before forwarding**.

### Learning Objectives

After this lesson, you can:

1. Explain why proxy, WAF, router, and backend layers can interpret the same request differently.
2. Distinguish **parsing, validation, canonicalization, normalization, and forwarding**.
3. Identify risks involving CRLF, duplicate headers, whitespace, obsolete line folding, `Host`, and framing.
4. Understand **HTTP request smuggling/desynchronization** conceptually without performing exploitation.
5. Build policies for `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host` based on trusted proxy boundaries.
6. Analyze differences between HTTP/1.1 and HTTP/2/HTTP/3, especially under protocol downgrade.
7. Define invariants between **edge → backend** for routes, authentication, cache keys, URLs, and headers.
8. Design tests for parser discrepancies, failure paths, and safe production observability.

## 2. What Does Proxy Normalization Include?

An HTTP reverse proxy typically performs several distinct operations; do not label all of them "sanitize" and assume safety.

| Operation | Meaning | Example | Risk If Misunderstood |
| --- | --- | --- | --- |
| **Parsing** | Converts bytes/frames into message, header fields, and body. | Reading `Host`, `Content-Length`. | Two parsers delimit the message differently. |
| **Validation** | Checks syntax, field constraints, and protocol rules. | Rejecting invalid field-name syntax. | Ambiguous input passes one layer and is reinterpreted by another. |
| **Normalization** | Converts equivalent representations into one uniform form **when permitted**. | Lowercasing header names for lookup; normalizing URLs per contract. | Auto-repairing malformed requests can change meaning or cause canonicalization mismatch. |
| **Canonicalization** | Produces a canonical representation for comparison/signing/cache keys. | Canonical request for signature verification. | Signer and verifier canonicalize differently. |
| **Forwarding** | Builds a new downstream request, controlling headers. | Overwriting `X-Forwarded-Proto` known by edge. | Client-spoofed headers get forwarded as trusted metadata. |
| **Authorization** | Decides whether actor has permission for path/resource/action. | Checking tenant and scope. | Normalized headers do not automatically grant permission. |
| **Output encoding** | Keeps data from breaking response header/body syntax. | API setting `Location` instead of raw HTTP strings. | CR/LF in data gets treated as a new header. |

### 2.1. Proper Normalization Is Not "Fix Everything You See"

Two headers may differ in casing while sharing the same HTTP field name:

~~~http
X-Request-ID: abc123
x-request-id: abc123
~~~

HTTP field names are **case-insensitive**. However, a request containing **two `X-Request-ID` fields at once** raises a different issue from a single field: the application must decide **whether repetition is allowed**.

A proxy must not arbitrarily pick first/last or concatenate values if the field's contract forbids it. **Preserving non-ambiguity matters more than repairing every malformed request into something seemingly valid.**

### 2.2. Normalization Must Never Silently Alter Authorization

If the proxy matches `/admin` while the backend—after decoding/routing—resolves a different path, edge and backend are not checking the **same resource**. If the cache uses one authority while the app uses another, cache keys and returned content can cross tenants.

A sound policy explicitly specifies **which representation is the source of truth** at each boundary: request target, hostname, identity, client IP, protocol, and message body length.

## 3. Proxy Chains and Trust Boundaries

Example architecture:

~~~mermaid
flowchart TD
    C["Client / Internet"] --> E["CDN / edge proxy"]
    E --> W["WAF / API gateway"]
    W --> L["Load balancer / reverse proxy"]
    L --> B["Application server"]
    B --> S["Business service / database"]
    E -. "Decides framing and normalizes" .-> R1["Edge policy"]
    W -. "Checks route and request" .-> R2["WAF policy"]
    L -. "Generates trusted proxy metadata" .-> R3["Proxy trust policy"]
    B -. "Authn, authz, and input validation" .-> R4["Application policy"]
~~~

There are at least four trust boundaries:

- **Client → edge:** every request field and request target can be influenced by the sender; only real connection/TLS data observed at the edge may serve as connection metadata.
- **Edge → gateway/WAF:** determine which headers the edge is allowed to modify, and verify it is genuinely a trusted upstream.
- **Proxy → application:** the application trusts only proxy metadata **overwritten by a trusted proxy**, never trusting a header name on its own.
- **Application → downstream:** fields that passed through proxies remain business data requiring schema, permissions, encoding, or parameter binding at each sink.

### 3.1. Required System Invariants

~~~text
For every accepted request:

  edge.method        == backend.method
  edge.authority     == backend.authorized_authority
  edge.route         == backend.authorized_route
  edge.body_boundary == backend.body_boundary
  edge.policy_input  represents the same request as backend_input

  proxy_metadata is set only by trusted proxy hops
  response_headers are produced by safe header APIs
~~~

This is **consistency pseudocode**, not an HTTP protocol or algorithm. If an input makes it impossible to guarantee these invariants, the safe choice is to **reject the request**, rather than guessing how the backend might interpret it.

### 3.2. How Many Parsers Are in a Chain?

The actual number of layers can exceed the diagram: TLS terminators, CDN caches, proxy-protocol handlers, service-mesh sidecars, framework middlewares, and web-server runtimes each have their own parsers. When assessing flaws, examine the **topology and exact deployed versions**, never relying on an assumption like "Nginx/Envoy/Node always does X."

## 4. CRLF and HTTP/1.x Syntax

In text-based HTTP/1.1, header fields are laid out as lines separated by **CRLF** bytes. A blank line separates the header section from the message body.

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Cache-Control: no-store

Hello
~~~

In this illustration, displayed lines are separated by CRLF in wire format; Markdown does not directly show `0D 0A` bytes.

### 4.1. What Is CRLF Injection?

If an application builds a raw response string by concatenating an untrusted value:

~~~javascript
// DANGEROUS SAMPLE CODE, DO NOT USE:
const responseText =
  "HTTP/1.1 302 Found\r\n" +
  "Location: " + userProvidedDestination + "\r\n" +
  "Content-Length: 0\r\n\r\n";
~~~

then an input containing **actual CR/LF characters** can cause the parser to recognize extra new lines. Consequences depend on where bytes are written and the parser/connection: **HTTP response splitting, header injection, cache poisoning, or misinterpreted response streams**.

**Defense:** never concatenate raw HTTP headers; use framework/server APIs that emit headers with value validation, while validating URLs and each field's data contract.

### 4.2. Percent-Encoding Is Not CRLF at Every Layer

The text string:

~~~text
%0d%0a
~~~

differs from **actual CR LF bytes**. If present in a URL query, it may be decoded into CR/LF by a URL parser or framework **before** the value enters a response header.

For values from a query:

~~~text
raw query bytes -> URL decoding -> string -> header API
~~~

If the string is checked **before decoding** while the **post-decode** value is used to build a header, the two steps are inspecting different representations. **Parse once per protocol, then validate the final value for the sink.** Never apply repeated decoding not specified by the contract.

### 4.3. Not Every String with `\r\n` Characters Contains Control Characters

In code/docs, the literal string `\r\n` may be written to illustrate two control bytes. If the actual input contains four characters—backslash, `r`, backslash, `n`—that is **not** CRLF on the wire. Risk arises only if some layer interprets or decodes it into control characters and passes them to a sink permitting line syntax.

### 4.4. HTTP/2 and HTTP/3 Do Not Use HTTP/1.1 CRLF Header Lines

HTTP/2 and HTTP/3 transmit headers as **frames and header field blocks**, not request lines + CRLF lines like HTTP/1.x. Yet if a gateway **translates H2/H3 into H1** or passes field values into an API emitting H1 bytes, **control characters and representation discrepancies** must still be controlled.

Do not assume "since we use H2, header injection is gone," especially when the backend still speaks H1.

## 5. HTTP Field-Name, Field-Value, and Whitespace

HTTP defines grammars for field names and field values. A proxy must check syntax **according to the exact protocol version** at the point of receiving the request.

### 5.1. Field Names Are ASCII Tokens, Matched Case-Insensitively

Example:

~~~http
X-Trace-Id: a1
x-trace-id: b2
~~~

These two lines share the **same field name** under case-insensitive lookup. A parser must not treat them as two distinct header types just because of casing; instead, it must apply **duplicate field policy** to both values.

Field names containing whitespace, misplaced colons, or characters outside token grammar must be handled per protocol rules. Never turn arbitrary Unicode, spaces, or underscores into a valid name via ad-hoc substitution.

### 5.2. Whitespace Before the Colon

Example form to reject in HTTP/1.1 requests:

~~~http
Host : app.example.test
~~~

Whitespace between field name and colon violates request header field syntax. A server/proxy receiving this request must follow HTTP rules; **never accept a state where the WAF treats it as a different header while the backend trims whitespace and uses it as `Host`**.

Safe edge policy generally **rejects malformed fields**, rather than "repairing" them to pass downstream with altered meaning.

### 5.3. Optional Whitespace in Values

HTTP permits OWS (optional whitespace) around certain elements in field representations. However, **blanket trimming** may be unsuitable for every field, particularly when the app relies on signatures, cookies, or fields where whitespace is significant.

Separate:

- **Protocol syntax:** parser follows HTTP rules accurately.
- **Specific field contract:** application decides whether whitespace is permitted.
- **Canonicalization for signatures/caching:** signer and verifier apply the exact same defined rules.

Never use `value.trim()` as a general "header injection filter"; it does not replace CR/LF validation and can mask anomalous data.

### 5.4. Obsolete Line Folding (obs-fold)

Some older HTTP/1.x forms allowed continuation lines starting with SP or HTAB (obs-fold). Modern rules **forbid senders from generating obs-fold** in HTTP messages in the traditional manner; servers/proxies must handle incoming messages per HTTP semantics/framing, either rejecting or converting to space in specific situations.

For security proxies, **reject requests containing obs-fold/ambiguous folding** instead of letting downstream backends decide independently. Avoid cases where the WAF sees one value, the backend merges another, or one layer treats the continuation as a new field.

## 6. Duplicate Headers: No Single Merge Rule Fits All

Not all repeated headers share the same semantics. Some fields use list syntax or multiple valid instances; some are designed as singletons; some need special handling.

| Field | Risk If Ambiguously Repeated | Suggested Policy Decision |
| --- | --- | --- |
| `Host` (HTTP/1.1) | Selects different virtual host/cache key. | **Reject** requests missing or having multiple `Host` violating H1 rules. |
| `Content-Length` | Different framing between proxy/backend. | **Reject ambiguity**; strict policies typically reject duplicates. |
| `Transfer-Encoding` | Framing mismatch with `Content-Length`/hops. | Enforce protocol framing rules and reject ambiguity. |
| `Authorization` | Auth layer reads one credential, backend reads another. | Accept only exact contract structure; reject duplicates. |
| `X-Forwarded-For` | Hop list spoofed by client. | Never trust from client; proxy manages chain per trusted hops. |
| `X-Forwarded-Proto` | App thinks connection is HTTPS while edge sees HTTP. | Edge overwrites from trusted connection metadata. |
| `Cookie` | Duplicate names/ordering can cause session mismatch. | Parse per cookie contract; reject ambiguity for auth-sensitive values. |
| `Set-Cookie` (response) | Multiple cookies have independent meanings. | **Never comma-join** into a single generic field. |
| `Cache-Control` | Directives can combine per HTTP grammar. | Normalize per protocol; resolve conflicts explicitly. |

### 6.1. Both "Keep First Value" and "Keep Last Value" Can Be Dangerous

Example request with two `Authorization` headers:

~~~http
Authorization: Bearer token-a
authorization: Bearer token-b
~~~

One layer may pick the first value and another the last. If one layer authorizes while the other selects a different account/context, this creates an **authentication/authorization discrepancy**. Safe policy for actor-identifying fields is to **reject ambiguous requests** rather than arbitrarily picking first/last.

**Never use real token values in test fixtures.**

### 6.2. Comma-Joining Is Not a Universal Solution

Under HTTP field semantics, certain headers have list syntax and may combine when rules permit. However, **`Set-Cookie` must not be combined like ordinary lists** and certain singleton headers must reject duplicates.

Even when a field has list syntax, proxy and backend still need the **same parser/normalization contract**. Never blindly run `headers.join(",")` and claim all headers are canonicalized.

### 6.3. Header-Case Normalization Must Happen Before Duplicate Checking

If code checks field names using case-sensitive comparison, `X-Role` and `x-role` may be treated as distinct. HTTP field names are case-insensitive; thus security checks must inspect **canonical field names** per HTTP parser and duplicate policy.

## 7. CRLF Normalization and Response Splitting Across Layers

A request might be decoded at the edge, reformatted at the gateway, and eventually feed into response `Location` or `Content-Disposition`.

~~~mermaid
flowchart TD
    A["Client sends URL/query/header value"] --> B["Proxy HTTP parser"]
    B --> C["URL parser or middleware decodes"]
    C --> D["Application builds response header"]
    D --> E{"Header API checks CR/LF and contract?"}
    E -->|"No"| F["Data may be interpreted as header syntax"]
    E -->|"Yes"| G["Emits valid header field without raw line assembly"]
    F --> H["Response splitting / cache poisoning (stack-dependent)"]
~~~

### 7.1. Do Not "Delete CRLF and Keep Everything Else"

Anti-pattern example:

~~~javascript
// NOT RECOMMENDED: masks bad input and still produces a new value.
const destination = raw.replace(/\r|\n/g, "");
response.setHeader("Location", destination);
~~~

This can turn a malformed URL into **a different destination** or erase attack signals. When there is no valid use case for control chars in a field, **reject the data** rather than silently altering it with unpredictable semantics.

### 7.2. Header APIs and Per-Field Validation

An API like `response.setHeader(name, value)` in a modern runtime usually checks field names/values to stop dangerous CRLF characters. Yet that **does not replace** field-specific validation: `Location` must be a policy-valid URL, `Content-Disposition` needs proper filename syntax, `Cache-Control` must not be arbitrarily chosen by clients, and `Set-Cookie` needs a proper cookie serialization tool.

### 7.3. CRLF in HTTP Request Headers

Proxies must reject requests with invalid field syntax or attempts to inject raw newlines into values per active parser rules. If hops interpret line boundaries differently, a value can turn into **another field** or another request boundary.

Never manually assemble raw HTTP request segments from untrusted input expecting the proxy to "normalize it for you"; every hop must enforce proper grammar and reject ambiguity.

## 8. HTTP Message Framing: `Content-Length` and `Transfer-Encoding`

One of the most severe issues between proxies is **two HTTP parsers disagreeing on message body boundaries**. This underlies several forms of **HTTP request smuggling/desynchronization**.

### 8.1. Two Framing Mechanisms in HTTP/1.1

In HTTP/1.1, some requests determine body length via **`Content-Length`**, whereas `Transfer-Encoding: chunked` uses chunked transfer coding.

If a front-end and back-end process `Content-Length`, `Transfer-Encoding`, or a malformed message **inconsistently**, they can disagree on where the request ends. Part of the bytes from one request may be interpreted by one layer as the **next request**, while the other layer treats them as the body of the current request.

### 8.2. No Exploit Payload Is Needed to Understand the Risk

~~~text
Client bytes
    |
    v
Front-end parser: request A has length X
    |
    v
Back-end parser: request A has length Y
    |
    v
If X != Y:
  request boundaries are no longer synchronized
~~~

This is a **conceptual model**, not a request to send to external systems. In defensive testing, prefer isolated fixtures and verify the edge **rejects ambiguous framing headers**.

### 8.3. Safe Decisions

- Reject malformed/multiple `Content-Length` or requests with framing ambiguity under a strict policy.
- Never accept both `Transfer-Encoding` and `Content-Length` in untrusted requests by "letting the backend choose." Under HTTP/1.1 semantics, `Transfer-Encoding` takes precedence in defined cases, yet the combination remains an anomaly requiring anti-smuggling handling; **early rejection** is a sound edge policy.
- Permit only protocol-valid transfer codings and ordering; never ignore unknown values and forward anyway.
- Never forward a message that parsed with errors or was only partially repaired.
- Enforce request-body size, timeout, and connection-reuse limits per security/availability policy.
- Test **both front-end and back-end** whenever upgrading parsers/proxies.

### 8.4. Duplicate `Content-Length` Should Not Be Arbitrarily Collapsed

Some specs permit recipients to handle identical duplicate `Content-Length` values deterministically. However, if the goal is **edge proxy safety**, choosing to **reject duplicate framing fields** avoids many mismatches. Crucially, **all layers must share the same policy** with no parser leniency opening divergent boundaries.

## 9. HTTP/2, HTTP/3, and Protocol Downgrade

HTTP/2 uses header field blocks and **pseudo-headers** like `:method`, `:scheme`, `:authority`, and `:path`. HTTP/3 uses a similar mechanism over QUIC. Rules for field names, connection-specific fields, and framing differ from HTTP/1.1.

### 9.1. Translating H2/H3 to H1 Is Not Plain String Conversion

A gateway may receive H2 at the edge and forward requests as H1 to the application server:

~~~text
Client HTTP/2 headers + DATA frames
           |
           v
Gateway parses H2 semantics
           |
           v
Gateway generates HTTP/1.1 request bytes
           |
           v
Backend parses H1 semantics
~~~

The gateway must construct a **valid H1 request with a single authority, a single body boundary, and clear field semantics**. Never "copy nearly verbatim" disallowed fields or pseudo-headers as raw text.

### 9.2. Differences Worth Reviewing

| Topic | HTTP/1.1 | HTTP/2 / HTTP/3 | Risk During Gateway Translation |
| --- | --- | --- | --- |
| Header representation | Field lines using CRLF | Header blocks/frames | Newlines/control chars must not be emitted into H1 headers. |
| Authority | `Host` header | `:authority` pseudo-header, plus matching Host rules | Backend picks a different hostname from edge. |
| Message body | `Content-Length`/`Transfer-Encoding` framing | DATA framing and content-length rules | Gateway generates conflicting H1 framing. |
| Connection-specific fields | Some hop-by-hop semantics | Connection-specific fields forbidden in H2/H3 | Proxy forwards invalid fields. |
| Transfer encoding | `Transfer-Encoding` with HTTP/1.1 rules | H2/H3 forbid H1-style `Transfer-Encoding`; `TE` restricted by protocol | Mismatch upon downgrade. |
| Field name casing | Case-insensitive | Lowercase requirement in H2/H3 | Validator and backend handle differently. |

### 9.3. Do Not Assume "H2 in Front Automatically Protects the Backend"

Even when the edge accepts compliant H2/H3, downgrading can produce malformed H1 if the gateway has bugs or differing config. Test **every deployed protocol/hop pair**, not just client → edge. Conversely, do not claim every downgrading gateway is vulnerable: the issue is **ambiguous content or inconsistent translation**.

## 10. `Host`, `:authority`, and Virtual-Host Routing

The `Host` header in HTTP/1.1 and `:authority` pseudo-header in HTTP/2/3 specify target authority per protocol rules. They affect **routing, tenant selection, absolute URL generation, cookie domain policy, cache keys, and access control**.

### 10.1. `Host` Is Client Input, Not an Application Constant

Anti-pattern example:

~~~javascript
// AVOID: Host can come from an external request.
const resetUrl = "https://" + req.headers.host + "/reset/" + token;
~~~

If the server puts an unchecked `Host` into password-reset emails or redirects, **Host header injection / link poisoning** can occur. If the proxy routes by one hostname while the app builds URLs from another, consistency breaks.

**Solution:** use a **trusted configured public origin** for the application and validate request authority at the edge; never use raw `Host` to build sensitive URLs.

### 10.2. Authority Policy

- At the edge, accept only hosts/authorities matching served virtual hosts.
- Reject missing, duplicate, malformed hosts, or conflicts with `:authority` per protocol rules.
- Normalize hostname/port with a standard URL/HTTP parser; check an **exact origin/host allowlist**, never regex `includes`.
- If the reverse proxy rewrites `Host` for the backend, the backend needs the **trusted public origin** from config or authenticated proxy metadata.
- If a multi-tenant system uses hostnames to identify tenants, **tenant mapping and authorization** must be enforced at the backend—not solely trusted from host text.
- Using `Host` or `:authority` for routing does not make URLs in `X-Forwarded-Host` automatically trustworthy.

### 10.3. `Host` and Forwarded Host Are Two Separate Channels

`X-Forwarded-Host` typically describes the host the client sent prior to a proxy. If clients can supply this header and the app trusts it over the edge's actual `Host`/authority, the app may use a **spoofed value** to build links or pick tenants.

**Trust forwarded host only when a trusted proxy actively overwrites it with a validated value**, and the backend cannot be reached directly bypassing the proxy.

## 11. `Forwarded` and `X-Forwarded-*` Are Origin-Attributed Metadata, Not Self-Proving Evidence

A proxy can add metadata for the backend:

- `Forwarded` (RFC-standardized header for hop information).
- `X-Forwarded-For`: list of IP addresses across hops.
- `X-Forwarded-Proto`: protocol observed by the trusted proxy.
- `X-Forwarded-Host`: hostname seen before a proxy.
- `X-Real-IP`: common non-standard header defined by systems.
- `X-Original-URL` / `X-Rewrite-URL`: non-standard headers sometimes used by middleware as routing overrides.

**A header name does not prove the sender is a proxy.** Internet clients can send identically named fields unless the edge actively strips/overwrites them.

### 11.1. Spoofed Client IP

~~~http
X-Forwarded-For: 203.0.113.99
~~~

This is merely an illustrative text value for `X-Forwarded-For`, not proof that `203.0.113.99` is the real client. If the backend reads this header directly for rate limits, IP allowlists, or audit attribution without knowing trusted hops, callers can claim another address.

### 11.2. Multi-Hop Chains Require Explicit Resolution Rules

~~~text
Client -> Trusted Proxy A -> Trusted Proxy B -> Backend
~~~

An XFF chain can contain multiple addresses; determining the "client address" must start from the **actual peer address of the final connection**, verify each proxy hop against **trusted proxy CIDRs or an explicit list**, and walk backward using a defined algorithm. Never assume the **first element** is always the client if clients can prepend initial XFF values.

### 11.3. Overwriting Metadata at the Trust Boundary

At the **first internet-facing edge**, if no trusted upstream proxy sits in front of it:

1. Ignore/strip all client-supplied forwarded metadata.
2. Generate `X-Forwarded-For` from the observed remote peer address.
3. Generate `X-Forwarded-Proto` from actual TLS/connection state.
4. Generate forwarded host from a validated host.
5. Forward over connections/backends reachable only by trusted proxies.

If a **trusted CDN or load balancer sits in front**, the internal edge must configure the trusted peers list and original-client-IP extraction according to the **upstream contract**. Never copy an assumption like "trust all `X-Forwarded-For`" across different architectures.

### 11.4. Path-Override Headers Are Especially Dangerous

Some frameworks or rewrite middlewares interpret `X-Original-URL`, `X-Rewrite-URL`, or similar headers to pick routes instead of the actual request target. If the WAF/edge checks the normal path while the backend trusts a client-sent path override, authorization can be bypassed.

Therefore:

- Never enable routing overrides without a business requirement.
- Strip untrusted path-override headers at the edge.
- WAF and backend must evaluate the **same canonical route identity**.
- Never let user-controlled headers select a different API handler without allowlists/authz.

## 12. Path, Query, and Percent-Decoding: One URL Can Become Two Routes

Proxies typically inspect the **request target** to route or enforce ACLs, while the backend/framework may have its own router. Layers can differ in:

- Percent-encoded characters and decode counts.
- Dot segments (`.`, `..`) and path normalization.
- Repeated slashes, trailing slashes, and case sensitivity.
- Semicolon/path parameters or matrix parameters depending on framework.
- UTF-8 decoding, malformed percent sequences, or Unicode normalization.
- Duplicate query parameters, empty values, and delimiter interpretation.
- Absolute-form vs. origin-form request targets in applicable HTTP contexts.

### 12.1. Do Not "Decode Repeatedly Until No `%` Remains"

Percent-encoded characters in a URL can turn into slashes or dots after decoding. A proxy may route on raw paths while the backend routes on decoded paths. If both use differing logic, a path considered public by the edge can resolve to a **protected resource** at the backend.

**Rule:** define the parser and canonicalization contract per hop, and **reject ambiguous representations**. Never loop decoding until "nothing changes."

### 12.2. Query Values Are Data, Not Raw Headers

If a query contains text resembling CRLF or a header name, it must remain a **query value**. Risk arises if the app reads the post-decode value and puts it into `Location`, `Set-Cookie`, or another response header without validation.

### 12.3. Routing Authorization Must Match the Actual Executed Backend Route

If the edge blocks `/admin` while the backend decodes/normalizes a different input into `/admin`, the defense checked the wrong target. Good architecture should:

- Enforce **backend router/auth middleware** checks on the real resource object;
- Unify the route representation passed across hops;
- Reject ambiguous paths rather than relying on an edge regex alone;
- Test acceptance/rejection at both proxy and backend.

## 13. Header Name Collisions: Hyphens, Underscores, and CGI/WSGI Environments

Some reverse proxies/frameworks convert HTTP header names into **environment variables or object keys**. For example, runtimes following CGI-like conventions may convert hyphens into underscores and add prefixes.

If one layer distinguishes two field names while another **maps them to the same name**, a **header collision** can occur.

### 13.1. Conceptual Example

~~~text
External header: X-Auth-Token
External header: X_Auth_Token

Layer A: treats as two different names
Layer B: may map both to HTTP_X_AUTH_TOKEN
~~~

This is stack-dependent; **do not claim every parser equates hyphens and underscores**. Yet if the backend reads `HTTP_X_AUTH_TOKEN` for authorization, the edge must guarantee **no client-sent alias** slips past filters.

### 13.2. Anti-Collision Policy

1. Define a canonical set of field names permitted by the application.
2. Reject invalid field names and alias forms the backend might treat ambiguously.
3. Never trust client-sent auth/identity headers; have the edge strip/overwrite properly.
4. Verify how HTTP headers map across gateways, WSGI/CGI/servlet/Node frameworks on your exact versions.
5. Test case variants, underscores, and duplicate field names across the real path.

Especially for names like `X-User-ID`, `X-Role`, or `X-Authenticated-User`, a collision can corrupt **identity context**; never use headers to carry identity unless issued exclusively by a trusted proxy with the backend isolated from direct access.

## 14. Cache Poisoning: Cache Keys Must Align with Generated Content

A CDN/proxy cache typically stores responses under a **cache key** containing authority, path, query, and configured header variants. The backend may generate content using other values. If an uncontrolled value **influences the response while missing from the cache key**, content can be reused out of scope.

~~~text
CDN cache key:     https://app.example.test/products/42
Backend response:  content built using client-sent
                   X-Forwarded-Host
Result:            cache key fails to represent actual content
~~~

This is a **discrepancy model**, not a claim every CDN config is flawed. Impact depends on response cacheability, authorization, tenant mapping, and whether the backend actually uses that field.

### 14.1. Defenses

- At the entry point, never let client-supplied `X-Forwarded-Host` influence canonical host/tenant.
- Cache keys must distinguish every dimension the response actually depends on; manage `Vary` properly.
- For personal data, use `private` or `no-store` cache policies per sensitivity.
- Test two users/tenants and different hostnames; confirm **no cross-tenant cache mix-up** occurs.
- Changes to URL normalization/cache key rules require regression tests: do rewritten paths/slashes/queries still represent the exact same resource?

### 14.2. Normalization Can Alter Cache Semantics

A CDN update might start merging two URLs by canonicalizing queries/paths while the app still treats them as distinct URLs. Then **cache key collision** can happen even if parsers have zero CRLF bugs. Cache normalization and business routing must share the **same contract**.

## 15. Header Identity, Authentication, and Authorization

Some systems use a gateway to authenticate users and pass identity to backends via internal headers like `X-Authenticated-User` or `X-Tenant-ID`.

### 15.1. When Can Identity Headers Be Trusted?

1. The gateway authenticated the actor using an approved standard mechanism.
2. The backend accepts requests exclusively from the trusted gateway, blocking direct Internet client connections to backend ports.
3. The gateway strips incoming client-sent identity headers **before adding its own**.
4. No alias/collision exists causing the backend to read the wrong header name.
5. The backend enforces **actor + tenant + resource + action** authorization in business logic.
6. Audits distinguish authenticated identity from request-supplied hint data.

~~~text
Internet client: X-Authenticated-User: admin
        |
        v
Gateway: strip client identity -> authenticate actor
        |
        v
Gateway-owned identity -> protected backend
        |
        v
Backend verifies tenant/resource authorization
~~~

If a gateway forwards client-sent headers and the backend treats them as SSO identity, that is a **trust-boundary violation**, requiring no CRLF to occur.

### 15.2. Client IP and Rate Limiting

`X-Forwarded-For` does not prove IP on its own. Rate limiters must use peer IP/trusted proxy chains or authenticated principals; never blindly read the **first element** in an XFF chain. NAT, CDNs, VPNs, and IPv6 privacy addresses also mean IP is not a unique user identity.

## 16. Designing a Strict Entry-Point Policy

At the edge, defensive policy should favor **rejecting malformed/ambiguous requests** over guessing repairs and forwarding.

| Component | What to Require |
| --- | --- |
| HTTP parser | Reject malformed request lines, field names/values, and invalid header syntax. |
| Duplicate fields | Per-field policy; reject ambiguous `Host`, `Authorization`, framing. |
| Framing | Reject `Content-Length`/`Transfer-Encoding` ambiguity before reaching backend. |
| Resource bounds | Header bytes/count/length, body bytes, timeouts, concurrency limits. |
| Authority | Confirm host/origin in allowlist; handle `Host`/`:authority` conflicts per protocol. |
| Proxy metadata | Strip/overwrite proxy-owned fields on trusted connections. |
| Routing | Edge and backend agree on canonical target; disallow client path overrides. |
| Deployment | Only trusted proxies can touch backend via network ACL/mTLS per threat model. |
| Observability | Record error category/counts without logging tokens, cookies, or full requests. |

### 16.1. Direct vs. Multi-Proxy Topologies Differs

~~~text
A. Client -> Nginx edge -> Backend
B. Client -> CDN -> Load balancer -> Nginx -> Backend
~~~

In A, Nginx observes the client peer directly. In B, the peer address Nginx sees may be the load balancer; read client IP from forwarded metadata **only if the preceding hop is authenticated per trusted config**. A hardening config for A **cannot be blindly copied to B**.

## 17. Nginx Example: Overwriting Metadata at a Direct TLS Edge

The snippet below **illustrates a server with a fixed public origin**, assuming Nginx terminates HTTPS directly from the Internet and the backend sits on a private network. It is **not a complete production config**; TLS certificates, upstreams, default-server blocks, parser/framing policies, and resource limits must be configured separately.

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    location / {
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;

        # Direct edge: use observed peer address.
        proxy_set_header X-Forwarded-For $remote_addr;

        # Strip metadata that should not be forwarded to backend.
        proxy_set_header Forwarded "";
        proxy_set_header X-Original-URL "";
        proxy_set_header X-Rewrite-URL "";

        proxy_pass http://app_backend;
    }
}
~~~

**Points to note:**

- `app_backend` must be defined within a trusted deployment with **no public bypass path**.
- Fixed `Host`/`X-Forwarded-Host` suits **a single public hostname**. Multi-tenant/custom domains must use validated mappings.
- If Nginx sits behind a CDN, `$remote_addr` may be the CDN IP; configure a separate real-client-IP/trusted-hop policy.
- Verify the behavior of `proxy_set_header ... ""` and other directives on your exact Nginx version.
- This snippet does not automatically guarantee Nginx/backend alignment on H2→H1 downgrades, duplicate `Host`, or malformed framing; test those paths separately.

### 17.1. Caution When Appending to the XFF Chain

~~~nginx
# Do not copy directly to an internet edge if the backend
# trusts the first XFF element regardless of source:
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

`$proxy_add_x_forwarded_for` has valid use cases in properly designed chains. The risk is **a proxy appending to a spoofable client header** while the backend fails to distinguish trusted/untrusted hops. Never assess safety from a single config line; evaluate **both topology + backend resolver**.

## 18. Node.js Example: Building Redirect Headers from a URL Contract

A backend may accept `returnTo` from a query after login. It must never use the raw value to build `Location` or construct absolute URLs from raw `Host`/`X-Forwarded-Host`.

~~~javascript
const PUBLIC_ORIGIN = "https://app.example.test";
const ALLOWED_ROUTES = new Set(["/", "/account", "/orders"]);

function parseReturnPath(raw) {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > 1024) {
    throw new TypeError("Invalid return path");
  }

  // Reject controls before URL parsing: WHATWG URL parsers can
  // remove/normalize tabs or newline characters in some inputs.
  if (/[\u0000-\u001F\u007F]/.test(raw)) {
    throw new TypeError("Control characters are not allowed");
  }

  let url;
  try {
    url = new URL(raw, PUBLIC_ORIGIN);
  } catch {
    throw new TypeError("Malformed URL");
  }

  if (url.origin !== PUBLIC_ORIGIN ||
      !ALLOWED_ROUTES.has(url.pathname) ||
      url.username !== "" ||
      url.password !== "") {
    throw new TypeError("Disallowed return destination");
  }

  return url.pathname + url.search + url.hash;
}

function redirectAfterLogin(res, requestedReturnPath) {
  const location = parseReturnPath(requestedReturnPath);

  res.statusCode = 303;
  res.setHeader("Location", location);
  res.setHeader("Cache-Control", "no-store");
  res.end();
}
~~~

In this example:

- `PUBLIC_ORIGIN` is **trusted config**, not incoming `Host`.
- URL parser validates scheme/origin/route; caller handles errors as 4xx without raw fallback.
- HTTP runtime's `setHeader` emits the header rather than concatenating raw `HTTP/1.1 ...\r\n` bytes.
- If the query contained URL-decoded CRLF, it cannot match an allowlisted route and the runtime also checks field values.
- The destination page must still validate its own query/hash and enforce authorization.

**Important:** This code runs **after the HTTP parser receives the request**. It **does not solve** request smuggling or duplicate-header mismatches between proxy and Node; protect at the edge upfront.

### 18.1. Response Headers Require Field-Type Serializers

A download filename needs `Content-Disposition` with proper `filename`/`filename*` encoding; cookies need an API emitting `Set-Cookie`; `Location` needs URL policy. Do not build all of them via concatenation:

~~~javascript
// AVOID: field value unchecked against grammar.
res.setHeader(
  "Content-Disposition",
  "attachment; filename=" + filenameFromUser
);
~~~

Use a verified `Content-Disposition` serializer, control basename/length/control chars, and never let filenames serve as unchecked filesystem paths. Runtime CRLF blocking **does not prove** valid field syntax or filename safety.

## 19. Response Headers and Ownership

Responses traverse proxies in the reverse direction. CDNs, gateways, and apps can all add or modify security headers.

| Response Header | Required Owner / Contract | Risk If Ambiguous |
| --- | --- | --- |
| `Location` | Redirect policy, scheme/origin/path validation | Response splitting, Host poisoning, open redirect. |
| `Set-Cookie` | Cookie API, domain/path/SameSite/flags | Malformed syntax, lost cookies when proxy merges lines. |
| `Content-Disposition` | Filename serializer, length/charset policy | Header injection, filename confusion. |
| `Content-Type` | Server handler/MIME allowlist | Browser interprets response differently than expected. |
| `Cache-Control` | Data classification/caching owner | Private responses enter public caches. |
| `Access-Control-Allow-Origin` | CORS policy | Uncontrolled Origin reflection with credentials. |
| `Content-Security-Policy` | Organization-managed security policy | Duplicate/conflicting policies, unintended script permissions. |
| `Strict-Transport-Security` | HTTPS deployment owner | Inconsistent policy across hosts/proxies. |
| `X-Request-ID` | Trusted tracing owner | Raw client value causes log forging/wrong correlation. |

### 19.1. `Set-Cookie` Is Not Arbitrarily Combinable

A response may require **multiple `Set-Cookie` instances**. Never merge them into one comma-separated header like ordinary list-valued fields. Use a cookie serializer compliant with your HTTP/runtime version and preserve `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` attributes per policy.

### 19.2. CORS Is Not Authentication

`Origin` is sent by browsers in specific contexts; non-browser clients can send arbitrary values. CORS checks do not replace authentication/authorization. Never reflect all Origins alongside `Access-Control-Allow-Credentials: true` without an allowlist and matching risk model.

### 19.3. Avoid Multiple Layers Independently Deciding the Same Policy

If CDN, reverse proxy, and app all modify `Cache-Control` or CSP without clear ownership, the final response can differ from expectations. Verify the **final fields received by the browser/client**, not just one layer's config.

## 20. HTTP Signatures and Canonical Requests

Some APIs sign requests with HMAC/signatures. Then **canonicalization** becomes part of the security protocol: signer and verifier must agree on how method, path, query, authority, selected headers, and payload are represented.

~~~text
Signer canonicalization:    representation A
Proxy rewrite/normalization
Verifier canonicalization:  representation B

If A != B:
  signature may fail or create a policy mismatch
~~~

### 20.1. Do Not Invent a "Trim Every Header" Algorithm for Signature Verification

- Use the **canonicalization spec matching the protocol** and version, rather than inventing global rules.
- Define exactly **which fields are signed**, plus duplicate and whitespace handling.
- Never silently mutate signed request components after verification if the backend uses different semantics.
- If rewrites are unavoidable, signing/verification must recognize the rewrite boundary or re-sign at a trusted hop by design.
- Reject ambiguity in fields carrying credentials, authority, or signatures.
- Test signing/verification with valid, malformed, and multi-hop/multi-protocol requests.

**Normalization can lose data:** some signed fields carry byte-level semantics; arbitrarily stripping SP/HTAB can break signatures. Choose parsers and canonicalization per **specific protocol**, not one sanitizer for all headers.

## 21. CDN, WAF, and Backend Must Inspect the Same Route Identity

The WAF may apply rules to path/Host after its own normalization; the backend router may interpret differently if decoding, rewrites, or path-override headers follow different policies.

~~~text
Edge/WAF path:      /public/<encoded-segment>
Backend route:      /private/<resource>  (after differing transform)

Edge checks public; backend executes protected handler.
~~~

This is a **risk model**, not claiming a specific input bypasses a given WAF product.

### 21.1. Invariants to Verify

- Edge and backend agree on **canonical method, authority, and route identity**.
- If the gateway enforces authz, check against the exact target the backend will execute.
- Strip `X-Original-URL`/`X-Rewrite-URL` or route-override fields from clients if the backend does not intentionally support them.
- If rewrites are valid, document pre/post-rewrite policies and test both.
- Backend always performs **direct authorization on actor, resource, and action**.

### 21.2. WAF Is a Supplemental Layer

A WAF cannot replace schema validation or parameterized APIs in SQL, HTML, shell, LDAP, and XPath. Nor can it fix parser mismatches if the WAF itself and the backend use differing grammars/decoding. Normalization must be designed **across the entire path**, not just in the WAF.

## 22. Header Ownership Matrix: Who Decides Which Field?

A vital artifact when implementing proxy normalization is a **per-hop header ownership table**, rather than generic advice like "strip all unknown headers."

| Header / Group | Can Internet Sources Send It? | What Must Edge/Gateway Do? | What Can Backend Trust? |
| --- | --- | --- | --- |
| `Host` / `:authority` | Yes per protocol | Parse, verify host and vhost, reject ambiguity | Authority verified by edge per topology. |
| `Content-Length` / `Transfer-Encoding` | Yes per framing rules | Reject invalid/ambiguous framing; build valid downstream request | Framing from trusted upstream parser. |
| `Authorization` | Yes if API uses bearer/basic tokens | Forward/verify per design, reject ambiguous duplicates | Credential verified by auth subsystem. |
| `Forwarded`, `X-Forwarded-*` | Syntactically spoofable | Strip/overwrite from connection and trusted hops | Metadata with provenance from trusted proxy. |
| `X-Authenticated-User` | Spoofable | Strip before adding verified identity | Identity verified by gateway, not raw user text. |
| `X-Original-URL` / `X-Rewrite-URL` | Spoofable | Reject/strip when no use case exists | Not used to bypass canonical router. |
| `Cookie` | Yes | Never mint identity outside auth policy | Cookie/session verified by parser/auth layer. |
| `Origin` | Sendable; non-browsers can spoof | Forward per CORS policy | CORS hint, not actor identity. |
| `Accept-Language`/`Accept-Encoding` | Yes | Parse semantics accurately, bound variants if needed | Used for content negotiation, proper cache key. |
| `Traceparent`/`X-Request-ID` | Sendable | Validate format/length; emit server ID if needed | Tracing metadata, not proof of privilege. |
| Response `Set-Cookie` | Emitted by app | Forward multiple instances per protocol | Client receives exact cookie policy. |

### 22.1. Rules to Prevent Overlapping Authority

1. Every security-sensitive field has one clear **owner**.
2. An earlier layer may only **overwrite** metadata that it can actually observe or authenticate.
3. Subsequent layers must know **which hops metadata passed through** and whether trusting it is permitted.
4. Include tests for client-spoofed fields sharing names with gateway-owned fields.
5. Never use metadata to skip **business authorization**.
6. When topology changes, update the ownership table before editing code or proxy configs.

## 23. Observability: Measuring Anomalies Without Logging Sensitive Data

Parser discrepancies often surface under one HTTP version path, an unusual header, or an infrequently tested legacy endpoint. Monitoring should observe the **decision-making layer**, not just final status codes.

### 23.1. Signals Worth Collecting

- Requests rejected for malformed field name/value, CRLF/obs-fold, or multiple singleton headers.
- Framing ambiguity, invalid `Content-Length`/`Transfer-Encoding`, connection resets/timeouts.
- Incorrect Host/authority or outside the virtual-host allowlist.
- Mismatches between edge route ID and backend route ID via safe telemetry.
- Client headers spoofing identity/forwarded metadata being stripped.
- Inconsistent cache variants or private-data responses handled by public caches.
- Error-rate spikes after updating proxies, CDNs, H2/H3, or application runtimes.
- Response header conflicts/duplicates at the client-observed layer.

### 23.2. Logs Must Enforce Data Minimization

~~~json
{
  "requestId": "req-example-100",
  "edgeProtocol": "h2",
  "backendProtocol": "http/1.1",
  "decision": "reject",
  "reasonCode": "AMBIGUOUS_HEADER",
  "routeId": "orders",
  "trustedProxyHop": true
}
~~~

This is an illustrative log event. Never log raw `Authorization`, `Cookie`, session tokens, API keys, or entire XML/JSON/bodies by default. If fingerprinting a value for investigation is needed, consider scoped hashing with an appropriate data policy. Errors returned to clients should never expose proxy topology or parser stack traces.

### 23.3. Log Forging Also Involves CRLF

If a client-sent `X-Request-ID` is concatenated directly into a newline-delimited log format, data containing CR/LF can forge log entries or break correlation. Use **structured logging**, bound tracing header values, and never put raw control chars into logs. This is a **data → log syntax** boundary, independent of response splitting.

## 24. Process for Implementing a Proxy-Normalization Policy

### Step 1 — Diagram Topology and Protocol Paths

Document where clients can speak HTTP/1.1, H2, or H3; where CDNs/WAFs/LBs perform protocol downgrades; and whether the backend has public bypass paths or sidecars.

### Step 2 — Define a Strict Accepted-Message Profile

Align on:

- HTTP field-name/value grammar and malformed-request rejection.
- Host/authority rules.
- Duplicate singleton fields and list-valued field semantics.
- Framing rules for `Content-Length`/`Transfer-Encoding`.
- Header/body size and timeout/concurrency limits.
- Methods, request targets, and URL decoding/normalization policies.
- Proxy-owned, identity-owned, and app-owned headers.

### Step 3 — Designate Sources of Truth per Boundary

- **Public origin** from config/edge-verified authority.
- **Client IP** from verified trusted proxy chain.
- **Actor** from auth subsystem/proven gateway identity.
- **Route identity** from one canonical routing contract.
- **Body boundary** from protocol parser aligned with downstream hops.
- **Cache key** from exact variables affecting cacheable content.

### Step 4 — Reject Ambiguity Before Forwarding

Malformed requests or requests with two security-relevant interpretations should be rejected at the edge rather than "repaired" and left for the backend to decide. Especially critical for framing, `Host`, `Authorization`, and path overrides.

### Step 5 — Regenerate Proxy Metadata

Strip incoming forwarded/identity fields and generate them from actual connections and authentication. Block direct backend access outside the trusted proxy path. With multiple hops, define trusted proxy lists and provenance proof.

### Step 6 — Validate and Authorize in the Application

The application must still validate input fields, actor, tenant, resource, and action, and use proper serializers/parameter binding at output sinks. A normalizing proxy does not make request bodies or queries trustworthy.

### Step 7 — Test Positive + Negative Cases on Real Topology

Evaluate both valid and malformed/ambiguous requests in a lab; observe **what the edge decides and what the backend receives**, not only HTTP response codes. Test every H1/H2/H3 path present in production.

### Step 8 — Controlled Rollout/Rollback

Monitor parser-related rejections, compatibility failures, and request rates. Never roll back to an ambiguous config just to accommodate a legacy client; prefer fixing the client or scoping compatibility under an evaluated policy.

## 25. Proxy Normalization Test Matrix

The following tests should run in an **authorized staging/lab environment** with synthetic data. The goal is verifying **invariants and rejection behavior**, without running exploit chains on live production services.

| Category | Scenario | What Must Be Proven |
| --- | --- | --- |
| Field-name case | Same name, varied casing | Lookup treats as same field; duplicates handled properly. |
| Duplicate `Host` | H1 request with multiple `Host` | Rejected, not routed arbitrarily by first/last. |
| `Host`/`:authority` mismatch | Protocol translation authority conflict | Rejected or handled consistently per protocol policy. |
| Invalid whitespace | SP before colon in H1 request | Malformed input rejected. |
| `obs-fold` | Legacy header continuation | Strict edge rejects; no ambiguous value sent to backend. |
| Invalid field name | Characters outside token grammar | Not normalized into another security-sensitive field. |
| Embedded CR/LF | Invalid value with control characters | Rejected at appropriate parser/sink; creates no new field. |
| Encoded CRLF | Query URL-decoded by parser before header sink | Value rejected by header contract post-decode. |
| Duplicate `Authorization` | Two credentials, same name differing case | Rejected before authz; hops do not pick first vs. last. |
| Duplicate `Content-Length` | Multiple body length declarations | Strict edge rejection. |
| CL/TE ambiguity | Conflicting framing indicators | Backend never receives a message with altered meaning. |
| Invalid `Transfer-Encoding` | Unsupported coding/wrong order | Rejected before backend. |
| H2→H1 | Valid H2 message downgraded | Backend receives equivalent method/authority/body. |
| H2 forbidden fields | Connection-specific fields/invalid H2 semantics | Rejected/handled per protocol; never copied raw to H1. |
| XFF spoof | Client self-declares IP in XFF | Edge ignores; backend gets client IP from trusted chain. |
| `X-Forwarded-Proto` spoof | Client self-declares HTTPS | App does not treat spoofed value as proof of TLS. |
| Identity spoof | Client sends `X-Authenticated-User` | Gateway strips; backend ignores fake identity. |
| Path override | Client sends `X-Original-URL` | Backend route unchanged outside policy. |
| Header alias collision | Hyphen/underscore and case variants | Runtime does not misread auth headers. |
| Encoded path | Edge and app decode differently | Ambiguity rejected or equivalent route/authz enforced. |
| Query duplicates | Repeated parameter on sensitive route | Duplicate contract enforced identically. |
| Cache variance | Content depends on input absent from cache key | No poisoning or cross-tenant mixing. |
| Host-generated URL | Reset email/redirect uses raw `Host`/XFH | Public origin comes from config, unchanged. |
| Response splitting | Data enters `Location`/filename | Header API rejects controls; no extra header emitted. |
| Multiple `Set-Cookie` | Response creates multiple cookies | Not merged breaking semantics. |
| Signed request | Proxy rewrites signed headers/path | Signer/verifier align or reject. |
| Resource limits | Excess header/body size or timeout | Early rejection; no RAM/CPU exhaustion. |
| Direct backend | Public client attempts proxy bypass | No path bypasses trusted metadata policy. |
| Cross-tenant | Header/host differs from actor tenant | Backend authorization rejects. |

### 25.1. Two Assertion Layers Required

**Proxy parser tests:** malformed/ambiguous requests are blocked; the backend never receives a differently interpreted request.

**Business security tests:** valid yet unauthorized requests are still rejected by the backend, even after passing through the proxy.

An HTTP 400 from the edge does not by itself prove the app has no bypass; observe the **backend handler, route ID, message body boundary, and side effects** in the test environment.

### 25.2. Test Harnesses May Auto-Fix Requests

Some HTTP clients normalize header names/values automatically, refusing to send malformed bytes. That is great for normal clients, yet when testing **parser behavior**, use a harness/lab suited to the protocol under test. Never use production environments or external services to send raw framing test cases.

### 25.3. Positive Tests Matter Too

A proxy change must continue accepting compliant messages:

- Field names with varied casing that do not repeat singletons.
- Valid list headers matching the field's grammar.
- Responses with multiple `Set-Cookie` headers preserved intact.
- Valid signed requests still verifying.
- Valid paths and queries routed consistently across all hops.
- Valid Unicode request bodies not mistakenly subjected to HTTP header field-name rules.

## 26. Unit Tests: Response Header Value Contract in JavaScript

A helper at the application boundary can reject control characters before calling response header APIs. This example **supplements** edge parsers, without fixing request smuggling.

~~~javascript
function validateHeaderText(value) {
  if (typeof value !== "string" || value.length > 2048) {
    throw new TypeError("Invalid header value");
  }
  if (/[\u0000-\u001F\u007F]/.test(value)) {
    // Strict policy for this application's fields.
    throw new TypeError("Control characters are forbidden");
  }
  return value;
}

function safeReturnLocation(raw) {
  // parseReturnPath is defined in Section 18.
  const path = parseReturnPath(raw);
  return validateHeaderText(path);
}
~~~

**Note:** Header grammar includes cases permitting HTAB in field values per protocol, yet **this application function is intentionally stricter for an internal redirect field**. Do not turn this regex into a general HTTP parser or apply it to all headers.

### 26.1. Test Verifying Control Characters Are Rejected

~~~javascript
function expectPolicyError(fn) {
  let rejected = false;
  try {
    fn();
  } catch (error) {
    rejected = error instanceof TypeError ||
               error instanceof RangeError;
  }
  if (!rejected) {
    throw new Error("Expected policy rejection");
  }
}

function testRedirectValue() {
  if (safeReturnLocation("/account") !== "/account") {
    throw new Error("Expected allowed route");
  }

  expectPolicyError(() =>
    validateHeaderText("ok\r\nextra-line")
  );
  expectPolicyError(() =>
    validateHeaderText("ok\nextra-line")
  );
  expectPolicyError(() =>
    validateHeaderText("ok\u0000null")
  );
  expectPolicyError(() =>
    safeReturnLocation("https://other.example.test/")
  );
}
~~~

### 26.2. Tests Must Simulate Actual Decoding Layers

The text string `%0d%0a` contains no CR/LF bytes when read as a raw string. However, the URL parser can decode it into control characters before the app uses it as a header:

~~~javascript
function testDecodedQueryBoundary() {
  const query = new URLSearchParams(
    "returnTo=%2Faccount%0D%0A"
  );
  const decoded = query.get("returnTo");

  expectPolicyError(() => safeReturnLocation(decoded));
}
~~~

This test verifies the **exact post-parse data at the sink**. Do not rely on regexes searching for raw `%0d%0a` substrings, nor decode repeatedly outside the contract. Request-parser discrepancies still require testing at the **edge/backend integration layer**.

## 27. Case Study: Multi-Tenant Content Selection by Hostname

Suppose a SaaS has:

~~~text
tenant-a.example.test
tenant-b.example.test
~~~

The CDN keys its cache on the `Host`/`:authority` it receives, while the backend may use `X-Forwarded-Host` to identify the tenant or generate absolute URLs.

### 27.1. Potential Discrepancy

~~~text
Client-supplied Host/X-Forwarded-Host
        |
        v
CDN cache key uses tenant-a host
        |
        v
Backend trusts spoofed forwarded host for tenant-b
        |
        v
Backend content and cache key describe different tenants
~~~

This is a **model to defend against**, not claiming every CDN or framework behaves this way. Consequences depend on authz, cache configuration, and response data.

### 27.2. Consistent Design

1. Edge verifies the hostname against registered domains.
2. Canonical tenant mapping uses only verified authority/metadata.
3. Gateway overwrites or strips untrusted XFH.
4. Backend confirms actor has permissions for the tenant/resource.
5. Cache key properly distinguishes host/tenant and never public-caches private data.
6. Reset links/redirects are built from a trusted public origin.
7. Test cross-tenant host/header variants to ensure no data leakage.

### 27.3. Signals to Monitor

Rates of invalid `Host`, host mismatches, trusted-metadata failures, cache key collisions, tenant ID mapping mismatches, and wrong redirect origins. Event logs should capture only needed info, avoiding PII/token leaks.

## 28. Operations and Migration: Hardening Proxies Without Breaking Valid Clients

Increasing HTTP parser strictness can cause legacy clients sending malformed headers to be rejected. How to handle it:

1. Measure rejected request patterns via reason codes without capturing raw token/header dumps.
2. Distinguish legitimate non-compliant clients from suspicious requests.
3. Coordinate fixing clients toward supported protocols.
4. Trial strict policy on staging/selected traffic cohorts with compatibility tests.
5. Enforce at the edge; leave no bypass path accepting the same malformed requests.
6. Evaluate rollbacks against security invariants rather than blindly re-enabling dangerous parser leniency.
7. Test after every upgrade to CDN, service mesh, proxy, Node/Java/.NET runtime, or H2/H3 stack.

A reverse proxy update can alter duplicate-header handling, URL decoding, body framing, or header size limits even when backend application code didn't change. Therefore, **infrastructure updates also require security regression tests**.

## 29. Common Misconceptions

**"Normalize means lowercasing and trimming all headers."** No. Header value semantics, duplicates, framing, signed fields, and cache keys require tailored rules.

**"Two headers with the same name but different casing are two different headers."** No. HTTP field names are case-insensitive; apply duplicate policy after canonical lookup.

**"Every duplicate field can be combined with a comma."** No. `Set-Cookie` is special; singleton/framing/auth fields generally must reject ambiguity.

**"Picking the first or last `Authorization` is enough."** No. Multiple hops can choose differently; reject identity ambiguity.

**"HTTP/2 eliminated CRLF, so desynchronization is impossible."** No. Gateway H2/H3-to-H1 downgrades can still create mismatches.

**"Blocking the `Transfer-Encoding` keyword with regex stops request smuggling."** No. You need protocol/hop-aligned parser/framing policies and rejection of ambiguous messages.

**"Identical duplicate `Content-Length` is safe across every stack."** Not guaranteed. Strict edge policies may reject duplicates to prevent parser differentials.

**"`X-Forwarded-For` is the client's real IP."** Not by default. Clients can set the header themselves; trusted-hop proof is required.

**"`trust proxy=true` fits every environment."** No. Overly broad trusted-proxy lists or directly reachable backends allow spoofed headers to be trusted.

**"Having `Host` in the request means the domain is verified."** No. Client-supplied `Host` can influence it; validate vhost/authority and use configured public origins.

**"If WAF blocks `/admin`, the backend cannot route there."** Can be false if decoding, rewrites, or path overrides differ. The backend must still authorize itself.

**"Trimming whitespace stops CRLF."** No. Trimming does not replace parse validation and can alter signed data.

**"`%0D%0A` is always real CRLF."** No. It only becomes control characters after an appropriate decoding step.

**"Deleting CR and LF in input is enough."** No. Modification can alter URL/header meaning; generally reject per contract.

**"Runtime `setHeader` blocks CRLF, so `Location` is definitely safe."** No. URLs must still pass scheme/origin/path and authorization policies.

**"The more layers adding CSP, CORS, and cache headers, the better."** No. Layers can create duplicate/conflicting policies; define clear header ownership.

**"HTTPS and CDN make all forwarded headers trustworthy."** No. Trust relies on authenticated peers and properly generated/overwritten metadata.

**"A 400 response proves there is no parser discrepancy."** No. You must observe edge decisions, backend delivery, request boundaries, and side effects in a lab.

## 30. Pre-Merge Checklist

1. **Topology:** Are CDN/WAF/gateway/LB/proxy/mesh/backend mapped out?
2. **Protocol path:** Which H1/H2/H3 and downgrade paths exist and have been tested?
3. **Syntax:** Are malformed field names, CRLF/obs-fold, and invalid whitespace rejected?
4. **Duplicates:** Do `Host`, `Authorization`, `Cookie`, framing, and `Set-Cookie` have distinct policies?
5. **Framing:** Is ambiguous `Content-Length`/`Transfer-Encoding` blocked?
6. **Connection safety:** Do proxy and backend agree on request body boundaries?
7. **Authority:** Are `Host`/`:authority` validated against vhost/tenant/public origin?
8. **Routing:** Is path/query normalization consistent without double decoding?
9. **Overrides:** Are untrusted path-override headers stripped/rejected?
10. **Proxy metadata:** Are `Forwarded`/`X-Forwarded-*` trusted only from trusted peers?
11. **Client IP:** Do rate limits/allowlists avoid trusting raw XFF's first element?
12. **Identity:** Are gateway-owned auth headers overwritten and the backend isolated?
13. **Header aliases:** Have hyphen/underscore and casing collisions been tested?
14. **Responses:** Are raw HTTP header lines never manually concatenated?
15. **CRLF:** Are post-URL-decode values checked before response header sinks?
16. **Location:** Do redirects enforce scheme/origin/path allowlists?
17. **Cookies:** Do multiple `Set-Cookie` headers retain their semantics and flags?
18. **CORS/CSP:** Do they have clear owners without duplicate/conflicting policies?
19. **Caching:** Are cache keys/variants/tenant/data classifications consistent?
20. **Signatures:** Do canonical request signers and verifiers agree?
21. **Quotas:** Are header/body counts/sizes, CPU, and timeouts bounded?
22. **Tests:** Are there positive/negative parser tests at every protocol hop?
23. **Observability:** Are reason codes/request IDs logged without secrets?
24. **Dependencies:** Are proxy/parser/runtime versions tracked with upgrade regressions?
25. **Authorization:** Does the backend check actor/tenant/resource/action?
26. **Failure behavior:** Do malformed requests fail closed without mis-repairing meaning?
27. **Ownership:** Is there an ownership table for all security-sensitive headers?

## 31. Review Questions

**Question 1.** Why isn't proxy normalization just trimming all header values?

**Answer:** Header fields have distinct grammars/semantics; trimming can alter signed data, hide anomalous input, and fails to address duplicates/framing. Per-field parsers and policies are needed.

**Question 2.** WAF checks a public path; the backend decodes and routes to a protected path. What is the issue?

**Answer:** This is a parser/canonicalization discrepancy. Canonical route identity must be aligned or ambiguity rejected, while the backend enforces authorization directly.

**Question 3.** Why should two `Authorization` headers differing only in case be rejected?

**Answer:** Field names are case-insensitive; two layers might choose first vs. last value differently. Identity ambiguity must be handled consistently, usually by rejecting.

**Question 4.** Is `X-Forwarded-For` always the real client IP?

**Answer:** No. Clients can send it. You must resolve the trusted proxy chain from the connection peer and trusted hops.

**Question 5.** The backend uses HTTP/1.1 while the edge uses H2—is testing request boundaries still necessary?

**Answer:** Yes. The gateway must translate H2 framing/headers into H1 consistently; downgrading is a distinct trust boundary.

**Question 6.** Why shouldn't raw `Host` be used to build password reset links?

**Answer:** `Host` can be controlled by external requests. Public origin should come from trusted config and authority must be validated at the edge.

**Question 7.** Can `Set-Cookie` headers be combined with commas?

**Answer:** No. `Set-Cookie` must remain separate instances per its own semantics, never treated like ordinary list-valued fields.

**Question 8.** Is `res.setHeader("Location", value)` blocking CRLF sufficient?

**Answer:** No. `Location` still needs a URL/route allowlist and business authorization; the API addresses only part of the syntax boundary.

**Question 9.** Does observing the edge return 400 suffice to prove the backend is safe?

**Answer:** No. You must verify whether the backend receives any request, receives identical method/authority/body boundaries, and produces no side effects.

**Question 10.** Why do reverse proxy upgrades need testing even if the app didn't change?

**Answer:** Changes in parser leniency, H2 downgrading, duplicate handling, or URL normalization can alter the contract between hops.

## 32. Key Takeaways

**Proxy normalization ensures HTTP parsers and security components across the CDN/WAF/proxy/backend chain interpret each request with one permitted meaning.** Sensitive points include CRLF/obs-fold, duplicate fields, `Content-Length`/`Transfer-Encoding` framing, `Host`/`:authority`, forwarded metadata, URL decoding, cache keys, and H2/H3→H1 protocol downgrades.

**Defense is not repairing every input to look valid, but parsing strictly per protocol, rejecting malformed/ambiguous requests, overwriting proxy-owned metadata at trust boundaries, and enforcing header ownership.** Applications must still enforce authorization, use context-appropriate header APIs/serializers, and protect downstream interpreters. Testing must observe **what the edge inspects and what the backend actually processes**, not merely response status codes. This reflects the unifying principle of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **never let untrusted data sources decide HTTP syntax, request boundaries, identity, or system privileges**.
