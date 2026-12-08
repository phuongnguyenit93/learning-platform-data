# Never trust client-supplied headers

## 1. Why are headers from clients not trustworthy proof?

HTTP headers are data supplied by the request sender. Clients can freely add, modify, repeat, or omit headers. Some headers bear names resembling internal metadata—such as `X-User-ID`, `X-Tenant-ID`, `X-Forwarded-For`, `X-Forwarded-Proto`, or `X-Authenticated-User`—but a header name does not turn its value into verified truth.

If an API trusts these headers without verifying who generated them, callers can:

- Spoof IP addresses to bypass rate limits, allowlists, or audits.
- Impersonate another user via `X-User-ID` or `X-Authenticated-User`.
- Select another tenant via `X-Tenant-ID`.
- Spoof HTTPS scheme via `X-Forwarded-Proto: https`, corrupting redirect or cookie logic.
- Inject a fake host into `X-Forwarded-Host` to generate password-reset links, callback URLs, or cache keys pointing to attacker-controlled domains.
- Use `X-Original-URL`, `X-Rewrite-URL`, or method overrides to bypass route policies.
- Trigger parser differentials between proxies and upstreams via duplicate headers or ambiguous framing.

A header is trustworthy only when the system identifies which component generated it, the channel from that component is protected, prior hops stripped forged data, and the consumer accepts values exclusively from the proper trust boundary.

Principle: **every header arriving on a client connection is untrusted input; trust only headers generated or overwritten by an authenticated proxy/gateway under an explicit contract.**

## 2. Distinguishing client-sent data from infrastructure assertions

Headers fall into distinct categories:

| Category | Examples | Handling |
|---|---|---|
| Client preference/input | `Accept-Language`, `Prefer`, filter headers | Validate syntax, cap length, and use only for intended behavior |
| Credentials | `Authorization`, API keys, session cookies | Verify signature/secret/session; never trust merely because the header exists |
| Forwarding metadata | `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` | Trust only from configured proxies; edge proxy must overwrite or normalize |
| Identity assertions | `X-User-ID`, `X-Roles`, `X-Authenticated-User` | Accept only from authenticated gateway/identity layer; prefer tokens or service identity |
| Tenant selector/context | `X-Tenant-ID` | Treat as tenant selection; verify membership and permissions server-side |
| Routing overrides | `X-Original-URL`, `X-Rewrite-URL`, `X-HTTP-Method-Override` | Disable or strip unless an approved use case exists |
| Protocol/framing | `Host`, `Content-Length`, `Transfer-Encoding`, `Connection` | Let standard HTTP parsers/proxies handle; reject ambiguous requests |
| Observability | `X-Request-ID`, `traceparent`, `baggage` | Validate/cap; never use as identity or permission |

Some headers may validly originate from clients, yet their values still are not security assertions. For example, `X-Tenant-ID` may indicate which organization a user intends to work in; the server must still verify the user holds membership in that tenant before accessing data.

## 3. Defining proxy and gateway trust boundaries

A request typically traverses multiple hops:

~~~text
Browser / Mobile / Partner
          |
          v
Internet edge / CDN / WAF
          |
          v
Load balancer / API Gateway
          |
          v
Ingress / Service mesh
          |
          v
Application service
~~~

Each hop may add or modify headers. Map out:

- Which hop terminates TLS?
- Which hop observes the client's peer address?
- Which hop authenticates tokens and establishes principal context?
- Which hops are permitted to add `Forwarded` or `X-Forwarded-*`?
- Can backends be called directly from the Internet or other workloads?
- Are there unmanaged proxies still permitted to connect to the service?

Trust boundaries must rely on identity and connection paths, never simply on a request originating from an arbitrary private IP. In cloud or Kubernetes environments, many workloads share a private network; a compromised workload can send forged headers to another service.

Ways to authenticate proxies/upstreams:

- Network policies or firewalls allowing only the gateway to reach upstream listeners.
- mTLS with a dedicated certificate identity for the gateway.
- Service mesh identities and authorization policies.
- Private listeners combined with application-level caller authentication.

Do not rely on a static shared secret in a header as sole proof if mTLS or audience-scoped, time-bound identity tokens can be used. If signed assertions are used, verify signature, issuer, audience, expiry, key ID, and replay protection by design.

## 4. Strip and regenerate headers at the edge

A safe pattern typically follows:

1. Receive request from client.
2. Remove internal headers clients are forbidden from setting themselves.
3. Determine metadata from the actual connection and verified credentials.
4. Regenerate canonical headers per the gateway-to-upstream contract.
5. Forward only required headers.
6. Upstream accepts assertions exclusively from authenticated gateways.

For instance, an edge gateway can strip these headers before generating fresh values:

~~~text
X-User-ID
X-Authenticated-User
X-Authenticated-Roles
X-Tenant-ID
X-Forwarded-For
X-Forwarded-Host
X-Forwarded-Proto
X-Real-IP
X-Original-URL
X-Rewrite-URL
~~~

The exact list depends on architecture. Never strip all `X-*` headers blindly: some may belong to valid business contracts. `X-Tenant-ID` in the example is stripped only if the gateway replaces it with verified tenant context; if the application needs client-chosen tenant selection, retain it as untrusted input for the service to verify membership rather than promoting it to an assertion. Maintain an allowlist of forwardable headers alongside a list of gateway-owned headers.

Across multiple trusted proxies, each proxy needs explicit append/overwrite rules. The first edge proxy must strip forwarding values sent by Internet clients. Subsequent proxies only add metadata for the hop they directly observed.

## 5. `Forwarded` and `X-Forwarded-For`

### 5.1 Never blindly take the first IP header entry

`X-Forwarded-For` commonly holds a list of addresses added across proxies:

~~~http
X-Forwarded-For: 198.51.100.25, 203.0.113.18
~~~

Clients can inject a fake value before reaching the proxy. If the proxy merely appends its own IP, the list will contain attacker-controlled entries. Therefore, never assume the first entry is the real client IP.

Two common design patterns:

- **Overwrite at edge:** the first proxy strips client-sent `X-Forwarded-For` and writes its observed peer address. This is simple when a single resolved client address suffices.
- **Trusted proxy chain:** each trusted proxy appends the previous hop's peer address; the application traverses the chain from right to left, skipping addresses in the trusted-proxy list and stopping at the first untrusted address.

Do not hardcode a fixed hop count if routing paths can vary uncontrolled. Trusted-proxy configs must list exact proxy subnets or identities. If attackers can connect directly to the application, the application must never trust `X-Forwarded-For` on those connections.

### 5.2 RFC 7239 `Forwarded`

The standard `Forwarded` header may contain parameters such as `for`, `by`, `host`, and `proto`. Values can be quoted and contain IPv6 addresses, ports, or obfuscated identifiers. Do not parse by naive comma/semicolon splitting, because syntax includes quoting and escaping rules.

Trust `Forwarded` only from authenticated proxies. Edge proxies must strip client values and regenerate or append per a convention shared across all hops. If both `Forwarded` and `X-Forwarded-*` exist, define which is authoritative; never let different components read different headers.

### 5.3 Using IPs for rate limiting and auditing

Client IP is rarely a stable identity. Many users share NAT; a single user switches networks; mobile proxies shift IPs. Use IP as a supplemental abuse-detection signal rather than replacing user IDs, API keys, or tenant quotas.

Before placing an IP on an allowlist or basing permissions on it, verify whether it came from the socket peer or a trusted proxy chain. Audit logs should record the IP source and trust method so investigators know where the value originated.

## 6. Forwarded host and scheme

`Host` (HTTP/1.1), `:authority` (HTTP/2/HTTP/3), `X-Forwarded-Host`, and `X-Forwarded-Proto` influence routing, absolute URLs, redirects, cookies, and caches.

### 6.1 `Host` and `:authority`

Never use an arbitrary `Host` to construct:

- Password reset links.
- Email verification links.
- OAuth callbacks or redirect URIs.
- Canonical URLs in responses.
- Cache namespaces or tenant routing.

Accept only hosts on the application's configured domain list. For HTTP/2 and HTTP/3, validate `:authority` under protocol and gateway rules; never assume every request carries an HTTP/1.1 `Host` header.

With multiple virtual hosts, map each verified host to the right API/service and exposure tier. Explicitly handle duplicate `Host` headers, hosts mismatched with listeners, or mismatched SNI/`authority`. Never validate domains with naive string suffix checks: `example.com.attacker.test` does not belong to `example.com`.

### 6.2 `X-Forwarded-Host`

Trust `X-Forwarded-Host` only if a trusted proxy stripped client-sent values and recorded the public host it received. Backends must not pick arbitrarily between `Host` and `X-Forwarded-Host`; define one canonical source per deployment.

If preserving the original host is unnecessary, use a fixed configured domain inside the application to generate links. This reduces dependence on forwarding headers.

### 6.3 `X-Forwarded-Proto`

`X-Forwarded-Proto: https` sent by a client does not prove the external connection used HTTPS. Only the proxy terminating TLS can assert the scheme it observed, and it must overwrite inbound values.

An inaccurate scheme can cause:

- HTTP redirects instead of HTTPS, or vice versa.
- Cookies set without `Secure`.
- Malformed callback URLs.
- Cache keys or absolute links with the wrong origin.

Backends should trust scheme only from the proper proxy hop. If TLS terminates directly at the application, rely on actual TLS connection state instead of forwarding headers.

## 7. Never trust client-supplied identity headers

Headers such as:

~~~http
X-User-ID: admin
X-Authenticated-User: alice
X-Roles: ADMIN
X-Scopes: payments:write
~~~

carry zero authentication value if clients can send them directly. An API must never read user, role, or scope from these headers and skip token/session validation.

Proper flow:

1. Gateway or application receives credentials in `Authorization`/cookies per contract.
2. Verify token/session: signature, issuer, audience, expiry, not-before, and required claims.
3. Build principal context from verified results.
4. To propagate identity upstream, use an internal token with a dedicated audience, mTLS identity, or headers overwritten by the gateway post-authentication.
5. Upstream verifies the gateway source and assertion; reject identical headers from any other caller.
6. Services still enforce object, property, and business authorization.

Avoid forwarding raw user tokens to every upstream unnecessarily. Token forwarding requires audience, scopes, and lifetimes suited to the receiving service. A gateway authenticating a user does not entitle services to blindly trust every forwarded header without a trust contract.

## 8. Tenant headers are selectors, not access rights

`X-Tenant-ID` can let clients select an active organization:

~~~http
X-Tenant-ID: tenant-42
~~~

Yet this value is solely a tenant-selection request. The server must verify the principal holds an active membership or valid delegation grant for that tenant, that the tenant is active, and that the operation is permitted. Only after verification should internal tenant context be established.

Never use `X-Tenant-ID` directly to:

- Bind tenants into database queries without checking membership.
- Construct cache keys as if the tenant were verified.
- Set RLS context merely because the header is present.
- Emit events or jobs under that tenant's name.
- Determine client-submitted quotas or billing plans.

If the gateway verifies membership and emits a tenant assertion, upstreams must accept assertions only from authenticated gateways under an explicit contract covering issuer, audience, expiry, tenant, and principal. Otherwise, verifying membership inside the application service offers a cleaner boundary.

## 9. `Authorization`, API keys, and cookies

### 9.1 `Authorization`

`Authorization` typically carries bearer tokens or scheme-based credentials. This sensitive input must be parsed strictly per grammar:

- Reject duplicate `Authorization` headers if proxies/frameworks could pick different values.
- Never concatenate multiple values into a single token.
- Verify exact scheme, token format, and credential source.
- Reject tokens in query parameters unless a specialized protocol requires it.
- Never write tokens to logs, traces, or error messages.
- Never forward credentials to hosts/upstreams outside their audience.

### 9.2 API keys

When APIs accept API keys in headers, keys must be verified against a server-side registry with revocation/rotation states and clear scopes/quotas. A header name does not make a key trustworthy; the secret remains a bearer credential subject to theft.

Never place API keys inside `X-User-ID` or identity-descriptive headers. Separate credentials from identities: an API key identifies a client application, not necessarily an end user or object permissions.

### 9.3 Cookies

Cookies arrive from user agents and can be tampered with unless protected by session mechanisms. Trust only cryptographically random server-looked-up session IDs or signed/encrypted cookies per design. Configure `Secure`, `HttpOnly`, `SameSite`, domain, and path appropriately.

Never trust an arbitrary cookie like `role=admin` for authorization. For browser sessions, enforce CSRF defenses on state-changing operations per your authentication model.

## 10. `Content-Type`, `Content-Length`, and `Transfer-Encoding`

Headers controlling body parsing directly affect parsers and request boundaries. Disagreements between reverse proxies and backends can lead to request smuggling or validation bypasses.

### 10.1 `Content-Type`

`Content-Type` declares the body's media type; it does not prove the content matches the schema. APIs must:

- Allowlist media types per operation.
- Parse media types per specification rather than arbitrary string comparisons.
- Handle parameters like `charset` and `boundary` explicitly.
- Reject unsupported content types.
- Validate bodies post-parsing and enforce size/decompression caps.

Never let a client send `Content-Type: application/json` while a different branch parses it as form data or XML.

### 10.2 `Content-Length` and `Transfer-Encoding`

`Content-Length` and `Transfer-Encoding` govern HTTP/1.1 framing. Requests with conflicting values, mismatched duplicate headers, or ambiguous framing can cause proxies and backends to disagree on body boundaries.

Mitigations:

- Use maintained HTTP parsers and proxies; never hand-parse raw requests in application code.
- Reject requests with conflicting `Content-Length` values or invalid framing.
- Enforce strict rules when both `Transfer-Encoding` and `Content-Length` appear; the safest edge posture is typically rejecting and closing the connection rather than forwarding ambiguity.
- If duplicate identical `Content-Length` headers are permitted by parser/protocol, normalize to a single value before upstream; never let hops interpret differently.
- Accept only supported transfer codings; never process arbitrary encoding chains.
- Cap body size, chunk count, and body receive duration.

HTTP/2 and HTTP/3 use different framing from HTTP/1.1. When gateways translate protocols across hops, ensure requests are parsed and re-serialized into a single unambiguous representation without leaking framing ambiguity across versions.

## 11. Hop-by-hop headers and `Connection`

Certain headers apply only to a single connection and must not be forwarded verbatim to the next hop. Common hop-by-hop headers include:

- `Connection`.
- `Keep-Alive`.
- `Proxy-Authenticate`.
- `Proxy-Authorization`.
- `TE` (except `TE: trailers` per HTTP/1.1 semantics).
- `Trailer`.
- `Transfer-Encoding`.
- `Upgrade`.

The `Connection` header can also nominate additional headers to treat as hop-by-hop. Proxies must parse that token list and strip all nominated headers before forwarding. Do not strip only a static list while ignoring headers nominated by `Connection`.

HTTP/2 and HTTP/3 disallow many HTTP/1.1 connection-specific headers; gateways must handle protocol translation cleanly. `Proxy-Connection` is a legacy non-standard header and should not be used as a control mechanism.

## 12. Method overrides and routing-altering headers

Some frameworks or proxies honor headers/queries that override HTTP methods or paths:

~~~http
X-HTTP-Method-Override: DELETE
X-Original-URL: /admin/users
X-Rewrite-URL: /internal/report
X-Forwarded-Prefix: /legacy
~~~

If the gateway checks `POST /profile` while an upstream plugin switches it to `DELETE /admin/users`, route policies can be bypassed.

Actions:

- Disable method overrides when unneeded.
- Strip `X-HTTP-Method-Override`, `X-Method-Override`, and variants at the edge unless permitted by contract.
- Never trust `X-Original-URL`, `X-Rewrite-URL`, or similar headers from clients.
- If rewriting is a valid feature, only the gateway may generate rewrite headers after route matching and policy evaluation.
- Test routes before/after rewrites, effective upstream methods, and corresponding authorization.

Never let upstreams select routes based on client-controllable headers that the gateway did not validate.

## 13. `Origin`, `Referer`, and CORS

`Origin` and `Referer` are useful for browser security and auditing, yet are not user identities:

- Non-browser clients can freely set or omit these headers.
- CORS is a browser mechanism regulating JavaScript response reads; it does not stop arbitrary clients from calling APIs.
- A valid `Origin` does not prove a request is authenticated or authorized.
- `Referer` can be stripped by privacy or referrer policies.

For browser sessions, use CSRF tokens and appropriate cookie policies. CORS allowlists must compare origins by scheme, host, and port—never use wildcards or naive suffix matches. For machine-to-machine APIs, never rely on `Origin` to authorize clients.

## 14. Trace, request ID, and observability headers

Headers like `X-Request-ID`, `traceparent`, and `baggage` connect logs and traces across services. They can still be client-generated.

Rules:

- Generate an internal request ID if missing or invalid.
- Client correlation IDs may be stored separately, with length/charset caps, and never used as security keys.
- Parse `traceparent` per W3C Trace Context; reject invalid formats and apply sampling policies to prevent trace floods.
- Cap `baggage` size; never place secrets, PII, or authorization claims inside it.
- Never use trace IDs or request IDs to determine user, tenant, role, or permissions.
- Never allow clients to force unbounded trace sampling or expensive trace retention.

When forwarding across services, preserve validated correlation context and record its source. Never dump entire header maps to logs, as they may contain tokens, cookies, and personal data.

## 15. Duplicate headers, casing, and parsing

HTTP header names are case-insensitive, so `X-User-ID` and `x-user-id` share identical HTTP semantics. Some libraries store multiple values, some join with commas, and others pick the first or last value. When proxy and application disagree, attackers can exploit parser differentials.

For sensitive headers:

- Explicitly define whether repetition is allowed.
- Reject duplicates for scalar headers such as `Authorization`, `Host`, `Content-Length`, or identity assertions unless the contract requires repetition.
- Never assume every header can be comma-joined; semantics vary per header.
- Use standard HTTP framework parsers rather than custom comma splitting when grammar involves quoting or escaping.
- Normalize header names per HTTP rules, without lowercasing values unless header grammar permits.
- Reject invalid whitespace or control characters per parser/protocol.

Headers like `Set-Cookie` have multi-field semantics that cannot be folded like ordinary list headers. Proxies must preserve semantics rather than applying a blanket join rule.

## 16. Header injection and size limits

If an application reflects header inputs into response headers, redirects, logs, or upstream headers without validation, CR/LF characters can cause header injection or log forging in unsafe stacks/APIs.

Mitigations:

- Use the framework's response/header builder APIs.
- Reject CR, LF, NUL, and disallowed control characters.
- Never concatenate user input into raw HTTP responses.
- Validate redirect targets and response header values against grammar.
- Cap total header bytes, header count, and individual value lengths at both gateway and server.
- Prevent clients from sending thousands of tiny headers to exhaust memory/CPU.
- Cap cookie count and cookie size.

Header limits must align across CDN, gateway, ingress, and application. If the edge permits larger headers than upstream, requests may fail late or encounter inconsistent handling. If upstreams can be reached via another path, they still require independent limits.

## 17. Example trusted-proxy configuration in an application

Illustrative pseudo-configuration:

~~~yaml
server:
  forward-headers-strategy: framework

security:
  trusted-proxies:
    - 10.20.0.0/24
    - 2001:db8:100::/48
  client-supplied-identity-headers:
    - X-User-ID
    - X-Authenticated-User
    - X-Authenticated-Roles
    - X-Tenant-ID
~~~

This is an illustrative structure, not universal Spring Boot configuration keys. Exact property names and behavior depend on framework, version, servlet container, and proxy. Never copy configs without checking runtime documentation.

Checks when enabling forwarded-header support:

1. Trust only exact proxy CIDRs/identities; never enable blanket trust for all proxies.
2. Edge proxies strip client-sent forwarding headers and regenerate fresh values.
3. Applications cannot be reached directly from untrusted sources.
4. Canonical hosts and schemes are verified against allowlists.
5. Client-supplied identity headers are stripped; upstreams accept assertions solely from the gateway.
6. Integration tests exercise the real CDN/gateway/ingress path as well as direct-to-service paths.

If the framework handles `Forwarded` or `X-Forwarded-*` automatically, know the precedence when both are present. Never let one middleware trust `Forwarded` while another trusts `X-Forwarded-For`.

## 18. Gateway example: stripping and resetting headers

Pseudocode at the edge:

~~~text
on request from untrusted client:
    remove X-User-ID
    remove X-Authenticated-User
    remove X-Authenticated-Roles
    remove X-Tenant-ID
    remove X-Forwarded-For
    remove X-Forwarded-Host
    remove X-Forwarded-Proto
    remove X-Original-URL
    remove X-Rewrite-URL

    client_ip = observed_peer_address()
    public_host = validate_listener_authority()
    public_scheme = observed_external_tls_scheme()

    set X-Forwarded-For = client_ip
    set X-Forwarded-Host = public_host
    set X-Forwarded-Proto = public_scheme

    principal = validate_credential(Authorization or session)
    if principal is valid:
        create trusted identity context for upstream

    forward only allowlisted headers to authenticated upstream
~~~

If the gateway does not verify the user/tenant, it must never fabricate `X-User-ID` or `X-Tenant-ID` from the request. The gateway can forward verified credentials per contract so the service constructs principal context itself.

Upstreams must authenticate the gateway via mTLS/network identity and reject identity headers arriving from any other source. If upstreams remain directly reachable, stripping at the gateway is insufficient.

## 19. Testing the header trust boundary

Tests must prove spoofed headers cannot alter principal, tenant, routing, or policy decisions:

| Test category | Input/scenario | Expected result |
|---|---|---|
| Identity spoofing | Send `X-User-ID: admin` | Principal still derives from verified credential |
| Role spoofing | Send `X-Roles: ADMIN` | No privilege escalation |
| Tenant spoofing | Send `X-Tenant-ID` of another tenant | Membership verified; no cross-tenant access |
| Forwarded IP | Send fake XFF with allowlisted IP | IP resolves from peer/trusted chain |
| XFF chain | Client sends multiple IPs before proxy | Edge strips or chain parser ignores untrusted entries |
| Forwarded conflict | Send conflicting `Forwarded` and `X-Forwarded-*` | Single canonical source picked; request cannot alter policy |
| Scheme spoofing | Send `X-Forwarded-Proto=https` over HTTP | Backend does not treat connection as HTTPS |
| Host spoofing | Send `Host`/`X-Forwarded-Host` outside allowlist | Request rejected or configured host used |
| Duplicate auth | Send multiple `Authorization` headers | Consistently rejected |
| Duplicate host | Send repeated `Host` or `:authority` mismatch | Parser/edge rejects |
| Request smuggling | Conflicting CL/TE, duplicate CL | Edge rejects/normalizes under a single rule |
| Hop-by-hop | `Connection` nominates an identity header | Proxy strips the nominated header |
| Method override | Send `X-HTTP-Method-Override: DELETE` | Method unchanged unless permitted by contract |
| Path override | Send `X-Original-URL` or `X-Rewrite-URL` | Route unchanged |
| Direct upstream | Call service bypassing gateway with fake identity headers | Network/mTLS/service auth rejects |
| Trace abuse | Overlong or invalid `traceparent`/`baggage` | Validated/capped; does not affect permissions |
| Header flood | Excessive header count or total bytes | Rejected early at edge/server |

### 19.1 Testing across all HTTP hops

Run tests through CDN, WAF, gateway, ingress, and upstream in staging. Verify HTTP/1.1, HTTP/2, and any downgrade paths. Log principal, peer IP, route, and normalized headers at the upstream to confirm zero client-spoofed values survive.

Do not unit-test a single filter in isolation. A correct middleware can still be overwritten by an upstream proxy or undermined by a downstream middleware reading a different header.

## 20. Logging, monitoring, and incident response

Monitor:

- Requests carrying client-supplied identity/forwarding headers.
- Discrepancies between peer IP and forwarding-chain IP.
- Hosts/authorities outside the allowlist or SNI mismatches per policy.
- Duplicate `Authorization`/`Host`/`Content-Length` and anomalous framing.
- Requests containing method/path override headers.
- Direct-to-upstream requests lacking gateway identity.
- Header size/count threshold breaches.
- Spikes in authentication/authorization denials after proxy changes.

Logs should record internal request ID, route ID, peer identity, trusted-proxy evaluation, verified principal/tenant, policy decision, and upstream service. Never log raw `Authorization`, cookies, API keys, or full `baggage`. If investigating header spoofing, record header names and strip/deny outcomes; store only redacted values or controlled fingerprints.

Upon detecting spoofing:

1. Identify which hop received the header and which hop trusted it.
2. Audit proxy trust configs and direct upstream reachability.
3. Identify affected requests, tenants, and objects from audit logs.
4. Revoke sessions/tokens if credentials leaked or principals were impersonated via a compromised trust mechanism.
5. Fix strip/overwrite policies and upstream authentication.
6. Add regression tests matching the real request path.
7. Re-monitor direct traffic, identity mismatches, and authorization decisions.

## 21. Common design mistakes

1. **Trusting client `X-User-ID`:** enables principal impersonation.
2. **Trusting `X-Tenant-ID` without checking membership:** opens cross-tenant data access.
3. **Trusting the first `X-Forwarded-For` entry:** attackers pick the IP used for rate limits or audits.
4. **Enabling proxy trust for all sources:** direct clients can still spoof forwarding headers.
5. **Appending without stripping at the edge:** client-forged entries remain in the chain.
6. **Trusting `X-Forwarded-Proto`:** clients fake HTTPS, affecting cookies and redirects.
7. **Using arbitrary `Host` to build links:** enables password-reset hijacking or cache poisoning.
8. **Mixing `Forwarded` and `X-Forwarded-*` inconsistently:** middlewares evaluate different origins.
9. **Ignoring duplicate headers:** proxy and application pick different values.
10. **Neglecting request framing:** enables request smuggling.
11. **Forwarding hop-by-hop headers:** internal connections get manipulated improperly.
12. **Allowing unpoliced method/path overrides:** bypasses gateway routes.
13. **Treating `Origin`/`Referer` as authentication:** non-browser clients freely forge headers.
14. **Trusting the private network:** other workloads can call upstreams directly.
15. **Logging all headers:** leaks tokens, cookies, and API keys.

## 22. Process for designing a header trust policy

For each API and gateway path:

1. Inventory headers clients can send and headers infrastructure may add.
2. Classify each header: input, credential, forwarding, identity, tenant, routing, protocol, or observability.
3. Define trust boundaries and identities for each proxy hop.
4. Set an allowlist of forwardable headers; strip internal headers clients could spoof.
5. Specify which proxies overwrite/append `Forwarded` and `X-Forwarded-*`.
6. Validate `Host`/`:authority`, scheme, and port against listener/domain allowlists.
7. Verify credentials; derive principal context from validated tokens/sessions.
8. Verify tenant membership; never treat tenant headers as permissions.
9. Normalize duplicate headers/parsing and request framing at the edge.
10. Strip hop-by-hop headers and unauthorized override headers.
11. Authenticate gateway-to-upstream channels with mTLS/service identity; block direct access.
12. Cap header sizes/counts and redact secrets in logs.
13. Write integration tests across the entire proxy chain, including direct upstream calls and HTTP versions.
14. Monitor for drift whenever changing CDN, gateway, ingress, or framework versions.

## 23. Review checklist

- [ ] Every client-sent header is treated as untrusted input until verified.
- [ ] A trust boundary diagram and list of trusted proxy hops exist.
- [ ] Edge proxies strip/overwrite client-sent forwarding headers.
- [ ] Trusted proxy lists specify exact subnets or service identities; never trust all sources.
- [ ] Client IP extraction follows clear peer/trusted-chain rules rather than blindly picking the first entry.
- [ ] `Host`/`:authority` is checked against domain/listener allowlists.
- [ ] `X-Forwarded-Host` and `X-Forwarded-Proto` are trusted only from authenticated proxies.
- [ ] Identity headers cannot be set by clients; principals derive from verified credentials.
- [ ] Tenant headers act solely as selectors; membership and object authorization are verified.
- [ ] `Authorization`/API keys/cookies are parsed and protected per contract.
- [ ] `Content-Type`, `Content-Length`, and `Transfer-Encoding` are handled consistently by parsers and proxies.
- [ ] Hop-by-hop and `Connection`-nominated headers are stripped properly.
- [ ] Method/path overrides are disabled or governed by explicit policy.
- [ ] `Origin`/`Referer` are never used in place of authentication.
- [ ] Duplicate headers, casing, whitespace, and header sizes have explicit policies.
- [ ] Trace/request IDs are validated and never used as identities.
- [ ] Upstreams accept requests solely from authenticated gateways/service identities.
- [ ] Tests cover spoofing, request smuggling, direct upstream access, and HTTP/1.1–HTTP/2.
- [ ] Logs exclude tokens, cookies, API keys, and secret headers.

Headers are merely transport data; trustworthiness comes from the component that generated them and a verified trust boundary. When the edge strips forged values, proxies record forwarding metadata, applications build principals from verified credentials, and upstreams trust only valid gateway identities, headers cease to be shortcuts for spoofing users, tenants, IPs, or routes.
