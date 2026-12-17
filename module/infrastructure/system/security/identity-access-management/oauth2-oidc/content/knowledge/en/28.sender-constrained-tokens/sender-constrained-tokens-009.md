# Proxy TLS Termination and Its Impact on mTLS

Mutual TLS (mTLS) authenticates a client using a certificate right inside the TLS handshake. When a client connects directly to a Resource Server, the server can inspect the certificate presented by the client on that exact connection. However, in real-world architectures, TLS is commonly terminated at a load balancer, reverse proxy, API gateway, or ingress before the request reaches the service. In that case, the backend sees only a new TLS connection from the proxy; it does not automatically see the certificate used by the external client.

This directly affects OAuth 2.0 Mutual-TLS Client Authentication and certificate-bound access tokens under RFC 8705. If a proxy terminates TLS, the backend must not mistake the proxy's certificate for the original client's certificate. The architecture must define which component validates the external certificate, how certificate information is reliably passed across the proxy, and where the access token's `cnf.x5t#S256` binding is checked. A header sent by the client itself is not proof of mTLS.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 used for authorization from OpenID Connect used for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the general protocol and security architecture level and does not depend on Java, Spring, or Spring Security.

## 1. Where Does mTLS Validate the Certificate?

In mTLS, the client presents a certificate during the TLS handshake. The server checks the certificate chain, trust anchors, validity period, key usage, and identity policy. If validation succeeds, the TLS connection is established with a client identity proven by the corresponding private key.

In OAuth:

- **mTLS client authentication:** the client uses a certificate to authenticate to the Authorization Server at the token endpoint or another configured endpoint.
- **Certificate-bound access token:** the Authorization Server issues an access token bound to the client's certificate; the Resource Server verifies that the certificate on the API connection matches the thumbprint in the token, per RFC 8705.

These two capabilities are related but not identical. A client can use mTLS to authenticate at the token endpoint while the access token remains a standard bearer token. Only when the Authorization Server issues a certificate-bound token and the Resource Server enforces binding checks is the token bound to the certificate at the API.

## 2. What Changes When a TLS-Terminating Proxy Is Present?

Suppose a client connects over HTTPS to `api.example.test`, but DNS/load balancing routes the connection to an API gateway. The gateway decrypts TLS, inspects the request, and opens another TLS connection to the backend.

```mermaid
flowchart LR
    C[OAuth client] -->|TLS session A + client certificate| P[Load balancer / API gateway]
    P -->|TLS session B, proxy is TLS peer| RS[Resource Server]
```

These are two independent TLS sessions:

- In session A, the gateway acts as the TLS server and can authenticate the external client's certificate.
- In session B, the backend acts as the TLS server and typically authenticates only the gateway/proxy's certificate.
- The backend cannot obtain the original certificate from TLS session A by reading the peer certificate of session B.

If the backend simply calls a TLS library API to read the peer certificate, it receives the certificate of the proxy or service mesh sidecar, not the original client's certificate. That can corrupt client identity, audit attribution, and certificate-bound access token verification.

## 3. Common Deployment Patterns

### 3.1 TLS Passthrough

The load balancer operates at the TCP/TLS forwarding layer and does not decrypt TLS. The TLS handshake terminates at the Resource Server or ingress that actually needs to authenticate the client.

```mermaid
flowchart LR
    C[Client + certificate] -->|TLS passthrough| LB[L4 load balancer]
    LB -->|Preserves TLS session| RS[Resource Server]
    RS -->|Verify peer certificate| A[Authorization decision]
```

Advantages:

- The Resource Server sees the client's real certificate on the TLS connection.
- Both mTLS and certificate-bound token validation can be executed directly at the same point.
- No need to forward certificates via HTTP headers between proxy and backend.

Limitations:

- The load balancer cannot read HTTP requests to apply application-layer content routing or WAF rules.
- Managing certificates, TLS policies, and request observability can be more complex.
- If TLS terminates at another ingress behind the load balancer, the actual termination point must still be clearly identified.

### 3.2 TLS Termination at a Trusted Proxy

The gateway terminates TLS, requires a client certificate, validates the certificate, and forwards verified information to the backend over a protected internal channel.

```mermaid
flowchart LR
    C[Client + certificate] -->|External mTLS| P[Trusted ingress / gateway]
    P -->|Verify chain, identity, policy| V[Verified client identity]
    V -->|Protected internal channel + trusted metadata| RS[Resource Server]
```

Advantages:

- The gateway centralizes TLS policy, client certificate validation, routing, and rate limiting.
- The backend can receive an identity context already verified by the gateway.
- Standardized HTTP headers or internal metadata per RFC 9440 and agreed architecture can be used.

Limitations:

- The gateway becomes a critical trust boundary; if compromised or misconfigured, client identities can be spoofed.
- The backend must ensure it accepts forwarded identity only from trusted proxies.
- Certificate-bound token validation must occur where sufficient certificate and binding proof exist; never assume the backend naturally sees the original certificate.

### 3.3 TLS Termination Followed by Re-Encryption to the Backend

The gateway terminates external TLS, then establishes a new TLS connection to the backend. mTLS may be used on the internal hop to authenticate the gateway/service.

```mermaid
flowchart LR
    C[External client] -->|mTLS: client certificate| P[Gateway]
    P -->|mTLS: gateway certificate| RS[Backend API]
```

Here there are two distinct identities:

- External certificate: authenticates the client calling the gateway.
- Internal certificate: authenticates the gateway calling the backend.

The backend must learn the external client's identity through metadata verified and forwarded by the gateway; internal mTLS only proves the connection came from a trusted gateway/service. Never mistake the gateway's identity for the end user or original OAuth client.

## 4. Never Confuse the Proxy Certificate with the Client Certificate

When TLS terminates at a gateway, at least three certificates may exist:

| Certificate | Role | Directly Visible to Backend? |
|---|---|---|
| Gateway server certificate | Proves the gateway owns the API hostname to the client | Not a client identity; seen by browser/client. |
| External client certificate | Proves the client holds the private key when connecting to the gateway | Usually no, unless the gateway forwards verified metadata. |
| Gateway certificate on internal hop | Proves the gateway to the backend via mTLS | Yes, if the backend validates the gateway's TLS client certificate. |

A single request can simultaneously carry OAuth client A's access token, client A's external certificate, and an internal connection authenticated by gateway G's certificate. The backend must understand what each proof means and avoid blending them into a single identity.

## 5. Forwarding Client Certificates via HTTP Headers

If a proxy terminates TLS while the backend needs the original certificate, the proxy can forward the certificate or verified identity data over an internal channel. RFC 9440 defines HTTP fields such as `Client-Cert` and `Client-Cert-Chain` to pass client certificates through TLS-terminating reverse proxies to origin servers.

Illustrative example of headers after the proxy validates the certificate:

```http
Client-Cert: :<base64url-DER-client-certificate>:
Client-Cert-Chain: :<base64url-DER-intermediate-chain>:
```

This is a conceptual representation; actual values must follow the Structured Fields syntax and encoding specified in RFC 9440. Do not build a custom parser using arbitrary string splitting or assume the header always contains PEM text.

Some proxies/service meshes use proprietary headers, such as `X-Forwarded-Client-Cert` (XFCC) in Envoy. This is an implementation- and configuration-specific mechanism, not a universal OAuth header standard. Verify the format, forwarding mode, sanitization, and trust model against the proxy's documentation.

### Mandatory Rules When Using Forwarded Certificates

1. The proxy must authenticate the client certificate in the external TLS handshake.
2. The proxy must strip any incoming client-sent certificate-forwarding headers before inserting its own.
3. The proxy inserts the header only after the certificate passes trust policy verification.
4. The backend accepts requests only from authenticated proxies/ingresses, ideally over internal mTLS and restrictive network policies.
5. The backend trusts certificate headers only from that proxy; requests arriving via other paths must be rejected or handled under a different policy.
6. The backend must parse the certificate, re-verify necessary conditions, and apply agreed identity mappings; never blindly trust a subject/SAN string sent by a proxy without a trust boundary.
7. Proxy and backend must protect the integrity/confidentiality of the internal hop, preventing clients from reaching the backend directly to inject headers.
8. Logs should record the proxy source and verification outcome without exposing private keys or unnecessary certificate material.

### Why Must Client-Supplied Headers Be Stripped?

If a client can directly send:

```http
X-Forwarded-Client-Cert: By=attacker;Subject="CN=trusted-client"
```

and the proxy/backend preserves that header, an attacker can spoof a certificate identity without holding the corresponding private key. The proxy must strip headers from external requests and overwrite them with metadata generated by the proxy itself after a successful handshake. Never merely append or trust the first/last value by header order.

## 6. Trust Boundary Between Proxy and Backend

Forwarded certificates are trustworthy only when the backend has proof the request came from an authenticated proxy. Relying solely on a header like `X-Forwarded-Client-Cert` without controlling the network path is insufficient.

Recommended controls:

- Never expose the backend directly to the public Internet if it accepts forwarded identities.
- Firewalls, security groups, or network policies allow only the ingress/gateway to call the backend.
- Use internal mTLS so the backend authenticates the gateway; validate the gateway's SAN/identity per policy.
- The gateway strips client-supplied forwarding headers and writes fresh metadata.
- Across multiple proxy hops, explicitly define which hop may add, strip, or verify certificate headers.
- Do not trust headers from CDNs, load balancers, or proxies outside the approved trust chain.
- When passing identity across multiple administrative domains, consider signed assertions with short audiences/expirations rather than unprotected header strings.
- The backend verifies the connection source and proxy identity before reading forwarded certificates.

Do not rely on an IP allowlist alone as long-term proof of identity. Network addresses change, NATs are shared, and routing paths can widen. Internal mTLS combined with network policies provides stronger trust.

## 7. Impact on RFC 8705 Certificate-Bound Access Tokens

Certificate-bound access tokens include a confirmation claim binding the token to a certificate thumbprint, typically `cnf.x5t#S256`. The Resource Server must validate both the access token and the matching certificate on the TLS connection per RFC 8705.

Illustrative claim example:

```json
{
  "iss": "https://as.example.test",
  "aud": "https://api.example.test",
  "exp": 1796386800,
  "scope": "payments.read",
  "cnf": {
    "x5t#S256": "<base64url-sha256-thumbprint>"
  }
}
```

When TLS terminates at a proxy, the backend cannot simply take the internal hop's peer certificate and compare it against `cnf.x5t#S256`, because that peer certificate may be the gateway's certificate. Doing so will cause comparison failures—or worse, inadvertently check binding against the wrong identity.

There are three primary deployment options:

### Option A: Resource Server Directly Terminates mTLS

The client connects via TLS directly to the Resource Server (or via TLS passthrough to that exact point). The Resource Server observes the client certificate on the handshake and compares the thumbprint against `cnf.x5t#S256`. This is the most direct and easiest model to reason about.

### Option B: Trusted Edge Proxy Checks Certificate Binding

The gateway terminates TLS, validates the client certificate, and verifies the certificate-bound access token right at the edge, where both the access token and external certificate are present. The gateway forwards only verified requests to the backend over a protected internal channel. The backend trusts the gateway's verification outcome per the trust contract and does not pretend to have seen the original certificate directly.

### Option C: Proxy Forwards the Verified Certificate to the Backend

The gateway validates mTLS, strips untrusted headers, and forwards the certificate per RFC 9440 or an agreed mechanism. The backend trusts this metadata only when requests arrive from an authenticated gateway over an internal hop. The backend parses the certificate and checks its thumbprint against `cnf.x5t#S256` per the token profile. Thoroughly test that the forwarded certificate is truly the external connection's certificate and cannot be swapped between hops.

```mermaid
flowchart TD
    C[Client: access token + client certificate] --> P[Gateway terminates TLS]
    P --> V[Verify certificate and chain]
    V --> T{Certificate-bound token?}
    T -- Yes --> B[Compare SHA-256 thumbprint with cnf.x5t#S256]
    T -- No --> A[Apply corresponding token profile]
    B -->|Pass| F[Forward over internal mTLS + verified certificate metadata]
    A --> F
    F --> RS[Backend Resource Server]
```

If the backend relies on the gateway to check binding, the contract must specify which issuer/audience/expiry/token type and certificate binding the gateway verified; if the backend checks as well, it must receive sufficient trustworthy proof to repeat the verification. Never skip binding merely because TLS terminated at a proxy.

## 8. mTLS at the Token Endpoint vs. mTLS at the API Endpoint

An architecture can use mTLS in two places for two different purposes:

| Connection | Goal | Certificate Validated By |
|---|---|---|
| Client → Authorization Server token endpoint | Authenticate the OAuth client when obtaining/refreshing tokens | Authorization Server or a TLS-terminating proxy trusted by the AS. |
| Client → Resource Server | Authenticate client when calling APIs and optionally check certificate-bound tokens | Resource Server or trusted edge proxy. |
| Gateway → Backend | Authenticate gateway/service on the internal hop | Backend. |

Never conclude that because a client used mTLS at the token endpoint, every subsequent API request automatically uses mTLS. If the access token is certificate-bound, the certificate presented at the API must match the token binding. If the token is a bearer token, mTLS client authentication at the token endpoint does not automatically turn it into a certificate-bound token.

## 9. Certificate Validation and Identity Mapping at the Proxy

When TLS terminates at the edge, the proxy is the first component to observe the client certificate. It must enforce a policy equivalent to an mTLS validation point:

- Validate the certificate chain up to configured trust anchors.
- Check `notBefore`/`notAfter` and appropriate clock skew.
- Check Extended Key Usage for client authentication per policy.
- Check Key Usage, algorithm, key size, and signature against accepted baselines.
- Check revocation per the deployed PKI/CA mechanism (CRL, OCSP, or equivalent policy).
- Validate SAN/Subject mapping against client registration or workload identity; do not rely solely on Common Name unless permitted by policy.
- Enforce issuer/CA, tenant, environment, and certificate profile policies.
- Record certificate serial, issuer, and thumbprint as needed for audits; avoid logging unnecessary raw data.

A PKI-valid certificate does not imply the client can call every API. After mTLS, the system must still verify the access token, audience, scope/permissions, and resource-level authorization.

## 10. Multiple Proxy Hops and Service Meshes

A request may traverse a CDN, external load balancer, ingress gateway, service mesh sidecar, and backend. Each hop may terminate and re-establish TLS. Clearly map where the original certificate is verified and how metadata crosses every hop.

Example:

```mermaid
flowchart LR
    C[External client + cert] --> CDN[CDN / Edge]
    CDN --> LB[Load balancer]
    LB --> IG[Ingress gateway]
    IG --> S1[Service mesh sidecar]
    S1 --> API[Application API]
```

At every hop:

- Determine whether TLS is terminated or passed through.
- Identify the actual TLS peer certificate.
- Determine whether certificate-forwarding headers are stripped, overwritten, or appended.
- Trust only metadata generated by a proxy with verified identity.
- Prevent an untrusted hop from overwriting metadata verified by a prior hop.
- Ensure the backend is unreachable directly from external networks if forwarded identity is used.

In a service mesh, workload-to-workload mTLS typically authenticates services at each hop. It does not automatically prove the external user/client's mTLS certificate. Keep two separate identity contexts: external client identity and internal workload identity.

## 11. Forwarding Headers: RFC 9440 vs. Proprietary Proxy Headers

RFC 9440 standardizes `Client-Cert` and `Client-Cert-Chain` for proxies passing client certificates to origins. When using product-specific headers like XFCC, treat them as implementation-dependent contracts.

Implementation rules:

1. Configure the proxy to strip `Client-Cert`, `Client-Cert-Chain`, XFCC, and similar fields from external requests.
2. Only after validating the TLS client certificate should the proxy generate forwarding fields.
3. Choose a single format and configure the matching parser on the backend.
4. Restrict request sources to the backend using internal mTLS and network policies.
5. With multiple proxies, explicitly designate the final authority; never arbitrarily parse chains of multiple certificates appended across hops.
6. Enforce header size and certificate count limits to avoid header injection or resource exhaustion.
7. Parse DER/chains per RFC 9440 or documented proxy format; validate encoding errors and certificate chains.
8. Never use forwarding headers to bypass certificate validity, trust, EKU, or revocation checks.

A certificate header is not a self-authenticating digital signature. Trust comes from the proxy validating the certificate, stripping spoofed inputs, and transmitting metadata over a channel trusted by the backend. If the threat model requires the backend to independently verify across trust domains, use a signed assertion with short audience and expiration, or keep validation at the edge.

## 12. TLS Termination and Configuration Risks

| Misconfiguration | Impact | Control |
|---|---|---|
| Proxy does not require a client certificate, yet backend trusts the header | Attackers send forged headers directly | Enforce mTLS at the edge before generating metadata. |
| Proxy preserves client-sent headers | Clients spoof subjects/certificates | Strip and overwrite all external forwarding headers. |
| Backend directly exposed publicly | Bypass proxy and inject forged metadata | Private networking, firewall, mTLS, and gateway identity allowlist. |
| Backend uses internal hop peer certificate as external client | Mistakes gateway identity for external client | Separate external certificates from internal proxy certificates. |
| Proxy appends multiple certificate values | Parser picks the wrong identity | Standardize one authority/header format and reject ambiguity. |
| Checking only subject strings | Spoofed certificates with same CN or wrong tenant mapping | Verify chain, issuer, SAN, EKU, serial/thumbprint, and registration. |
| Skipping revocation/rotation checks | Revoked certificates remain accepted | PKI lifecycle policy, CRL/OCSP, and clear cache expiry. |
| Plaintext internal TLS | Certificate headers/tokens eavesdropped or tampered with | Re-encrypt and enforce mTLS between proxy and backend. |
| Token binding checked at the wrong hop | Certificate-bound tokens wrongly accepted or rejected | Validate where the external certificate exists or pass trusted proof. |
| Proxy logs full certificates/headers | Identity and certificate metadata leakage | Redaction, log allowlists, and minimal retention. |

## 13. Health Checks, Readiness, and Unauthenticated Requests

Endpoints like health checks or static assets may not require client certificates. Do not disable mTLS across the entire listener or open every route without certificates because of them.

Design must define:

- Which routes require mTLS and which are public.
- Separate listeners/virtual hosts when policies differ.
- Internal health checks authenticated via dedicated workload identities.
- Requests missing certificates on mandatory routes rejected before reaching business handlers.
- Never allow arbitrary health-check headers or source IPs to become bypasses for business APIs.

If a gateway allows optional client certificates on the same listener, the backend must clearly distinguish requests with no certificate from requests with a verified certificate; never treat absence as an anonymous trusted identity.

## 14. Operations and Observability

Monitor critical events:

- Edge TLS client authentication outcomes: success/failure and safe reason codes.
- Issuer, serial, thumbprint, or client identity mappings per logging policy.
- Expired, expiring, revoked, and rotated certificates.
- Missing, malformed, or untrusted-source forwarding headers.
- Backend receiving requests from unauthorized proxy identities.
- Certificate-bound token thumbprint mismatches.
- Discrepancies between external client identity and internal gateway identity.
- Changes to trust stores, CAs, proxy configs, and routing.

Never log private keys, access tokens, refresh tokens, or full certificate chains unnecessarily. When logging thumbprints/serials, restrict access and retention because these values correlate requests to specific clients.

## 15. Test Matrix

| Test Case | Expected Outcome |
|---|---|
| TLS passthrough to Resource Server | Resource Server observes original client certificate and validates directly. |
| TLS termination at gateway, valid client cert | Gateway validates certificate and creates trusted metadata for backend. |
| Client without certificate on mandatory mTLS route | TLS handshake/request rejected per policy. |
| Client sends forged `Client-Cert` or XFCC | Proxy strips external header and ignores forged values. |
| Backend called directly from external network | Connection blocked; cannot inject forwarded identity. |
| Backend receives request via mTLS-authenticated gateway | Backend verifies gateway identity before trusting metadata. |
| Backend uses internal peer cert to represent external client | Test catches mismatch; gateway cert is never accepted as client cert. |
| Untrusted or expired certificate chain | Proxy/Resource Server rejects. |
| Certificate missing `clientAuth` EKU or wrong SAN mapping | Rejected per certificate profile. |
| Revoked certificate | Rejected per configured revocation policy. |
| Certificate-bound token with thumbprint matching external cert | Accepted if token and all other policies are valid. |
| Certificate-bound token with different thumbprint | Rejected; no fallback to bearer. |
| Token has `cnf.x5t#S256` while backend only sees proxy cert | No false comparison; binding verified at edge or via trusted forwarded cert. |
| Certificate header tampered between proxy and backend | Protected hop detects/blocks; backend rejects altered data. |
| Multiple proxy hops append differing headers | Reject ambiguity or apply configured single authority. |
| mTLS at token endpoint with bearer token calling API | API processes under bearer token profile; never assumes certificate-bound. |
| mTLS on both external and internal hops | External client identity and gateway/workload identity stay distinct. |
| Certificate rotation | New certificate accepted per overlap policy; old certificate retired on schedule. |

## 16. Implementation Checklist

- [ ] Identify precisely whether TLS terminates at load balancer, gateway, ingress, sidecar, or Resource Server.
- [ ] Distinguish the external client certificate, gateway server certificate, and gateway internal-hop certificate.
- [ ] Choose TLS passthrough or trusted proxy termination based on threat model.
- [ ] If a proxy terminates TLS, validate client certificates at the proxy before forwarding identity.
- [ ] Strip all client-supplied certificate-forwarding headers and overwrite with verified metadata.
- [ ] Backend trusts forwarded certificates only from authenticated proxies over protected internal networks/channels.
- [ ] Use RFC 9440 or documented proxy formats; parsers must handle encoding/chains properly.
- [ ] Validate chain, trust anchors, validity, EKU, SAN, algorithm, and revocation.
- [ ] Designate where `cnf.x5t#S256` is verified for certificate-bound access tokens.
- [ ] Never treat the proxy-backend hop peer certificate as the original client certificate.
- [ ] Distinguish mTLS client authentication at the token endpoint from certificate-bound tokens at APIs.
- [ ] Re-encrypt/use mTLS between proxy and backend if required by the trust model.
- [ ] Control multiple proxy hops, header overwrites, and direct backend access.
- [ ] Maintain rotation/revocation, monitoring, log redaction, and negative tests.

## 17. Takeaways

mTLS validates the client certificate on a specific TLS connection. When TLS terminates at a proxy, the backend observes only the proxy-backend hop's TLS peer; it does not automatically see the external client certificate. Use TLS passthrough so the Resource Server validates certificates directly, or have a trusted proxy validate and forward certificates/identities over a protected internal channel. When using forwarded headers, the proxy must strip all client-sent headers, write metadata only after verification, and the backend must trust only authenticated proxies. For RFC 8705 certificate-bound access tokens, the `cnf.x5t#S256` check must bind to the actual external client certificate; never compare against the gateway's certificate. mTLS at the token endpoint does not automatically turn a bearer token into a certificate-bound token. Always keep external client identities and internal workload identities separate, secure every hop, manage the PKI lifecycle, and test bypass paths.

## Reference Standards

- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 9440 — *Client Certificate Authentication in HTTP*.
- RFC 8446 — *The Transport Layer Security (TLS) Protocol Version 1.3*.
- RFC 5280 — *Internet X.509 Public Key Infrastructure Certificate and CRL Profile*.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- Envoy documentation — *X-Forwarded-Client-Cert (XFCC)*, if the architecture uses Envoy; this is an implementation-specific header requiring dedicated trust/forwarding configuration.
