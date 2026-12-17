# Stripping Client-Supplied Certificate Identity Headers Through Proxies

When a proxy terminates TLS connections on behalf of downstream services, the proxy can verify the client certificate and pass verified identity metadata to internal services over HTTP headers. This approach is useful because downstream services do not directly observe the initial TLS handshake. However, if the proxy preserves identity headers sent by a client from the Internet, a caller can self-declare a different identity and deceive downstream services.

The core principle is that **all certificate identity headers arriving from external clients must be treated as untrusted data**. A proxy at the trust boundary must strip those headers before processing the request, verify the actual certificate on the TLS connection, and then mint a new identity assertion in a defined format. Downstream services must trust assertions only when received from an authenticated proxy over a protected channel.

This lesson explains header spoofing risks, stripping and recreating headers, protecting proxy–backend transport, handling multiple proxies, and testing. The content falls under general security principles, independent of programming languages and deployment platforms.

## 1. Why Do Proxies Forward Certificate Metadata via Headers?

In reverse proxy, load balancer, or API gateway architectures, TLS typically terminates at the edge component. That component accepts client connections, executes the TLS handshake, validates certificates when mTLS is required, and forwards HTTP requests to internal services.

Downstream services receive connections only from the proxy. They do not directly see the client certificate from the original TLS handshake. So that services can tell which principal the proxy authenticated, the proxy may pass certain attributes via headers, such as:

- A header carrying verified certificate details, such as `X-Client-Cert`.
- A header carrying extracted identity or attributes, such as `X-Client-Subject` or `X-Client-Verify`.
- A header following a common convention such as `X-Forwarded-Client-Cert` (XFCC), when both sides agree on format and policy.

These names are only examples. No header name makes a value trustworthy by itself. Headers are HTTP data; trustworthiness derives from the component creating them, how incoming data is stripped, authentication of the sending proxy, and protection of the channel to the backend.

```text
External Client
       │
       │ TLS / mTLS
       ▼
┌───────────────────────────────┐
│ Proxy at Trust Boundary       │
│                               │
│ 1. Strip input identity hdrs  │
│ 2. Verify TLS certificate     │
│ 3. Mint new assertion         │
└───────────────┬───────────────┘
                │
                │ Authenticated proxy–backend channel
                │ Proxy-generated headers
                ▼
       Downstream Service
                │
                ▼
       Map principal
       and check permissions
```

If the proxy does not request a client certificate, it must not generate an assertion claiming the client authenticated with a certificate. When mTLS is mandatory, connections missing a certificate or carrying an invalid certificate must be handled under a rejection policy.

## 2. Risks of Preserving Client-Sent Headers

HTTP allows clients to include arbitrary headers in requests. Thus, a client can inject headers mimicking proxy-generated metadata:

```http
GET /private/report HTTP/1.1
Host: service.example
X-Client-Verify: SUCCESS
X-Client-Subject: CN=trusted-operator
X-Forwarded-Client-Cert: Subject="CN=trusted-operator";URI=spiffe://example.org/admin
```

If the proxy forwards these headers verbatim to the backend, the service may mistakenly believe the proxy verified a certificate and confirmed the `trusted-operator` identity. The caller need not possess the corresponding certificate; sending header strings suffices.

Possible consequences:

- **Principal spoofing:** a client claims to be another service or user.
- **mTLS bypass:** backend trusts a `SUCCESS` header even though the proxy verified no certificate.
- **Privilege escalation:** client declares a privileged Subject, SAN, or group to map to a high-privilege principal.
- **Confusion across proxy layers:** a downstream proxy cannot tell whether a header came from a trusted proxy or the original client.
- **Errors handling duplicate headers:** one component reads the first value, another reads the last value, or values are concatenated, producing inconsistent decisions.
- **Identity data leakage:** certificates or Subject DNs containing personal information are forwarded to services that do not need them.

This is a trust-boundary failure. A service may properly verify a proxy's certificate chain yet still suffer client-identity spoofing if it trusts headers forwarded unsafely by the proxy.

## 3. Mandatory Rule: Strip Untrusted Headers Before Minting Trusted Headers

An edge proxy must strip client-sent certificate identity headers before forwarding requests into the internal domain. Afterward, if and only if the certificate on the TLS connection has been successfully verified per policy, the proxy creates its own canonical headers.

Safe sequence:

1. Receive request from the external connection.
2. Delete all headers reserved for certificate identity or verification status that a client could supply.
3. Execute TLS/mTLS authentication on the actual connection.
4. Check verification results and policy: chain, trust anchor, validity, revocation, purpose, identifier, and proof of key possession.
5. If valid, generate a new set of headers from the proxy's own verification outcome.
6. If invalid or missing a certificate in mandatory mode, reject the connection or request per policy; do not forward client-declared values.
7. Send the request to the backend over a channel allowing only trusted proxies.

```text
Request from outside
        │
        ▼
Strip all spoofable identity headers
        │
        ▼
Verify certificate on actual TLS connection
        │
        ├─ Failed ──> Reject / do not mint assertion
        │
        └─ Passed
             │
             ▼
      Mint canonical headers from verification result
             │
             ▼
      Forward over trusted channel
```

Do not strip a header only when its value looks suspicious. Clients can send different header letter casings, multiple headers with the same name, or variants normalized by intermediaries. Use a governed header list and consistent HTTP processing rules.

## 4. Identifying Which Headers Must Be Stripped

Organizations must maintain a complete list of headers capable of carrying certificate identity or authentication status. This list must match proxy and backend configurations.

Commonly encountered names include:

| Example Header | Potential Content | Risk If Trusted from Client |
|---|---|---|
| `X-Client-Cert` | PEM certificate, encoded DER, or other representation | Client sends someone else's certificate or a fake certificate |
| `X-Client-Subject` | Subject DN or CN | Spoofs principal name |
| `X-Client-Issuer` | Issuer DN or CA | Spoofs trust domain or issuing CA |
| `X-Client-Verify` | Status such as `SUCCESS`, `FAILED` | Self-declares that proxy verified successfully |
| `X-Client-Fingerprint` | Certificate fingerprint | Claims an already-registered certificate |
| `X-Forwarded-Client-Cert` | Certificate details in forwarding format | Spoofs XFCC details or injects extra values |
| Organization custom headers | Principal ID, SAN, groups, or verified attributes | Spoofs principal or authorization attributes |

The real list must cover every header read by downstream backends or libraries. Never delete only documented names if legacy aliases, older headers, or custom headers remain active in applications.

HTTP field names are case-insensitive. Filtering must apply case-insensitively, even when proxies normalize headers into different forms. Repeated headers and multi-value merging must also be handled.

## 5. Beyond Deleting One Value: Handling Duplicate Headers and Variants

Some proxies, HTTP servers, or libraries retain multiple fields sharing the same name, merge them into a comma-separated string, or pick one value by order. If the edge layer strips one variant while a later layer still sees another value, spoofed identities can slip through.

Cases to control:

- Same header name appearing multiple times.
- Headers with casing differences.
- Aliases or legacy names representing the same attribute.
- Values containing commas, semicolons, or escape characters interpreted differently.
- First proxy strips the header, yet a subsequent proxy appends values from another source.
- HTTP/2 or HTTP/3 converted to HTTP/1.1 changing field representation.
- One component normalizing header names before filtering while another filters before normalizing.

A secure design should enforce a single canonical rule:

1. Parse headers strictly per HTTP protocol at the boundary.
2. Identify identity headers via case-insensitive name matching.
3. Remove all occurrences and all defined aliases.
4. Never append untrusted values onto proxy-generated headers.
5. Insert exactly one canonical value in the defined format.
6. Have backends reject duplicate, malformed, or wrong-source headers instead of arbitrarily picking one value.

If a proxy cannot guarantee removal of all variants before forwarding, do not use that header as an authentication basis at the backend.

## 6. Mint Assertions Only After the Proxy Verifies a Real Certificate

A proxy must derive identity metadata solely from the TLS handshake of the current connection being handled. Never take values from external headers, query parameters, cookies, or payload fields as proof that a certificate was verified.

When mTLS is required, the proxy must check per policy:

- Was a client certificate sent during the handshake?
- Does the path chain to an accepted trust anchor?
- Are signatures, validity window, and CA constraints valid?
- Is the certificate unrevoked per policy?
- Do EKU and Key Usage match client authentication?
- Does the identifier selected from SAN or approved profile match the expected principal?
- Did the client prove control of the corresponding private key during the handshake?

Only after mandatory conditions pass does the proxy record verified status or create a principal assertion. If the proxy permits connections without certificates, it must clearly separate unauthenticated-by-certificate status from authenticated status. Never set `X-Client-Verify: SUCCESS` on a connection merely because TLS encryption succeeded.

TLS can encrypt a connection without client certificate authentication. Thus, "TLS handshake succeeded" and "client certificate verified" are two distinct states.

## 7. Forwarding Minimal Necessary Identity

A proxy does not necessarily need to forward the entire PEM certificate or Subject DN to the backend. Forward only the attributes the service requires for principal mapping and authorization decisions.

An internal assertion might include:

| Attribute | Purpose |
|---|---|
| `principal_id` | Stable identifier mapped by proxy or identity system |
| `issuer_id` | Verified CA namespace or issuer |
| `certificate_fingerprint` | Reference to specific certificate for auditing or revocation |
| `spki_fingerprint` | Public-key reference if policy tracks key rotation |
| `auth_method` | Indicates identity was verified via client certificate/mTLS |
| `auth_time` | Timestamp of certificate authentication |
| `verification_status` | Verification outcome using clearly defined status values |
| `audience` or service target | Service or domain permitted to consume the assertion |

These are content examples, not a mandatory format. Avoid forwarding unnecessary sensitive attributes, especially when Subject DNs carry personal names, email addresses, or internal metadata. Never forward private keys in headers.

If the backend requires the entire certificate to run an additional check, the proxy can forward the verified public certificate in a standardized, size-bounded format. The backend must still verify that the request came from a trusted proxy and that the certificate corresponds to the original connection's verification outcome; merely parsing a certificate does not prove the client held the private key.

## 8. Protecting the Channel from Proxy to Backend

Stripping incoming headers and creating new ones solves only half the problem. The backend must also verify that the sender of the headers is indeed a proxy authorized to mint assertions.

Controls to coordinate:

- **mTLS between proxy and backend:** backend verifies the proxy's certificate; proxy verifies the backend's certificate per policy.
- **Network path restrictions:** backend accepts connections only from authorized proxies or service networks; do not expose backend ports publicly when design requires traversing the proxy.
- **Dedicated proxy identity:** grant assertion-creation rights only to governed proxies; avoid sharing one identity across unrelated components.
- **Backend authorization:** backend trusts identity headers only on connections presenting the right proxy principal.
- **Integrity protection:** if assertions cross multiple domains or cannot rely solely on TLS transport, consider signed assertions or tokens bound to audience, expiration, and issuer.
- **Proxy certificate management:** renew, rekey, revoke, and update trust stores across lifecycle.

If the backend is directly reachable by clients, an attacker can bypass the proxy and send forged headers straight to it. Therefore, filtering headers at the proxy is insufficient if the backend fails to authenticate connection sources and restrict access paths.

## 9. When Multiple Proxies or Gateway Tiers Exist

A request may traverse a CDN, load balancer, reverse proxy, API gateway, and internal service. Each tier must know which headers may be accepted, which must be stripped, and which proxies are trusted.

Example:

```text
Client
   │
   ▼
Edge Proxy (terminates mTLS)
   │  strip external headers, verify cert,
   │  create internal assertion
   ▼
Internal Gateway
   │  verify prior proxy, keep assertion only
   │  if source is in configured trust chain
   ▼
Backend
      verify gateway and validate assertion
```

Rules for proxy chains:

1. Clearly designate which proxy terminates TLS and validates client certificates.
2. Only that proxy or an authorized identity service may create the root assertion.
3. Each subsequent proxy must authenticate the sending proxy before trusting forwarded assertions.
4. Do not treat every internal IP address as a trusted source if the internal network hosts diverse workloads or users.
5. Explicitly specify which proxy is permitted to add, remove, or forward each header.
6. Prevent untrusted proxies from appending values to existing assertions.
7. Bound hop counts and define proxy-chain interpretation rules; do not rely on arbitrary `X-Forwarded-*` chains as sole proof.

If assertion provenance cannot be verified across every hop, strip that assertion and require re-authentication at an authoritative boundary.

## 10. Distinguishing Identity Headers from Address Forwarding Headers

Headers like `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, or `X-Forwarded-Proto` typically describe request routing metadata. They can also be spoofed by clients if proxies fail to strip and recreate them under trust rules.

Address-forwarding headers and certificate-identity headers serve different purposes:

| Header Group | Examples | Meaning | How to Trust |
|---|---|---|---|
| Forwarded source address | `X-Forwarded-For`, `Forwarded` | Request address or hops | Trust only values added by configured proxies per hop/trust-chain count |
| External host/protocol | `X-Forwarded-Host`, `X-Forwarded-Proto` | Original host or scheme used by client | Edge proxy must normalize and overwrite per actual connection |
| Certificate identity | `X-Forwarded-Client-Cert`, `X-Client-Subject` | Verified identity or certificate | Trust only when generated by authoritative proxy post-mTLS and backend authenticates proxy |
| Verification status | `X-Client-Verify` | Certificate verification result | Never accept from client; generated solely by verifier |

Do not use `X-Forwarded-For` to identify users or services. IP addresses can change, be shared, or sit behind NAT; they do not replace proof of private-key possession for a certificate.

## 11. Safe Normalization and Parsing of Header Values

After the proxy generates headers, the backend must still parse values according to a documented format. Subject DN, PEM, or XFCC strings may contain special characters, delimiters, and escaped values. If two components parse differently, one header can yield two different principals.

Principles:

- Choose a single format and document encoding, escaping, field order, and empty-value representation.
- Do not parse DNs by naively splitting on commas; use a compliant X.509/X.500 parser if DNs are truly needed.
- Never trust a standalone CN as a principal if identity policy mandates a URI SAN or another identifier.
- Cap header sizes and attribute counts to prevent resource exhaustion.
- Reject duplicate, malformed, truncated, or ambiguously interpretable values.
- Do not concatenate values from different sources into a composite identity.
- When using fingerprints, clearly specify the hash algorithm and hashed input (e.g., full DER certificate vs. SPKI).
- When using principal IDs, verify they belong to permitted issuers and service domains.

A backend should never assume a header "that looks like XFCC" is trustworthy. It must verify the proxy peer, assertion format, and audience scope before using values for principal mapping.

## 12. When Should the Backend Verify Certificates Directly?

Forwarding identity over headers is not the only option. Two architectures are common:

### 12.1. TLS Passthrough or Backend TLS Termination

The proxy forwards the TLS connection to the backend without terminating TLS. The backend directly performs the handshake and validates client certificates. In this model, the backend gets proof from the TLS connection itself and does not need to trust a header describing the certificate.

Its advantage is keeping the authentication boundary at the service consuming the identity. Its drawback is difficulty for proxies to inspect HTTP content, enforce certain application-layer policies, or share a unified TLS termination point. The architecture also depends on passthrough capabilities and operational requirements.

### 12.2. TLS Termination at Proxy and Forwarding Assertions

The proxy terminates TLS, verifies certificates, and passes an identity assertion over a protected proxy–backend channel. This suits centralized TLS or shared gateways, yet requires strict governance over header stripping, assertion creation, proxy authentication, and internal transport protection.

| Criterion | Backend Verifies TLS Directly | Proxy Verifies Then Forwards Assertion |
|---|---|---|
| Component verifying client cert | Backend | Edge proxy |
| Identity proof reaching backend | Direct TLS handshake | Proxy-generated assertion |
| Header spoofing risk | Lower since headers are not root proof | Requires stripping external headers and authenticating proxy |
| TLS management | Can be distributed across many backends | Centralized at proxy/gateway |
| Internal protection needs | Protect direct TLS connections | Protect proxy–backend channel and assertions |

Neither choice is automatically safe if misconfigured. Place the verification boundary where provenance, integrity, and identity policy can be reliably enforced.

## 13. Handling Connections Without Certificates or Failed Verification

Some proxies permit TLS without requiring a client certificate, or support optional verification. This must be explicitly reflected in assertions and backend policies.

States to distinguish:

- `authenticated`: client certificate verified per policy.
- `no-client-certificate`: connection did not provide a client certificate.
- `verification-failed`: certificate was provided but verification failed.
- `not-required`: endpoint does not require certificate-based client authentication.

Actual status names may differ, yet do not collapse these cases into a single `SUCCESS` value or let an absent header carry ambiguous meanings.

If an endpoint requires mTLS, `no-client-certificate` and `verification-failed` must lead to rejection per policy. If an endpoint allows access without a certificate, the backend must treat the principal as unauthenticated by certificate and grant only public or explicitly defined permissions. Never keep client-sent identity headers to fill the gap.

## 14. Binding Assertions to the Right Service and Timestamp

An identity assertion must not be reused arbitrarily across services. If headers created by a proxy for Backend A are forwarded to Backend B, Backend B could mistakenly treat that assertion as issued for itself.

To reduce risk:

- Bind assertions to an audience or target service name.
- Include authentication timestamp or short expiration if assertions are stored or reused.
- Scope assertions to a single request or internal connection by design.
- Prevent clients from transferring assertions across tenants, environments, or endpoints.
- When using signed tokens/assertions, verify issuer, audience, expiration, algorithms, and signing-key status.
- When using headers solely over internal mTLS, ensure backends verify the proxy peer identity and the proxy is authorized only for specific services.

Client certificate replacement, revocation, or principal changes must be reflected in assertion policy. Never let cached headers or internal tokens outlive what identity policy permits.

## 15. Handling Certificate Data and Privacy

Full public certificates are not secret like private keys, yet they can contain personally identifiable information, internal names, emails, organizational units, or system metadata. Forwarding full certificates in headers to many services expands data exposure and request sizes.

Apply data minimization:

- Forward only principal IDs or attributes required by the backend.
- Do not forward full Subject DNs if the backend needs only a stable identifier.
- Never forward private keys, passwords, secret tokens, or reusable credentials.
- Limit logging full header values; favor principal ID, issuer ID, and fingerprint when needed for investigation.
- Restrict log read access because certificate metadata can expose internal structure.
- Enforce header size limits and reject oversized certificates/values per policy.
- Define retention periods and processing purposes for identity data.

## 16. Testing Header Spoofing Resistance

Testing must prove that clients cannot control the identity observed by the backend. Do not test only the happy path with a valid certificate.

| Test Case | Expected Result |
|---|---|
| Client sends `X-Client-Verify: SUCCESS` without cert | Proxy strips header; backend treats as unauthenticated |
| Client sends Subject DN of admin principal | Header stripped; principal derived only from verified cert |
| Client sends fake XFCC | Proxy strips all input values and mints new assertion if mTLS passes |
| Client sends multiple headers with same name | All input values stripped; no arbitrary first/last selection |
| Header name uses varied letter casing | Still detected and stripped |
| Client sends both old and new aliases | All untrusted aliases stripped |
| Invalid certificate or wrong CA | No success assertion created; rejected per policy |
| Endpoint requires mTLS but client sends no cert | Connection/request rejected |
| Client sends headers directly to backend | Backend unreachable directly or rejects non-trusted proxy peer |
| Intermediate proxy outside trust chain adds header | Next component rejects assertion or that proxy |
| Malformed or oversized assertion header | Backend rejects safely and logs appropriate error |
| Assertion carries another service's audience | Backend rejects |
| Certificate revoked after assertion issuance | System enforces expiration/invalidation of assertions and sessions |
| Proxy–backend uses untrusted certificate | Backend rejects proxy connection |

Test across the full actual path: CDN, load balancer, reverse proxy, gateway, and backend. Testing a single proxy in isolation does not prove other tiers fail to append or restore untrusted headers.

## 17. Operations, Rotation, and Incident Response

Identity headers form part of the security contract between proxies and backends. When changing proxies, header configurations, or CAs, update and test in sync.

Operational tasks:

1. Maintain the inventory of permitted identity headers and aliases to strip.
2. Version assertion formats and coordinate proxy/backend upgrades.
3. Rotate proxy certificates and update backend trust stores on schedule.
4. Monitor backend connections from unexpected sources or assertions with anomalous issuers/audiences.
5. Track client certificate verification errors, missing-cert rates, and rejected requests.
6. Upon detecting spoofed headers, determine which backends trusted the value, affected principal scope, and executed actions.
7. Revoke or invalidate associated internal assertions, tokens, or sessions where mechanisms allow.
8. Audit logs and configurations to ensure no direct bypass path around proxies remains.

If a backend ever trusted headers from arbitrary sources, review access decisions made using those headers. Fixing current proxy configuration alone may be insufficient if forged assertions were cached or internal sessions remain active.

## 18. Common Implementation Mistakes

- **Overwriting only one header without stripping aliases:** another name may still take precedence at the backend.
- **Stripping headers only when mTLS succeeds:** fake headers survive on no-certificate or failed-verification branches.
- **Trusting `X-Client-Verify: SUCCESS` from HTTP:** status must come from proxy verification, never client claims.
- **Allowing direct backend access:** attackers bypass the proxy and send forged assertions.
- **Trusting every host on the internal network:** internal networks are not identity boundaries; authenticate proxies.
- **Letting multiple proxies mint assertions unchecked:** blurs identity origin and accountability.
- **Merging multiple header values:** backend may read a different value than the proxy or intermediary.
- **Using raw Subject/CN as permissions:** proxy-generated headers still require policy-based mapping and authorization.
- **Forwarding entire certificates unnecessarily:** increases data leakage and parsing error risk.
- **Omitting audience or target-service checks:** assertions can be replayed at another backend.
- **Neglecting revocation and permission changes:** stale assertions may continue being trusted after incidents.
- **Confusing TLS encryption with successful mTLS:** a TLS connection may lack client certificate authentication.

## 19. Pre-Production Proxy Review Checklist

Before allowing backends to trust certificate identity headers, confirm:

- The edge proxy is the sole component, or explicitly delegated component, verifying client certificates.
- All client-supplied identity and verification-status headers are stripped prior to forwarding.
- Filtering rules handle case-insensitivity, duplicate headers, aliases, and protocol normalization.
- The proxy creates assertions only after verifying the certificate on the actual TLS connection.
- No success verification status is emitted when certificates are missing or verification fails.
- Assertions contain only needed attributes, carry clear origin, and never contain private keys.
- Backends accept connections only from authenticated proxies, preferring mTLS plus network restrictions.
- Backends reject headers when the peer is not a trusted proxy or the assertion has invalid format/audience.
- Multi-proxy chains define add, strip, and verification rules per hop.
- Backends map principals and check permissions separately; never grant access from raw CN or Subject alone.
- Size limits, logging policies, and identity data protections are enforced.
- Procedures exist for proxy certificate rotation, revocation, assertion invalidation, and incident response.
- Tested header spoofing, direct backend bypass, duplicate headers, and paths across all proxy tiers.

## 20. Key Principles to Remember

Certificate identity headers are merely a way to pass assertions from proxies to backends; the headers themselves are not authentication proof. External clients can send arbitrary header names and values, so edge proxies must strip all untrusted identity headers before minting canonical values from actual mTLS verification results. Backends must trust assertions only when connections arrive from authenticated proxies over protected channels and assertions have valid format, matching audience, and active validity.

A secure deployment must govern the entire proxy chain, handle duplicate headers and aliases consistently, minimize forwarded data, separate authentication from authorization, and test direct access paths to backends. If a header's provenance cannot be proven, treat it as untrusted data and do not use it to determine principals.

## References

- RFC 9110 — HTTP Semantics, fields and header processing sections.
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3.
- RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens (reference for binding identity to certificates).
- Envoy Proxy documentation — X-Forwarded-Client-Cert (XFCC) header processing and sanitization, if using the XFCC format.
