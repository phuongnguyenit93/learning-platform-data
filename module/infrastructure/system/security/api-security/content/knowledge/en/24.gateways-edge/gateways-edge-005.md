# Preserving identity context safely across proxies

Reverse proxies, ingresses, and API gateways typically sit in front of applications to terminate TLS, route requests, balance load, or apply policies at the edge. After a proxy forwards a request to a backend, several properties of the original connection may have changed: the peer address seen by the backend is the proxy's address, the scheme may change from HTTPS to HTTP on the internal leg, the hostname may be rewritten, and the path may have prefixes added or stripped.

To help the application build URLs, write audit logs, set cookies, and evaluate policies correctly, proxies commonly pass original identity/context metadata via HTTP headers such as `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, or `X-Forwarded-Host`. These headers are useful yet dangerous: clients can forge headers themselves, proxies can chain values improperly, backends can mistakenly trust an untrusted hop, or user identity can be reduced to a self-declared header.

**Preserving identity context safely across proxies** means retaining the necessary context of the original request across the proxy chain while verifying the origin of each piece of metadata. Backends must trust metadata only from proxies within a configured trust boundary; user identity and access rights must still be verified via credentials or integrity-protected delegation mechanisms.

## 1. Why do proxies alter request context?

Suppose a client calls an API through two proxy layers:

```text
Client
  | HTTPS api.example.com
  v
Edge Load Balancer
  | Internal HTTP or mTLS
  v
API Gateway
  | Internal HTTP or mTLS
  v
Spring Boot Service
```

The application may see only:

```text
remote address = 10.20.4.15 (gateway)
scheme         = http
server name    = orders-service
server port    = 8080
request path   = /internal/orders/123
```

Whereas the original external request was:

```text
https://api.example.com/api/v1/orders/123
```

If the application uses current socket properties directly to construct redirects, callback URLs, links in emails, or cookies, the scheme/host can be wrong. If it uses `remoteAddr` as the client IP, logs and rate limits record the gateway's address instead of the client's. If the backend trusts arbitrary headers to reconstruct user identity, attackers can self-supply `X-User-Id` or `X-Role`.

Therefore, distinguish three categories of information:

| Context type | Examples | Trusted source required |
|---|---|---|
| Original connection | Client IP, scheme, host, port | Proxy that verified the original connection and overwrote inbound metadata |
| Routing | Public path, upstream path, prefix | Gateway/ingress with an explicit route configuration |
| Identity and permissions | User, service principal, tenant, scopes | Verified token/session/certificate and application policy |

A header named `X-Forwarded-*` does not become trustworthy simply because the request arrived from a private network. Verify the peer proxy and header rules before using it.

## 2. Distinguishing client IP from user identity

Client IP reflects the network endpoint observed by the proxy. It is not a user identity. One IP may be shared by many users behind NAT, VPNs, corporate proxies, or mobile carriers; conversely, a single user may change IPs within the same session.

User identity is typically established from a verified session or access token. Service identity is established from mTLS, workload identity, or client credentials. Never infer a user from an IP and never derive permissions from a client-supplied header.

For example, the following headers are not trustworthy credentials without origin-protection mechanisms:

```http
X-User-Id: user-42
X-Role: ADMIN
X-Tenant-Id: tenant-a
X-Authenticated: true
```

If the backend accepts these values directly from clients, callers can alter them to impersonate other users or grant themselves roles. If the gateway authenticates the user and passes context downstream, the gateway must strip matching client-sent headers, construct new metadata from the verified identity, and secure the gateway-to-backend leg. The backend must authenticate the gateway or a signed token before consuming the context.

## 3. Common forwarding headers

### `Forwarded` per RFC 7239

`Forwarded` is the standardized header defined in RFC 7239, carrying parameters such as:

- `for`: the previous client/proxy address.
- `by`: the proxy adding the entry.
- `host`: the host received in front of the proxy.
- `proto`: the scheme received in front of the proxy.

Example:

```http
Forwarded: for=198.51.100.24;proto=https;host=api.example.com
```

The header can contain multiple comma-separated elements, and values may require quoting. IPv6 addresses, ports, and quoted strings make naive string splitting error-prone. Use an RFC-compliant parser instead of custom regex parsing.

### `X-Forwarded-*` headers

`X-Forwarded-*` headers are widespread conventions across the proxy ecosystem:

| Header | Common meaning |
|---|---|
| `X-Forwarded-For` | List of IP addresses along the proxy chain |
| `X-Forwarded-Proto` | Scheme used by the client when connecting to the first proxy, typically `http` or `https` |
| `X-Forwarded-Host` | Host sent by the client to the front-facing proxy |
| `X-Forwarded-Port` | Public port the client connected to |
| `X-Forwarded-Prefix` | Public path prefix stripped or rewritten by the proxy |

These are convention-based headers, not self-authenticating proof. Names, concatenation rules, and chain ordering can vary between proxies. Organizations must define a uniform contract for each hop.

### Proxy-specific headers

Some proxies use proprietary headers such as `X-Real-IP`, `X-Original-URL`, `X-Rewrite-URL`, or `X-Forwarded-Client-Cert` (XFCC). Never trust a header merely because it looks familiar. Understand which proxy creates it, whether the proxy strips client-sent values, whether the backend is directly reachable, and whether the value is signed/verified or relies purely on network controls.

## 4. Key principle: strip untrusted headers at the first trust boundary

Clients can send any header allowed by the protocol. For example, an attacker calls directly:

```http
GET /api/v1/profile HTTP/1.1
Host: api.example.com
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.internal.example
X-User-Id: admin
X-Role: SUPER_ADMIN
```

If the edge proxy leaves these headers intact and the backend trusts them, the attacker can spoof IPs, hosts, schemes, or user contexts.

At the first proxy trusted by the organization:

1. Determine the real peer address from the socket or metadata provided by a trusted load balancer.
2. Strip client-supplied forwarding headers unless they arrive from an already verified trusted proxy.
3. Regenerate or overwrite headers using the connection attributes the proxy actually observed.
4. Across multiple hops, explicitly specify which proxy appends and which preserves/normalizes.
5. Disallow clients from setting identity headers such as `X-User-Id`, `X-Role`, `X-Tenant-Id`, or `X-Authenticated`.
6. Forward verified context to the backend only over a protected connection with restricted ingress sources.

Do not blindly apply a rule to "strip all `X-Forwarded` headers" at every hop: internal proxies need to pass verified metadata to subsequent hops. The right rule is stripping untrusted input at the ingress boundary and preserving/appending strictly per contract across proxies in the trust chain.

## 5. Reading `X-Forwarded-For` properly

An example chain:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.10, 10.20.4.15
```

This can represent the client and proxies in order, though ordering and appending depend on configuration. A common mistake is always taking the first element as the client IP. If the proxy failed to strip a prior client-supplied header, an attacker can prepend `127.0.0.1` or an allowlisted IP as the first element.

### Rely on the actual peer and trusted proxy list

The backend must know whether the current socket peer belongs to a trusted proxy. If a request arrives directly from an address not in the trusted proxy list, ignore forwarding headers and use the actual socket peer address.

When the proxy chain is appended by convention, walk from right to left across the list, skipping hops in the configured trusted-proxy ranges, and stop at the first untrusted address. The exact algorithm depends on the proxy chain and server/framework implementation; never rely solely on hop counts or fixed indices when topology can change.

Illustrative example:

```text
X-Forwarded-For: client, public-proxy, internal-gateway
                                      ^ socket peer

1. Verify the socket peer is a trusted internal-gateway.
2. Walk backward according to the append convention.
3. Skip proxies whose addresses fall inside the trusted-proxy configuration.
4. Select the first hop outside the trust list as the observed client address.
```

If the edge proxy always overwrites `X-Forwarded-For` with its observed peer IP, and internal proxies append their observed peer IPs, the chain stays easier to reason about. Configure and test the actual behavior of every proxy.

### Trusted proxy lists must be specific

Never configure trust for all private IP ranges merely because proxies run inside an internal network. A compromised workload in the same VPC can send forged headers if the backend trusts every private IP. Include only the exact subnets or identities of actual proxies in the trust list; keep this list synchronized with infrastructure and test during autoscaling or network changes.

IPv6, IPv4-mapped IPv6, ports, whitespace, and unusual address formats must also be parsed accurately. Never use unnormalized IP strings as rate-limit keys or security evidence.

## 6. Preserving scheme and host safely

Once TLS terminates at the edge, the proxy-to-backend leg may use internal HTTP. The backend sees scheme `http` even though the client used HTTPS. `X-Forwarded-Proto: https` or `Forwarded: proto=https` allows the application to recover the original scheme.

Scheme and host affect:

- Redirects and absolute URLs in responses.
- Email verification links, OAuth/OIDC callbacks, and webhook URLs.
- `Secure` cookies, canonical URLs, and HSTS behavior.
- CORS origin validation and absolute links in documents.
- Audit/log entries displaying request URLs.

`X-Forwarded-Host` can also be abused for Host Header Injection if the application uses it to build links or password-reset URLs without validating the host. Configure an allowlist of public hosts; never use an arbitrary host from the request to construct sensitive URLs.

### Practical rules

- Trust `proto` and `host` only from verified proxies.
- Accept only expected schemes, typically `https` for public APIs.
- Validate the host against an allowlist of valid domains; never accept unknown hosts simply because a proxy forwarded them.
- Never build password-reset or OAuth callback links from unverified host headers.
- Session cookies must explicitly set `Secure`, `HttpOnly`, and `SameSite` appropriately; forwarded proto does not replace proper cookie configuration.
- Emit HSTS at the public TLS boundary or according to a tested architecture.

## 7. Preserving paths and prefixes when the gateway rewrites

A gateway may expose `/public/api/orders/123` and strip the `/public` prefix before forwarding `/api/orders/123` to the backend. Some systems use `X-Forwarded-Prefix` or a `Forwarded` extension to inform the application of the public prefix.

Path context affects:

- URLs generated in responses and OpenAPI server URLs.
- Login/logout redirects and callbacks.
- Cookie `Path` attributes.
- Route matching, authorization, and auditing.
- Canonicalization and path traversal defenses.

Never trust `X-Original-URL`, `X-Rewrite-URL`, or `X-Forwarded-Prefix` sent by the client. The proxy must strip inbound values and generate fresh ones according to route rules. Backend and gateway must agree on the canonical path evaluated by the authorization layer.

Pay close attention to encoded slashes (`%2F`), dot segments (`..`), repeated slashes, double percent encoding, and normalization differences between the gateway and framework. If the gateway authorizes `/users/123` while the backend decodes or normalizes it to `/users/admin`, an authorization bypass can occur. Canonicalize consistently, reject ambiguous representations, and test both layers.

## 8. Never pass user identity via self-declared headers

A gateway may authenticate a user's access token and need to pass user context to the backend. Do not simply attach:

```http
X-User-Id: user-42
X-Tenant-Id: tenant-a
X-Role: ADMIN
```

and assume the backend will trust them. If the backend can be reached directly, called by another service, or receive forged headers, callers can escalate privileges.

Safer options:

### Backend verifies the access token itself

The gateway forwards the original bearer token when architecture allows, and the backend independently verifies signature/introspection, issuer, audience, expiration, and scopes. The token must be issued for the target resource server. Never forward a token merely because it was valid at the gateway; `aud` might be restricted to the gateway alone.

### Token exchange or delegated tokens

The gateway or backend exchanges the incoming token for a new token scoped specifically to the downstream service. The new token carries the minimal audience, scope, and lifetime required, and expresses delegation context via the authorization server. This fits scenarios where each service needs a distinct trust boundary and permission set.

### Signed identity assertions

In a well-defined architecture, the gateway can issue a signed assertion containing subject, issuer, audience, expiry, and necessary claims. The backend must verify signature, issuer, audience, expiry, and replay policy. Never use an unsigned self-declared JSON header as an identity assertion.

Do not invent custom identity header protocols when standard OAuth/OIDC tokens or supported delegation mechanisms can be used. Custom mechanisms require canonicalization, key management, rotation, replay protection, and equivalent testing.

## 9. Distinguishing service identity, user identity, and actor

In requests spanning multiple services, multiple identities may coexist:

| Component | Meaning | Example |
|---|---|---|
| Client/user subject | User initiating the action | `user-42` |
| Calling service | Workload calling the backend | `orders-service` |
| Gateway/proxy | Intermediary forwarding infrastructure | `edge-gateway` |
| Delegated actor | User on whose behalf the service acts | `user-42` with verified delegation |
| Resource owner/tenant | Owner of the accessed data | `tenant-a` |

The backend needs to know which calling service connected and, when business logic requires it, on whose behalf the action is executing. A service may be permitted to call an endpoint yet lack access to all tenants. A user may be allowed to read an object, yet the calling service lacks the required scope. The final decision must evaluate both per policy.

Never merge `sub`, `client_id`, `azp`, `act`, or tenant claims into a generic `userId` field without understanding the token profile's semantics. Claim names and meanings depend on the authorization server/protocol; publish a contract and verify it at the resource server.

## 10. Protecting client certificate context across TLS termination

Some architectures terminate mTLS at the edge proxy and forward client certificate details to the backend via headers like `X-Forwarded-Client-Cert`. This is sensitive data because the backend may rely on it to identify workloads or partners.

If using this approach:

1. The edge proxy must actually verify the client certificate during the TLS handshake against CA, expiry, EKU, and trust policies.
2. The proxy must strip any client-sent XFCC/client-certificate headers before generating fresh metadata.
3. The proxy must explicitly configure the level of detail forwarded (e.g., subject/SAN/fingerprint), avoiding sending entire certificates or unneeded fields.
4. The backend must accept connections only from verified proxies, ideally using mTLS on the proxy-to-backend leg.
5. The backend must trust XFCC only from authorized peer proxies and validate format/issuer context per contract.
6. Never treat certificate headers as standalone proof if any caller can connect directly to the backend.

If the backend requires independent certificate authentication, implement end-to-end mTLS or use workload identity. Forwarded certificate metadata is not equivalent to the backend performing TLS client authentication itself.

## 11. Hop-by-hop headers and header normalization

Not every header may be forwarded across proxies. HTTP defines hop-by-hop headers such as `Connection`, `Keep-Alive`, `Proxy-Authenticate`, `Proxy-Authorization`, `TE`, `Trailer`, `Transfer-Encoding`, and `Upgrade` (depending on protocol context). Proxies must process these headers properly rather than forwarding them verbatim as end-to-end metadata.

The `Connection` header can also list custom headers meaningful only to a single hop; the proxy must strip those nominated headers before forwarding. Otherwise, hop-specific metadata or control headers could leak into the backend.

### Duplicate headers and request smuggling

Proxies may interpret duplicate headers, header name casing, whitespace, or conflicting `Content-Length`/`Transfer-Encoding` differently. Disagreement between edge and backend can enable request smuggling or cause two layers to enforce policies on two different requests.

Measures:

- Normalize headers at the edge using a supported HTTP parser.
- Reject requests with ambiguous framing or invalid duplicate critical headers.
- Never join sensitive header values arbitrarily outside the defined contract.
- Cap total header bytes and header counts.
- Keep proxies/servers updated to handle HTTP/1.1, HTTP/2, and protocol translation properly.
- Test behavior when the gateway downgrades HTTP/2 to HTTP/1.1 or vice versa.

For identity/forwarding headers, enforce a single canonical source and an explicit duplicate rule. If unexpected multiple values arrive, reject or normalize at the trust boundary; never let each layer pick a different value.

## 12. Never confuse trace context with identity context

`traceparent`, `tracestate`, `X-Request-Id`, or correlation IDs help stitch requests across services. They do not prove who is calling and grant zero permissions.

Clients may supply trace IDs or request IDs. The system can accept them after validating format/length or generate fresh IDs at the edge. Never use trace IDs as session IDs, authorization tokens, or keys to access sensitive logs.

When propagating trace context:

- Follow W3C Trace Context or your chosen tracing contract.
- Cap size and reject malformed values.
- Never place user emails, tokens, or personal data in `tracestate`/baggage.
- Optionally generate a fresh trace or mark context untrusted per policy when arriving from the Internet.
- Record verified identities in separate log/tracing attributes, never extracted from trace headers.

## 13. Configuring Spring Boot to handle forwarded headers

Spring Boot supports forwarded-header strategies via `server.forward-headers-strategy`. Example:

```yaml
server:
  forward-headers-strategy: framework
```

Common values include `none`, `native`, and `framework`:

- `none`: disables automatic forwarded-header handling.
- `native`: uses the web server/container's native support, such as Tomcat's `RemoteIpValve` when configured.
- `framework`: uses Spring Framework's forwarded-header processing.

Choose the strategy matching your proxy/container and verify behavior with integration tests. Avoid enabling multiple processing layers simultaneously without understanding ordering, as headers can be processed twice or produce unintended results.

### Trust boundaries matter more than properties

This property alone does not define which proxies are trusted across every deployment. If the application is reachable directly from the Internet or untrusted workloads, attackers can send fake `X-Forwarded-For`, `X-Forwarded-Proto`, or `Forwarded` headers. Therefore:

- Expose backends only through managed proxies/gateways; block direct access with network policies/firewalls/security groups.
- Configure the first proxy to strip forged headers and regenerate trusted values.
- Configure trusted proxy ranges/hops at the container when native support allows.
- Never use forwarded metadata to authenticate users or grant roles.
- Verify `request.getRemoteAddr()`, `getScheme()`, `isSecure()`, `getServerName()`, and generated URLs behind a real proxy.

With Tomcat, `RemoteIpValve` can use `internalProxies`, `remoteIpHeader`, and `protocolHeader`. Restrict `internalProxies` to actual topology; never use overly broad patterns. Exact property names depend on Spring Boot/Tomcat versions and should be checked against your active configuration.

## 14. Principle-based gateway configuration example

The following pseudoconfiguration illustrates the required logic, not syntax for a specific gateway product:

```text
on request from client:
    peer = socket.remoteAddress

    # Reject self-declared forwarding context from the Internet.
    remove request headers:
        Forwarded
        X-Forwarded-For
        X-Forwarded-Proto
        X-Forwarded-Host
        X-Forwarded-Port
        X-Forwarded-Prefix
        X-User-Id
        X-Role
        X-Tenant-Id
        X-Forwarded-Client-Cert

    verifiedClientIp = peer
    verifiedScheme = tls.handshake ? "https" : "http"
    verifiedHost = validateAllowedHost(request.host)

    set Forwarded/X-Forwarded metadata from verified values
    authenticate user or client credential
    authorize edge-level route policy
    connect to backend over protected network/mTLS
```

If a load balancer sits in front of the gateway, the `peer` observed by the gateway may be the load balancer. In that case, accept context from the load balancer only if the gateway verifies the connection source and the load balancer stripped/overwrote inbound headers. The trust chain must be configured explicitly from edge to backend, never relying on header names alone.

The gateway can forward verified tokens or delegated tokens to the backend per contract. If passing identity context via dedicated headers, require signatures or an integrity-protection mechanism, and ensure the backend verifies the source before trusting it.

## 15. Protecting the proxy-to-backend leg

Even when the edge constructs headers accurately, the leg to the backend still requires protection. If any workload on the network can call the backend directly and set `X-User-Id`, `X-Forwarded-For`, or XFCC, the trust boundary is broken.

Combine these controls:

- Network policies/firewalls allowing only necessary proxies/gateways to reach the backend.
- mTLS or workload identity so the backend verifies callers are permitted gateways/services.
- Backend verification of token/audience/scopes or signed assertions when user context is needed.
- Gateway stripping of client-supplied headers and metadata normalization prior to forwarding.
- No public listeners or direct paths on the backend bypassing the gateway when policy relies on the edge.
- Every service still enforcing endpoint, object, tenant, and business authorization.

Never mistake mTLS for authorization. A gateway certificate proves the technical caller; it does not prove an end user has permission to read a specific object.

## 16. Impact on cookies, redirects, and generated URLs

Applications often construct absolute URLs from observed scheme/host/path. Flawed forwarded context can cause:

- Redirects downgrading from HTTPS to HTTP, weakening protections or causing redirect loops.
- Account verification/password-reset links pointing to attacker-controlled domains if host headers are trusted.
- OAuth/OIDC redirect URIs or callbacks failing allowlist checks.
- Cookies missing `Secure` because the backend believes the request arrived over HTTP.
- Cookies receiving incorrect `Path` values after gateway prefix rewrites.
- CORS or origin validation relying on spoofed host/proto headers.

Never use forwarded hosts to dynamically expand allowed origin or callback lists. Configure explicit public base URLs for sensitive flows. For cookies, set security attributes explicitly and test through real HTTPS termination.

## 17. Testing preserved identity context

Tests must run across the entire proxy chain, not just MockMvc controller tests. Key scenarios:

| Category | Test case |
|---|---|
| Spoofing | Client sends forged `X-Forwarded-For: 127.0.0.1`, `X-Role: ADMIN`, or `X-User-Id` |
| Direct access | Call backend bypassing gateway; forwarding headers must be ignored or connection blocked |
| Proxy chain | Single, double, and multi-hop chains; resolve true client IP per trusted proxy list |
| Untrusted peer | Request from non-trusted IP carrying forwarding headers |
| Duplicate headers | Repeated `Forwarded`, `X-Forwarded-For`, `Host`, or identity headers |
| Host/scheme | Unknown hosts, HTTPS termination, internal HTTP, redirects, and secure cookies |
| Path rewrite | Stripped prefixes, encoded slashes, dot segments, and double encoding |
| Credential forwarding | `Authorization`/cookies never sent to wrong origins or wrong audiences |
| Client certificates | Client-sent fake XFCC stripped; only certificate metadata from trusted proxies accepted |
| Header parsing | IPv6, quoted strings, comma chains, whitespace, and malformed values |
| HTTP protocol | HTTP/2-to-HTTP/1.1, hop-by-hop headers, and anomalous framing |
| Trace context | Forged trace IDs grant no permissions; baggage contains no secrets |
| Audit/rate limit | Client IP and actor logged from accurate sources; limits cannot be bypassed via forged headers |

Tests must verify both what the application observes and its authorization outcomes. For example, a request spoofing `X-Role: ADMIN` must not return admin data; direct-to-backend requests must not establish user context; unknown hosts must not appear in reset links.

## 18. Monitoring and forensics

Logs should record normalized fields:

- Socket peer/proxy identity and source of forwarding context.
- Resolved client IP along the trusted proxy chain, plus confidence/source.
- Verified scheme, host, and public path.
- Calling service identity, user subject, and tenant derived from verified credentials.
- Route template, method, status, policy decision, and request/trace ID.
- Proxy hop count or malformed/duplicate forwarding header flags.

Never log raw access tokens, cookies, API keys, private keys, or full XFCC payloads unnecessarily. Never rely on unverified IPs/headers as the sole basis for investigations or account lockouts.

Alert when backends receive calls from peers outside the trust list, anomalous forwarding headers, hosts outside the allowlist, direct access bypassing the gateway, user contexts mismatching tokens, or spikes in rejections from malformed headers. Logs must clearly separate `observed client IP` from `authenticated subject`.

## 19. Checklist for preserving identity context safely across proxies

- [ ] Clearly define trust boundaries and the list of proxies/gateways permitted to emit forwarding metadata.
- [ ] Edge proxies strip or overwrite client-supplied forwarding headers.
- [ ] Backends read forwarded metadata only when the peer is a verified proxy.
- [ ] `X-Forwarded-For` is parsed along the trust chain; never blindly take the first element.
- [ ] Trusted proxy ranges/hops are explicit, never trusting entire private networks.
- [ ] Scheme and host are validated; never construct sensitive URLs from arbitrary hosts.
- [ ] Path/prefix rewrites are normalized identically between gateway and authorization layer.
- [ ] User identity is never trusted from self-declared `X-User-Id`, `X-Role`, or `X-Tenant-Id`.
- [ ] Tokens are verified at the resource server or exchanged for tokens with matching audience/scopes.
- [ ] Service identity and user identity are kept distinct; delegation carries integrity protection.
- [ ] XFCC/client-certificate headers are trusted only from verified proxies that stripped client values.
- [ ] Hop-by-hop and duplicate headers are handled properly; ambiguous request framing is rejected.
- [ ] Trace/correlation IDs are never used as credentials or authorization inputs.
- [ ] Backends are shielded from direct access; proxy-to-backend legs use network controls and mTLS/workload identity where appropriate.
- [ ] Spring/container forwarded-header strategies are configured once and tested against actual topology.
- [ ] Tests cover spoofing, multi-hop chains, IPv6, host injection, path rewrites, and direct backend access.
- [ ] Logs distinguish proxy peers, observed client IPs, service principals, and user subjects.

## Conclusion

Proxies alter the peer address, scheme, host, and sometimes the path seen by backends. Forwarded headers help restore original request context, yet remain safe only when created and propagated across an explicit trust chain. Strip self-declared metadata at the edge, authenticate each proxy, parse `X-Forwarded-For` via trusted proxy lists, validate hosts/schemes/paths, and secure the proxy-to-backend leg. User identity must derive from verifiable tokens, sessions, or assertions; client IPs, trace IDs, and custom headers are not credentials. When gateway, container, and application layers share one contract and undergo end-to-end testing, systems preserve context accurately without turning proxies into identity-spoofing vectors.
