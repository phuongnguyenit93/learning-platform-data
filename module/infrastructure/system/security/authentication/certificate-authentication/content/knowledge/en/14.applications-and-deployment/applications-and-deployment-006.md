# Forwarding Identity Through Trusted Infrastructure and Preventing Header Spoofing

In many architectures, client certificates are verified at an edge point such as a load balancer, reverse proxy, API gateway, or ingress controller. Downstream applications do not directly terminate the initial TLS connection, yet still need to know the authenticated identity to enforce access policies. Edge infrastructure can forward identity information via HTTP headers or a structured assertion.

This approach introduces a new trust boundary. HTTP headers sent originally by the client are untrusted data; headers verified and set by the proxy after certificate validation are what can be treated as evidence from trusted infrastructure. If the proxy preserves client-supplied headers, or the backend permits direct connections bypassing the proxy, an attacker can spoof identities by setting values such as `X-Authenticated-User`, `X-Client-Cert`, or `X-Forwarded-Client-Cert`.

This lesson explains how to forward identity through trusted infrastructure, design the proxy–backend boundary, and prevent header spoofing. The content covers general security, certificate authentication, and deployment architecture principles, independent of specific programming languages or platforms.

## 1. Why Forward Identity?

A system may comprise multiple layers:

- A client or workload initiating the connection.
- A load balancer or reverse proxy terminating TLS.
- An API gateway or ingress enforcing edge policies.
- Backend services processing business logic.
- An identity or authorization system supplying account and role details.

When TLS terminates at the proxy, the backend only sees the connection from the proxy. The backend does not automatically see what the original client certificate was or how it was verified. The proxy must pass an identity representation so the backend can associate the request with the authenticated subject.

For example, the proxy may forward:

- Verified subject identifier.
- Certificate issuer and serial number.
- Certificate or public-key fingerprint.
- Authentication outcome and context.
- Group lists or attributes confirmed by a trusted source, if policy permits.

The goal is for the backend to receive sufficient information for authorization and auditing while clearly knowing which component produced the information and how it is protected.

## 2. TLS Termination Model at the Proxy

In the TLS termination model, the client establishes TLS to the proxy. The proxy checks the client certificate if the endpoint requires mutual TLS (mTLS), then opens a new connection to the backend.

~~~text
Client                    Trusted Proxy / Gateway              Backend
  |                                  |                            |
  |--- TLS + client certificate --->|                            |
  |                                  |                            |
  |                         Validate certificate                  |
  |                         Verify proof of possession            |
  |                         Map certificate to identity           |
  |                                  |                            |
  |                                  |--- new protected channel -->|
  |                                  |    trusted identity metadata |
  |                                  |                            |
  |                                  |                    Apply authorization
  |                                  |                    Process request
  |                                  |                            |
~~~

The two TLS connections are two separate sessions. The client certificate is verified on the client–proxy connection; the backend cannot infer that verification outcome merely from receiving a TLS connection from the proxy.

The proxy must forward authentication details under a clear contract. The backend must authenticate the proxy and accept identity metadata only from approved paths.

### TLS Passthrough Differs from TLS Termination

- **TLS passthrough:** the proxy forwards the TLS stream to the backend without decrypting. The backend directly executes client certificate authentication.
- **TLS termination:** the proxy terminates TLS, verifies the certificate, and forwards identity details over a new channel.
- **TLS re-encryption:** the proxy terminates TLS from the client and establishes a new TLS session to the backend. This is commonly used to protect data on both hops.

Do not call a header authentication evidence merely because it arrived over a TLS connection. Establish who created the header, who can modify it, and how the backend authenticates the sender.

## 3. Trust Boundaries and Participating Components

In an identity-forwarding architecture, the proxy becomes an authoritative authentication component. The backend trusts results provided by the proxy, so the proxy must be managed as part of the security system.

| Component | Responsibility | What Must Be Protected |
|---|---|---|
| Client | Present certificate and prove control of private key | Private key, identity, and device |
| Proxy / gateway | Validate certificates, normalize identity, and produce forwarding metadata | Auth configuration, trust store, admin access, and channel to backend |
| Backend | Authenticate proxy, validate metadata, and enforce authorization | Never accept identities from untrusted sources |
| CA / PKI | Issue, renew, and revoke certificates | CA keys, issuance policies, and certificate status |
| Identity provider / directory | Map identities and supply allowed attributes | Data sources, modification rights, and accuracy |
| Monitoring system | Record events and detect anomalies | Log integrity and sensitive data |

Trust boundaries must be described by verifiable conditions: proxy identity, transport channel, accepted header sources, normalization rules, and behavior on verification failure.

## 4. HTTP Headers Do Not Self-Prove Identity

HTTP headers are data supplied by the message sender. A client can set arbitrary header names and values, subject only to protocol or infrastructure constraints.

For example, a client can send:

~~~http
GET /admin/reports HTTP/1.1
Host: service.example.invalid
X-Authenticated-User: admin
X-Client-Cert-Verified: SUCCESS
X-Forwarded-Client-Cert: Subject="CN=security-admin"
~~~

These values are merely client-declared data. They do not prove the client presented a valid certificate, possessed a private key, or held administrative rights.

A header can be trusted only when the backend knows that:
1. The header was generated or overwritten by an authoritative proxy.
2. The proxy executed the mandatory verification steps.
3. Clients cannot send an equivalent value directly to the backend.
4. The proxy–backend channel protects sender authenticity and integrity.
5. The backend validates the format and context of the metadata.

Never treat the mere presence of a header as the sole condition to conclude an identity is authenticated.

## 5. Preventing Clients from Spoofing Identity Headers

The core rule is that the proxy must strip client-supplied identity headers before generating its own trusted headers. Merely adding a new header while keeping the old value can create conflicts or cause the backend to read the wrong source.

Proxy workflow:

1. Receive the request from the client.
2. Identify and remove all identity headers on the protected list, regardless of letter casing.
3. Validate the client certificate if the endpoint requires mTLS.
4. Verify certification path, validity period, revocation status, purpose, and reference identity per policy.
5. Map the verified certificate to an internal identifier.
6. Generate new headers or assertions from the verification outcome.
7. Send the request to the backend over a channel restricted to trusted proxies.

Logic example:

~~~text
incoming request
      |
      v
Remove client-supplied identity headers
      |
      v
Validate client certificate and proof of possession
      |
      v
Resolve verified identity
      |
      v
Create trusted identity metadata
      |
      v
Forward over authenticated proxy-to-backend channel
~~~

The removal list must cover every name that proxies, frameworks, and backends might read to identify a user. Do not remove only one casing variant or a single header name if components support aliases.

## 6. Overwrite Rules Instead of Appending

Some proxies may append new header values to received values, or retain multiple headers with the same name. This is dangerous for identity headers because downstream components may interpret lists differently.

Example:

~~~http
X-Authenticated-User: attacker
X-Authenticated-User: verified-user
~~~

One layer might pick the first value, another the last value, and another might join them with a comma. If a proxy only appends the verified identity, the backend may mistakenly read the client-supplied value.

For proxy-managed identity headers:
- Remove all incoming values sharing the same name or protected aliases.
- Set a single canonical value after successful verification.
- Reject or deterministically normalize duplicate cases.
- Do not rely on header ordering to distinguish trusted values.
- Define a single authoritative data source for each attribute.

This rule must be tested across the entire chain of proxies, gateways, web servers, and application frameworks.

## 7. Common Identity Headers and Their Limitations

Some systems use headers to carry identity or certificate details:

| Example Header | Typical Purpose | Risk If Trusted Directly |
|---|---|---|
| `X-Authenticated-User` | Authenticated account name | Client self-declares account name |
| `X-Remote-User` | Proxy-forwarded identity | Backend fails to verify header origin |
| `X-Client-Cert` | Client certificate details | Certificate could be self-sent by client in header |
| `X-Forwarded-Client-Cert` | Certificate details across proxies | String can be forged or appended by untrusted hops |
| `X-SSL-Client-Verify` | TLS verification outcome on some proxies | `SUCCESS` string self-set by client if proxy fails to overwrite |
| `X-Forwarded-For` | Client IP address via proxy | Not proof of user or certificate identity |

Header names do not create cryptographic guarantees. The same header can be used safely in a closed architecture and spoofed in another.

`Forwarded` and `X-Forwarded-For` mainly describe routing or hop address metadata. They neither replace certificate authentication nor prove an account is logged in.

## 8. Trust Headers Only from Authenticated Proxies

Even when a proxy strips and resets headers, the backend must still know the request truly came from that proxy. If the backend is directly reachable from the Internet or an untrusted network, a client can bypass the proxy and send forged headers directly.

Required combined controls:

- Expose backend endpoints only on internal networks or segments dedicated to proxies.
- Use firewalls, security groups, or network policies to restrict connection sources.
- Enable mTLS between proxy and backend where appropriate.
- Have the backend verify the proxy's client certificate against a dedicated trust store.
- Alternatively use workload identity or an equivalent service-authentication mechanism.
- Disable public listeners or alternative unauthenticated access paths.
- Do not rely solely on source IP addresses as identity proof when cryptographic authentication is available.

A proxy–backend TLS channel protects data integrity on that hop and authenticates channel endpoints per configuration. However, TLS does not by itself confirm that a particular header was created after validating a client certificate; that still depends on proxy configuration and the inter-component contract.

## 9. Multi-Proxy Models and Forwarding Chains

A request may traverse a CDN, load balancer, ingress, API gateway, and reverse proxy before reaching the backend. Each hop may add, remove, or transform headers.

~~~text
Client
  |
  v
Edge Proxy
  |
  v
Load Balancer
  |
  v
API Gateway
  |
  v
Internal Service
~~~

Do not trust values added by arbitrary hops merely because they carry `X-Forwarded-*` names. Clearly define:
- Which proxies belong to the trust domain.
- Which proxy performs certificate validation.
- Which proxies are permitted to record or modify identity.
- Whether each hop strips values arriving from untrusted sources.
- How the backend authenticates the final hop.
- Whether hop count limits and metadata source selection rules exist.

A secure model typically lets one authoritative authentication point generate a canonical identity assertion. Intermediate proxies only relay that assertion over authenticated channels, or re-authenticate and sign/wrap information under a clear contract. Never stitch together identity fragments from multiple sources without a defined trust order.

## 10. Validate Certificates Before Creating Metadata

A proxy may generate identity headers only after completing policy-mandated certificate checks. Steps may include:

1. Build the certificate path to an accepted trust anchor.
2. Verify signatures across subordinate certificates.
3. Check `notBefore` and `notAfter` validity periods.
4. Check revocation status using CRL, OCSP, or an approved mechanism.
5. Verify Key Usage and Extended Key Usage match client authentication.
6. Verify Subject Alternative Name or reference identifier per profile.
7. Check algorithms, key sizes, and CA policies.
8. Verify proof of private-key possession in the handshake.
9. Apply identity mapping policies and account conditions.
10. Only after all mandatory conditions pass, generate trusted metadata.

If the certificate is invalid, expired, revoked, or has the wrong purpose, the proxy must reject authentication or apply an approved failure policy. Never set `X-Client-Cert-Verified: SUCCESS` simply because a client sent a parseable certificate.

## 11. Mapping Certificates to Internal Identities

Certificates may contain Subject DN, SAN, URI, email, or other identifiers. Proxies need deterministic mapping rules and must avoid taking a requester-declared string directly as an account name.

A mapping workflow may:
- Select permitted identifier fields per certificate profile.
- Check that CA/Issuer is on the accepted list.
- Match SAN against user, device, or workload records.
- Check account status and ownership relationships.
- Normalize identifier formatting under a single rule.
- Reject when multiple matches or ambiguous mappings occur.
- Retain issuer, serial, and fingerprint to trace the exact credential.

Do not rely solely on Common Name when names may collide, change, or be issued by multiple CAs. SANs typically hold hostnames or other profile identifiers, so select the proper SAN type and policy for the authenticating subject.

### Identity and Access Permissions

The proxy may forward a verified identity, yet the backend must still enforce authorization. For example, authenticating `user-482` does not mean that person can read all reports or call all admin APIs.

If the proxy forwards groups or roles, those attributes must come from an authoritative source with clear update, expiration, and revocation rules. Do not treat arbitrary extensions or Subject strings as automatic access permissions.

## 12. Choosing What Information to Forward

Not every backend needs the entire certificate. Forwarding more data increases header size, leakage risk, and parsing complexity.

| Information | When Useful | Notes |
|---|---|---|
| Stable internal identifier | Account mapping and authorization | Generate only from verified identity |
| Issuer + serial | Identifying a specific certificate | Serial is unique only within issuer scope |
| Certificate fingerprint | Tracing a specific certificate instance | Must specify hash algorithm |
| SPKI fingerprint | Binding to public key | Can persist across re-issuances using the same key |
| Normalized Subject/SAN | Checking identity attributes | Select right field and avoid ambiguous parsing |
| Verification status | Indicates PKI checks passed | Must be generated by proxy, never taken from client |
| Authentication context | Indicates method and assurance level | Requires defined values, origin, and lifetime |
| Full certificate or chain | Only when backend truly needs independent verification | Increases size, leaks metadata, and adds parsing risk |

Prefer forwarding minimal identifiers and necessary audit references. If the backend needs to independently verify certificates, use a standardized format and protocol, enforce size limits, and validate inputs strictly.

## 13. Using Signed Assertions Instead of Loose Headers

For distributed systems or multiple trust domains, a signed assertion can provide stronger guarantees than a collection of plaintext headers. The proxy or authentication service mints a signed token/assertion containing required claims.

Claims may include:
- `iss`: assertion issuer.
- `sub`: verified subject identifier.
- `aud`: specific backend or target service permitted to accept the assertion.
- `iat` and `exp`: issuance and expiration timestamps.
- `jti`: unique identifier supporting replay prevention.
- `auth_time`: authentication timestamp.
- `amr` or `acr`: authentication method or assurance level if defined.
- Certificate fingerprint or credential identifier when binding is required.

The backend must verify signature, issuer, audience, expiration, algorithms, signing key status, and mandatory claims. If assertions can be reused, enforce short lifetimes, transaction binding, or appropriate replay detection.

Signed assertions do not eliminate the need to protect transport channels and proxy configuration. They help backends detect post-issuance claim tampering, but cannot protect if the proxy's signing key is compromised or the backend trusts the wrong issuer.

## 14. Distinguishing Header Metadata from Cryptographic Assertions

| Criterion | Proxy-Generated Header | Signed Assertion |
|---|---|---|
| Integrity protection | Relies on proxy–backend channel and network boundary | Signature protects assertion contents; usually still requires protected channel |
| Source authentication | Backend authenticates proxy connection | Backend verifies issuer and signing key |
| Claim-tampering protection | Depends on headers not being modified in transit | Signature detects content modification |
| Audience | Requires convention or separate config | Can be expressed directly in claims |
| Lifetime | Usually tied to session/connection and app policy | Can explicitly set `iat`, `exp` |
| Anti-replay | Needs separate nonce or session binding | Can use `jti`, nonce, and state store |
| Complexity | Simpler within a small trust domain | Requires signing key management, token lifecycle, and claim validation |

Inside an internal network with a controlled proxy where the backend accepts only mTLS from that proxy, headers may suffice if designed and operated properly. For multi-domain, multi-hop systems or requirements for independent verification, signed assertions may be more suitable.

## 15. Header Normalization and Preventing Parser Confusion

HTTP header names are case-insensitive by protocol rules. Components may normalize names, merge multiple values, or handle delimiters differently. Such inconsistencies create parser confusion risks.

Cases to handle:
- Repeated headers with the same name.
- Case variations of protected headers.
- Empty or whitespace-only values.
- Comma-separated multiple values.
- Quotes or escape characters inside values.
- Values containing CR/LF or control characters.
- Overly long headers or excessive field counts.
- Discrepancies between proxies, HTTP servers, and application frameworks.

Safe policy:
1. Define one canonical representation per identity attribute.
2. Strip all client-supplied copies before setting trusted values.
3. Reject duplicate or ambiguous values unless a verified normalization rule exists.
4. Limit header length and count.
5. Reject control characters and handle encoding under a single rule.
6. Test how every hop parses the same message.
7. Never let the backend pick the first or last value via undocumented default behavior.

Do not write custom certificate or assertion parsers by naively splitting header strings. Use format-compliant libraries and enforce resource limits.

## 16. Header Injection and CRLF

Header injection occurs when untrusted data can inject extra headers or alter message structure. If a proxy takes Subject, SAN, or another attribute and concatenates it raw into a header, control characters or improperly encoded data can corrupt parsing.

Structurally dangerous data example:

~~~text
verified-user
X-Authenticated-User: admin
~~~

This is only an illustrative example of how data can contain text resembling another header. Never permit CR or LF in application-generated header values. You must:
- Use safe proxy/framework header APIs rather than raw string concatenation.
- Validate and encode values per the chosen format.
- Avoid putting raw unnormalized Subject DNs into headers when backends do not need them.
- Bound lengths and reject control characters.
- Test values containing commas, quotes, slashes, and Unicode characters.
- Ensure logs and headers do not interpret data inconsistently.

## 17. Forwarding PEM Certificates or Encoded Chains

Some architectures forward the full certificate or chain in a header. This lets backends perform their own checks, but adds requirements around encoding, size, and privacy.

Risks:
- Headers may exceed proxy or server size limits.
- PEM strings contain newlines and require accurate encoding.
- Intermediate hops may decode or normalize inconsistently.
- Certificates may contain personal data or internal metadata.
- Backends might parse certificates without checking signatures, paths, or status.
- Certificate chains may be truncated or misordered.

If certificates must be forwarded:
1. Use a clearly defined standard format.
2. Apply unambiguous encoding.
3. Limit certificate count and total size.
4. Verify sender via mTLS or signed assertion.
5. Backends must still validate certificates per policy if responsible for authentication.
6. Do not treat PEM data in a header as proxy-verified proof unless a trusted assertion confirms that result.

In many systems, forwarding a stable identifier, issuer/serial, and fingerprint suffices. Forward full certificates only when specifically needed.

## 18. Do Not Confuse Client Identity with IP Address

Headers such as `X-Forwarded-For` and `Forwarded` typically carry address or hop metadata for a request. They are not proof of user authentication.

An IP address can:
- Be shared across many users behind NAT.
- Change during network roaming.
- Be recorded across multiple proxy hops.
- Be spoofed if the backend trusts headers from untrusted sources.
- Represent only an intermediate gateway or proxy.

Do not map an IP address to a certificate identity without an independent, authoritative identification mechanism. When both IP and identity must be logged, store them as separate attributes with distinct provenance and trust levels.

## 19. Handling Failed Authentication and Missing Headers

Backends need deterministic behavior when identity headers are absent, invalid, or mismatched to context.

| Scenario | Behavior to Enforce |
|---|---|
| Missing identity header on endpoint requiring authentication | Reject or challenge per defined auth flow |
| Header has value but proxy did not validate client certificate | Do not accept that identity |
| Client-supplied header not overwritten by proxy | Proxy misconfiguration; reject and treat as incident |
| Duplicate or ambiguous headers | Reject instead of arbitrarily picking one value |
| Certificate expired or revoked | Proxy rejects authentication per policy |
| Proxy–backend mTLS fails | Backend does not treat request as from trusted proxy |
| Assertion has bad signature or wrong audience | Reject assertion |
| Assertion expired or replayed | Reject per anti-replay policy |
| Unmappable identity | Reject or route to unregistered-identity handling |
| Backend receives direct request bypassing proxy | Reject at network layer or service authentication layer |

Never fall back to a default identity like `anonymous-admin` or retain stale header values on verification failure. If an endpoint allows anonymous access, that must be an explicit policy, not a silent fallback from failed certificate authentication.

## 20. Backend Authorization and Principle of Least Privilege

The proxy typically authenticates identity, while the backend decides permissions per resource. This separation enables each service to enforce business policies without terminating initial client TLS directly.

Backends must:
- Verify the metadata source is a trusted proxy or issuer.
- Map subject to an internal account or workload.
- Check current account status, groups, and permissions.
- Enforce least privilege per endpoint and action.
- Not use a single role header to grant broad access if the role origin is unverified.
- Re-check permissions for sensitive operations.
- Handle identity changes or revocations during active sessions.

If the proxy forwards role claims, the backend must know where those claims came from, when they were updated, and whether they are audience-scoped. A certificate authenticating identity is not automatically an authorization decision.

## 21. Protecting the Proxy as an Authentication Component

The proxy holds trust stores, TLS configurations, header stripping/overwriting logic, and potentially assertion signing keys. If the proxy is compromised, an attacker can mint forged identity metadata for multiple backends.

Required controls:
- Restrict administrative access and configuration changes on the proxy.
- Protect private keys used for mTLS or assertion signing.
- Manage trust stores and update accepted CAs.
- Separate test and production environments.
- Audit configuration changes and administrative actions.
- Patch software and track vulnerabilities.
- Monitor auth failure rates, header anomalies, and unusual behavior.
- Maintain key rotation, proxy certificate replacement, and credential revocation procedures.
- Restrict proxy network access to backends.
- Test configurations after every authentication-related change.

The proxy must be treated as part of the trust boundary, not merely a performance routing component.

## 22. Privacy and Sensitive Data in Headers

Subject DN, SAN, email, organization, serial numbers, and fingerprints can be sensitive data or linkable to an individual or device. Forwarding full certificates across many services increases information exposure.

Minimization principles:
- Forward only attributes the backend genuinely needs.
- Prefer internal identifiers over full Subjects.
- Avoid placing certificates or tokens in URLs and query strings.
- Avoid logging full identity headers unnecessarily.
- Restrict log read access and retention durations.
- Mask or hash identifiers when analytics do not need raw values.
- Never send identity metadata to unauthorized external services.
- Establish deletion rules once data fulfills its purpose.

Fingerprints remain linkable data and should not be assumed harmless by default. Protect headers, assertions, and logs according to organizational data classification.

## 23. Testing Header Spoofing Prevention

Tests must prove clients cannot dictate the identity accepted by the backend.

| Test Case | Expected Result |
|---|---|
| Client sends `X-Authenticated-User: admin` | Proxy strips input value; backend receives only proxy-set identity |
| Client sends `X-Client-Cert-Verified: SUCCESS` | Value stripped; only proxy can produce verification state |
| Client sends duplicate identity headers | Proxy normalizes or rejects; backend does not pick arbitrarily |
| Client uses letter-case variations | Stripping rules still apply |
| Client sends comma-separated multiple values | Not misinterpreted as verified identity |
| Client sends empty or whitespace header | Handled per canonical rules; no fallback to old values |
| Client sends CR/LF or control characters | Rejected or stripped per safe policy |
| Client sends fake certificate in header | Rejected unless verified by proxy |
| Real certificate but expired/revoked | Proxy does not generate trusted identity |
| Backend called directly from untrusted network | Connection blocked or proxy auth fails |
| Proxy–backend connection uses wrong certificate | Backend rejects |
| Proxy omits header after verification | Backend rejects endpoint requiring identity |
| Assertion has wrong signature or wrong audience | Backend rejects |
| Expired or replayed assertion | Backend rejects |
| Multi-hop proxy with one untrusted hop | Metadata from that hop is not accepted |
| User privileges revoked after session creation | Backend enforces updated or revoked session policy |

Run integration tests across the actual deployed chain of proxies and backends. Testing components in isolation may miss parser or configuration discrepancies between hops.

## 24. Observability, Logging, and Incident Investigation

Logs must clarify where identity originated and what steps the proxy performed. Do not log merely `authenticated=true`.

Useful information:
- Request ID or correlation ID.
- Mapped internal identity.
- Credential issuer, serial, or fingerprint when tracing is required.
- Proxy identity authenticated to the backend.
- Certificate verification outcome and enforced policy.
- Metadata origin: proxy header, assertion, or other mechanism.
- Authentication timestamp and assertion expiration.
- Backend authorization decision.
- Rejection reasons, duplicate headers, or malformed metadata.
- Hop or component that minted the assertion when multiple proxies exist.

Do not log private keys, PINs, passwords, or entire certificates by default. Logs must have access control, integrity protection, and synchronized clocks. During a header-spoofing incident, preserve sufficient evidence to determine whether a header originated from the client or was generated by the proxy.

## 25. Secure Design Example

Suppose an organization uses mTLS at an edge proxy. The proxy validates client certificates, maps approved SANs to workload identifiers, and forwards requests to internal services.

Design:

1. Clients connect only to the edge proxy over TLS.
2. The edge proxy requests a client certificate.
3. The proxy validates certification path, validity, revocation, EKU, and proof of possession.
4. The proxy strips all client-supplied identity headers, including defined aliases.
5. The proxy maps the certificate to a workload identifier from an authoritative management source.
6. The proxy mints a signed assertion with issuer, subject, audience, short lifetime, and credential fingerprint.
7. The proxy connects to the backend via mTLS using the proxy's service certificate.
8. The backend verifies the proxy certificate and assertion signature.
9. The backend checks audience, expiration, subject, account status, and endpoint permissions.
10. The backend logs the outcome with request ID, without logging secrets.

~~~text
Client
  | TLS + client certificate
  v
Edge Proxy
  | Validate certificate + proof of possession
  | Strip all client-supplied identity headers
  | Map verified identity
  | Sign short-lived assertion
  |
  | mTLS + assertion
  v
Backend
  | Verify proxy identity
  | Verify assertion signature, issuer, audience, expiry
  | Apply authorization
  v
Application response
~~~

If assertions could be replayed, bind them to requests or sessions with proper anti-replay controls. If the backend relies solely on headers, the mTLS channel and direct-access restrictions must be fully enforced. Every component must share consistent configurations for header names, formats, trust sources, and failure behavior.

## 26. Common Architectural Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Backend trusts client-sent headers | Client spoofs identity | Proxy strips and overwrites headers; backend accepts only from authenticated proxy |
| Proxy appends header instead of replacing | Fake and real values coexist | Strip all incoming values then set one canonical value |
| Backend exposes public endpoint bypassing proxy | Attacker sends fake headers directly | Restrict network and require mTLS from proxy |
| Trusting `X-Forwarded-For` as identity | IP confused with account | Separate network metadata from authenticated identity |
| Checking only certificate header strings | Certificate was never verified | Perform PKI checks and proof of possession at verification point |
| Skipping SAN checks or ambiguous mapping | Assigns wrong account | Use canonical identifiers and authoritative mapping sources |
| Trusting every proxy in a chain | Untrusted hop injects metadata | Define trust chain and authenticate every hop |
| Parser differences across components | Picks wrong header value | Normalize and test duplicate/casing/encoding cases |
| Forwarding unbounded full certificates | Oversized headers or data leaks | Forward minimal required claims and enforce size limits |
| Skipping proxy–backend authentication | Client impersonates proxy | Enforce mTLS or workload authentication |
| Assertion lacks audience/expiration | Token abused across services or indefinitely | Check issuer, audience, iat, exp, and prevent replay |
| Granting access solely on identity | Valid identity gains excessive access | Backend enforces resource-level authorization |
| Not monitoring proxy config changes | Attacker alters trust logic | Audit configurations, restrict admin access, and alert |

## 27. Deployment Checklist

Before enabling identity forwarding in production, check:

- Which component terminates TLS and validates client certificates?
- Does the proxy verify proof of possession, path, validity, revocation, and certificate purpose?
- Does the proxy strip all client-supplied identity headers before setting new values?
- Does the protected header list cover aliases and casing variations?
- Are headers overwritten or appended?
- Are rules defined for repeated headers, multi-values, CR/LF, and oversized values?
- Can the backend be reached directly from untrusted sources?
- Does the backend authenticate the proxy via mTLS or equivalent?
- Does each hop in a proxy chain have a defined role and trust level?
- From which authoritative SAN or attribute is identity mapped?
- Does the backend check current account status and permissions?
- Do metadata headers or signed assertions fit the trust model?
- Do assertions carry issuer, audience, expiration, and anti-replay protection?
- Is only minimal necessary data forwarded?
- Do logs trace identity provenance without leaking secrets?
- Have header spoofing, proxy bypass, duplicate headers, and parser errors been tested?
- Are key rotation, proxy cert replacement, and proxy compromise response procedures in place?

## 28. Practice Scenarios

**Scenario 1: Client sends administrative header**

A client without a valid certificate sends `X-Authenticated-User: admin`. The proxy forwards the header untouched to the backend. The backend grants admin privileges based on that value. Where is the flaw?

The proxy failed to strip client-supplied headers and the backend trusted data from an unauthenticated source. The proxy must remove incoming values and generate identity only after verifying the certificate; the backend must accept metadata only from an authenticated proxy.

**Scenario 2: Proxy appends value after fake header**

A client sends `X-Remote-User: guest`. The proxy appends `X-Remote-User: employee-17`. The backend reads the first value and sees `guest`. Can this be solved by telling the backend to read the last value?

Do not rely on ordering. The proxy must strip all incoming values and set a single value. The backend should reject duplicate or ambiguous headers.

**Scenario 3: Backend has a direct access path**

The proxy is configured to overwrite headers properly, yet the backend leaves a public port open. An attacker calls the backend directly and sends `X-Authenticated-User: administrator`. What controls are needed?

Restrict the backend to accept traffic only from trusted proxies, enforce mTLS or workload authentication between the two components, and deny access paths lacking a valid proxy identity.

**Scenario 4: Unverified certificate in header**

A client sends a PEM string in `X-Client-Cert`. The backend parses the certificate and extracts Subject as the account. Is this secure?

No. Successful parsing only means the data follows certificate structure. The backend has not verified a trusted issuing CA, valid signature, validity window, revocation status, or that the sender controls the private key. Accept certificates only after PKI verification and session binding.

**Scenario 5: Multiple proxies in sequence**

An edge proxy validates client certificates and adds identity headers. An intermediate proxy outside the trust domain can alter headers before requests reach the backend. What should the backend do?

The backend must authenticate the final hop and ensure assertions or metadata cannot be altered by untrusted hops. Use signed assertions, mTLS across managed hops, or redesign routing so only approved proxies forward identities.

**Scenario 6: Signed assertion with wrong audience**

The proxy issues a valid assertion for Service A. A client presents that assertion to Service B, and Service B checks only the signature. Should it accept?

No. The backend must verify audience. A valid signature proves the assertion was signed by the issuer and unmodified, not that it was intended for Service B.

**Scenario 7: Valid certificate but locked account**

The proxy validates the certificate successfully and forwards the subject. The backend finds the corresponding account is locked. Should it proceed because PKI succeeded?

No. Certificate authentication and account status are two distinct checks. The backend must enforce current identity status and policy; a valid certificate does not automatically restore rights to a locked account.

**Scenario 8: Header containing CR/LF in an identity attribute**

An attribute extracted from a certificate is concatenated directly into a header. The data contains newline characters, creating a second header in the forwarded message. How should this be handled?

Never perform raw string concatenation. The proxy must use safe header-building APIs, reject control characters, normalize values per the chosen format, and test the entire parser chain.

## 29. Decision Workflow

When designing identity forwarding through a proxy or gateway, follow this sequence:

1. **Identify the verification point:** choose the component terminating TLS and responsible for validating client certificates.
2. **Define trust boundaries:** list proxies, gateways, backends, and hops allowed to create or forward identities.
3. **Validate certificates:** check proof of possession, path, validity, revocation, purpose, and identifier.
4. **Map identities:** use authoritative attributes, reject ambiguous cases, and link to accounts or workloads.
5. **Strip untrusted input:** delete all client-supplied identity headers, including aliases and duplicates.
6. **Generate canonical metadata:** set a single header value or signed assertion with minimal claims.
7. **Protect the backend hop:** use mTLS or workload authentication and restrict direct access paths.
8. **Verify at the backend:** check proxy, issuer, audience, signature, expiration, format, and context.
9. **Authorize:** enforce current permissions by resource and action rather than inferring rights solely from certificates.
10. **Monitor and test:** log identity provenance, detect anomalous headers, test proxy bypass, and check replay.
11. **Manage lifecycle:** rotate proxy keys, update trust stores, revoke credentials, and handle active sessions during incidents.

Identity forwarding is secure only when the backend trusts the exact source minting metadata and the proxy prevents clients from controlling headers carrying authentication semantics. Edge certificate validation must be bound to an authenticated proxy–backend channel, unambiguous header strip/overwrite rules, and independent authorization policies. When these conditions are controlled, multiple infrastructure layers can share authentication outcomes without turning HTTP headers into an identity-spoofing vector.
