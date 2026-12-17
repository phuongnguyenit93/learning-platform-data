# TLS, hostname, and certificate verification

OAuth 2.0 and OpenID Connect (OIDC) endpoints exchange high-value data: authorization codes, access tokens, refresh tokens, ID tokens, client credentials, and metadata describing the authorization system. If connections to endpoints are not authenticated properly, an application can send credentials to an imposter server or receive metadata and public keys from an untrusted source. TLS protects the transport channel, but it only works effectively when the client properly verifies the server's certificate and hostname.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 for authorization from OIDC for authentication, explores authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses applicable to web, mobile, and service applications. The content presents general protocol and operational principles, independent of Java, Spring, or any specific framework.

## 1. Why are TLS and certificate verification critical for OAuth/OIDC?

An application typically communicates with multiple endpoints during sign-in and API calls:

- Authorization endpoint to direct the user to the login and authorization system.
- Token endpoint to exchange an authorization code or refresh token for tokens.
- Metadata endpoint to discover Authorization Server or OpenID Provider configuration.
- JWKS endpoint to fetch public keys for verifying token signatures.
- UserInfo endpoint to retrieve user information under OIDC.
- Introspection and revocation endpoints to inspect or revoke tokens when supported.
- Resource Server to send access tokens and access APIs.

Requests can carry authorization codes, client credentials, or bearer tokens. If an application connects to a spoofed server, an attacker can harvest credentials, alter responses, or supply bogus public keys. TLS encrypts data in transit, detects tampering, and authenticates the server via digital certificates. For server authentication to be meaningful, the client must verify both the certificate chain and whether the certificate represents the exact hostname the application intends to connect to.

For example, suppose an application is configured to call `https://login.example.test`. The certificate presented by the server must validate up to a CA trusted by the client and be valid for the hostname `login.example.test`. A certificate valid for `api.example.test` cannot be accepted as a substitute merely because a trusted CA signed it.

## 2. What does TLS protect?

TLS (Transport Layer Security) establishes a transport channel with three core properties:

1. **Confidentiality:** network observers cannot read exchanged contents when secure TLS algorithms and configurations are used.
2. **Integrity:** data modified in transit is detected.
3. **Peer authentication:** in standard HTTPS, the client verifies the server's identity based on its certificate and hostname. With mutual TLS (mTLS), the server can also require the client to present a certificate to authenticate the client at the TLS layer.

TLS does not decide which resources a user may access, which scopes an application holds, whether a token has the right audience, or whether the user has given consent. Those decisions belong to OAuth/OIDC and Resource Server policy. A valid HTTPS connection can still carry an expired access token or an insufficiently authorized request.

### HTTPS is HTTP over TLS

When a URL uses the `https` scheme, the client must complete a TLS handshake before sending an HTTP request. During the handshake, both sides negotiate the TLS version and cipher suite, the server presents its certificate, the client validates the certificate and hostname, and both sides establish session keys. Once the handshake succeeds, HTTP requests and responses flow inside the TLS channel.

```mermaid
sequenceDiagram
    participant C as OAuth/OIDC client
    participant S as HTTPS endpoint
    C->>S: ClientHello (version, ciphers, SNI)
    S-->>C: ServerHello and server certificate
    C->>C: Verify CA, chain, validity period, and hostname
    alt Certificate valid
        C->>S: Complete handshake and establish session keys
        C->>S: HTTPS request
        S-->>C: HTTPS response
    else Certificate invalid
        C-->>C: Abort connection and report verification error
    end
```

The diagram describes the flow conceptually. Message details differ between TLS 1.2 and TLS 1.3, yet the critical principle remains that the client must complete server verification before transmitting sensitive OAuth/OIDC data.

## 3. Digital certificates and trust chains

A TLS server certificate is typically an X.509 certificate. It binds a server identity (such as a DNS name) to a public key, along with a validity period and issuer details. The server normally sends its leaf certificate along with any intermediate certificates required for the client to build a path to a trust anchor.

### Components of a certificate chain

| Component | Role |
|---|---|
| Leaf/server certificate | Certificate issued for the endpoint's hostname or IP address; contains the server's public key. |
| Intermediate CA certificate | Intermediate CA certificate used to sign leaf certificates or subordinate CAs. |
| Root CA / trust anchor | Root CA or trust anchor installed in the client's trust store. |
| Server's private key | Secret key matching the public key in the leaf certificate; used by the server during TLS per the negotiated cipher suite. |

The client verifies signatures and the certificate path from the leaf through intermediate CAs up to a trusted trust anchor. A leaf certificate does not become trustworthy merely by naming a CA. The client must also check chain constraints, key usage, validity period, algorithms, and certificate policies.

### Trust store

A **trust store** is the set of CAs or trust anchors trusted by an operating system, runtime, browser, or application. Many applications use the OS or runtime CA store. Some applications maintain a dedicated trust store or add private CAs for enterprise environments.

The trust store must be managed as a security configuration. Adding an untrusted CA allows the application to accept certificates issued by that CA for sensitive hostnames. Removing a CA currently in use can break connections to legitimate endpoints. When using an internal CA, distribute the trust anchor via a trusted administrative channel and restrict trust scope; never install an arbitrary leaf certificate as a root CA just to bypass connection errors.

### Checking validity periods and intended usage

Certificates have `notBefore` and `notAfter` timestamps. The client must confirm the current time falls within the validity window, accounting for clock skew policy. A server or client with an inaccurate clock may report a certificate as not yet valid or expired even when configured properly.

The client must also verify permitted usage, such as `serverAuth` in Extended Key Usage when specified, Key Usage, and CA constraints. A certificate intended solely for another purpose is not automatically suitable for authenticating an HTTPS server.

## 4. Hostname verification: does the certificate match the intended server?

Certificate chain verification answers the question: "Was this certificate issued by a CA I trust?" Hostname verification answers the question: "Does this certificate represent the exact hostname in the URL I am connecting to?" Both checks are mandatory.

### Subject Alternative Name (SAN)

DNS names or IP addresses represented by a certificate are declared in the **Subject Alternative Name (SAN)** extension. For the URL `https://login.example.test`, the client must check that the certificate has a DNS SAN matching `login.example.test`. If the URL uses an IP address, the certificate needs a matching IP SAN; a DNS SAN containing an IP-like string does not substitute for an IP SAN.

Do not rely on Common Name (CN) as a substitute for SAN. Modern standards and implementations use SAN to identify server identities. If SAN lacks a matching entry, the client must raise a hostname verification error.

### Wildcard certificates

A wildcard certificate can represent a set of hostnames according to matching rules—for example, `*.example.test` typically matches `login.example.test`. It does not implicitly match multiple subdomain levels such as `auth.login.example.test`, nor does it represent the apex domain `example.test`. Follow the TLS client's wildcard rules and avoid overly broad wildcards when unnecessary.

Wildcard certificates are convenient for infrastructures with many subdomains, but the blast radius of private key compromise is also larger. If multiple services share one wildcard key, compromise of one host increases risk to all other hostnames. Certificates and keys can be separated by service or trust zone to limit impact.

### SNI (Server Name Indication)

A single IP address can host multiple hostnames. During the TLS handshake, the client normally sends **SNI** to tell the server which hostname it wants to reach. The server uses that hint to select the matching certificate and configuration.

SNI does not replace hostname verification. The client must still match the received certificate against the hostname in the URL. If the client sends the wrong SNI, the server may return another website's certificate and the client must reject it if it fails to match.

## 5. Client HTTPS certificate verification workflow

When connecting to an OAuth/OIDC endpoint, a client can follow this conceptual workflow:

1. Parse the URL and extract the target hostname or IP address.
2. Establish TLS to that server; send appropriate SNI when using a hostname.
3. Receive the leaf certificate and certificate chain supplied by the server.
4. Build a certificate path up to a trust anchor in the trust store.
5. Verify signatures, CA constraints, algorithms, Key Usage, and Extended Key Usage per policy.
6. Check validity periods and certificate revocation requirements per environment policy.
7. Match the hostname/IP in the URL against the leaf certificate's SAN.
8. Complete the HTTPS connection and send the HTTP request only after all mandatory checks succeed.

If any mandatory verification step fails, the client must abort the connection and never send authorization codes, client secrets, refresh tokens, or access tokens. Never downgrade certificate errors into ignorable warnings in production flows.

## 6. TLS versions and secure configuration

New endpoints should support TLS 1.3 and at least TLS 1.2 where compatibility with legitimate clients is still required. TLS 1.0 and TLS 1.1 are deprecated and should not be enabled for new systems. Cipher suite configuration must follow current platform and security standards; disable weak algorithms, obsolete encryption modes, and configurations allowing insecure downgrades.

Operational principles:

- Prefer TLS 1.3; retain TLS 1.2 only with secure configuration where compatibility requires it.
- Disable SSL and unsupported legacy TLS versions.
- Use certificates with keys and algorithms matching current policy.
- Protect private keys in a key management system, HSM, or suitable secret store.
- Automate renewal and deployment of certificates before expiration; monitor remaining validity.
- Disallow downgrades or fallback to HTTP when TLS fails.
- For browser-interactive websites, consider HSTS so browsers connect exclusively via HTTPS once policy is established.

TLS 1.3 typically reduces connection setup round trips and eliminates many legacy algorithms. However, upgrading the TLS version does not fix hostname, trust store, or endpoint configuration errors. Both protocol version and server identity verification must be correct.

## 7. Certificate revocation and trust status

A certificate can be revoked before expiration if its private key is compromised, the domain is no longer controlled, or the CA detects misissuance. Two common mechanisms distribute revocation information:

- **CRL (Certificate Revocation List):** list of revoked certificates published by a CA.
- **OCSP (Online Certificate Status Protocol):** mechanism to query a certificate's status from an OCSP responder. OCSP stapling allows the server to include an OCSP response during the TLS handshake where supported.

Practical revocation checking depends on client type, CA, policy, and network environment. Some clients check CRL/OCSP, others use alternative mechanisms, and behaviors differ when responders are unreachable. Organizations must define clear policies for sensitive endpoints, verify client support, and monitor revocation events. Never assume all TLS clients perform identical revocation checks.

If a certificate is revoked, deploy a replacement certificate, protect or rotate the private key if key compromise is possible, update load balancer/proxy configurations, and verify backend nodes. In a key-compromise incident, issuing a new certificate while reusing the old private key does not eliminate the risk.

## 8. TLS across OAuth 2.0 and OIDC endpoints

### Authorization endpoint

The authorization endpoint is typically opened in a browser. TLS protects login sessions, consent, and redirect responses in transit. The client must redirect users to the HTTPS endpoint obtained from trusted issuer configuration or metadata. Never send users to an endpoint merely because its URL appeared in an unverified parameter.

The client's redirect URI is also part of the trust boundary. Production web applications require an HTTPS callback under their own control. Native applications have loopback or redirect exceptions defined in RFC 8252; those exceptions do not justify using arbitrary HTTP for general callbacks.

### Token endpoint

The token endpoint receives authorization codes, refresh tokens, and client authentication credentials depending on the grant. Clients must verify TLS and hostname before transmitting this data. Never disable certificate verification just to work around connection errors to the token endpoint.

If the token endpoint returns an HTTP redirect, clients should not automatically forward credentials or sensitive request bodies to a different hostname. Check endpoint configuration and redirect policy; accept only specified and trusted behavior so authorization codes or client credentials are never sent to an unintended host.

### Discovery and Authorization Server Metadata

OIDC Discovery provides the OpenID Provider metadata document, typically fetched at a well-known URL derived from the issuer. OAuth Authorization Server Metadata is defined in RFC 8414. Metadata can contain URLs such as `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, `userinfo_endpoint`, `revocation_endpoint`, and `introspection_endpoint`, along with lists of supported grants, response types, scopes, and authentication methods.

Clients must start from an issuer configured or trusted by the organization. When fetching metadata:

1. Connect to the discovery/metadata URL over HTTPS and verify the certificate and hostname.
2. Check that the `issuer` value in the document matches the configured and trusted issuer exactly.
3. Validate endpoint URLs against the system's trust policy; sensitive endpoints must use HTTPS.
4. Do not automatically send credentials or tokens to a new hostname solely because metadata changed; endpoint source changes must be controlled and monitored.
5. Cache metadata according to proper rules and handle changes in a controlled manner, avoiding indefinite stale usage or unbounded re-fetching.

Metadata is configuration data that directly dictates where a client sends codes, tokens, and key-verification requests. If a client accepts metadata from an untrusted issuer or skips issuer checks, an attacker can steer the client to endpoints under the attacker's control. For systems allowing user-supplied issuers, enforce an issuer allowlist and mitigate SSRF when the backend fetches metadata or JWKS from user-provided URLs.

### JWKS endpoint

`jwks_uri` provides the public key set that a client or Resource Server uses to verify token signatures per relevant protocols and profiles. HTTPS and hostname verification protect the connection to the key source. However, valid TLS does not replace checking whether the key belongs to the right issuer and whether the algorithm is permitted.

Resource Servers must bind JWKS to a trusted issuer, select a key matching `kid` and a policy-permitted algorithm, and verify the signature and claims such as `iss`, `aud`, and `exp`. Never accept keys from an untrusted URL specified arbitrarily by a token. When an issuer rotates keys, caching and JWKS fetching must support safe updates while preventing a forged token from forcing continuous downloads or downloads from arbitrary sources.

### UserInfo, introspection, and revocation endpoints

The UserInfo endpoint receives an access token to return user information under OIDC. The introspection endpoint lets authorized parties query the status of opaque tokens or tokens per supported profiles. The revocation endpoint receives tokens to revoke. All of these endpoints must be called over HTTPS with verified hostnames before sending bearer tokens or client credentials.

For every endpoint, verify the exact hostname and issuer, never put tokens in URLs, never log tokens, and never forward tokens to other hosts via unapproved redirects. Resource Servers must still enforce authorization checks even when the TLS connection succeeds.

## 9. TLS termination at a load balancer or reverse proxy

In real-world infrastructure, TLS may terminate at a load balancer, API gateway, or reverse proxy rather than inside the application process. There are then two connection legs:

```mermaid
flowchart LR
    C[Browser / mobile / service] -->|HTTPS: TLS leg 1| P[Load balancer / reverse proxy]
    P -->|Internal TLS or protected channel: TLS leg 2| A[OAuth/OIDC application]
```

TLS leg 1 protects the connection from client to proxy. If the proxy forwards requests over an internal network via plain HTTP, data can be read or modified on that segment. Internal networks are not implicitly safe; use TLS between proxy and backend or an equivalent protection mechanism based on your threat model.

When a proxy terminates TLS, the backend may receive headers describing scheme, hostname, or client address. Trust headers such as `Forwarded` or `X-Forwarded-Proto` only from authenticated and controlled proxies; external clients must never be permitted to inject values that trick the backend into thinking a request arrived over HTTPS. Misconfiguration can cause HTTP redirects, cookies missing the `Secure` attribute, or wrong endpoint URLs.

If mTLS is used between internal components, verify the client certificate at the proxy/backend and map the certificate identity to permitted service permissions. Never treat arriving from an internal network as sufficient proof to skip authentication or authorization.

## 10. Mutual TLS and its boundary with OAuth client authentication

In standard HTTPS, the client verifies the server certificate. With **mutual TLS (mTLS)**, the server also requires the client to present a certificate and prove possession of the corresponding private key. mTLS can authenticate workloads or confidential clients in environments requiring strong machine-to-machine identity.

OAuth 2.0 defines a mutual TLS client authentication profile in RFC 8705. That profile also describes certificate-bound access tokens, where a token is bound to the client certificate to reduce the risk of stolen tokens being replayed from another client. Resource Servers must verify both the token and certificate proof per that profile.

Distinguish these three concepts:

- TLS server authentication verifies the server the client is connecting to.
- mTLS client authentication verifies the client/workload at the TLS layer.
- OAuth client authentication verifies the client at the token endpoint using its registered method, which may be a client secret, private key JWT, mTLS, or another supported method.

These layers can work together but do not automatically replace each other. mTLS does not prove an end user has signed in; access tokens still require appropriate scopes, audiences, and permissions. A valid client certificate also does not mean the client is allowed to call every API.

## 11. Certificate management across the service lifecycle

TLS certificates normally have finite lifetimes. Secure operations require processes for issuance, deployment, renewal, key rotation, and revocation.

### Issuance

Before requesting a certificate, identify the exact hostnames or IPs to protect, environment, owner, TLS termination point, and appropriate CA. Include in SAN only necessary names under your control. Private keys should be generated and stored in restricted-access locations; in high-assurance environments, consider HSMs or key management services.

### Renewal and rotation

Configure alerts ahead of expiration and automate renewal wherever possible. When deploying a new certificate, confirm that every node, proxy, gateway, and deployment region has received the correct certificate and intermediate chain. Verify hostname, validity period, and endpoints after changes. When rotating the private key as well, ensure the new key is deployed properly and the old key is retired securely.

### Revocation and key-compromise response

When a private key is compromised or a certificate is no longer trustworthy, revoke the certificate, issue a new key pair and certificate, update all TLS termination points, and inspect access logs. If the certificate was shared across multiple hostnames or services, determine the full blast radius. Remove copies of the old private key from accessible storage and audit permissions that were used to access the key.

### Monitoring

Track expiration dates, handshake errors, hostname mismatches, missing intermediate chains, CA changes, `jwks_uri` changes, policy-relevant OCSP/CRL errors, and certificate deployment events. Alerts should include endpoint, hostname, environment, and timestamp, without including tokens or secrets.

## 12. How to inspect TLS and hostnames

Common command-line tools can inspect endpoints during development or investigation. Run checks only against hostnames and systems you are authorized to test.

### Checking with curl

```bash
curl --verbose --show-error \
  https://login.example.test/.well-known/openid-configuration
```

Standard `curl` verifies certificates and hostnames against the environment's trust store. The verbose flag helps observe connection details and TLS errors. Never add `-k` or `--insecure` in verification tests because those flags bypass certificate errors.

### Checking certificates and SNI with OpenSSL

```bash
openssl s_client \
  -connect login.example.test:443 \
  -servername login.example.test \
  -verify_hostname login.example.test \
  -verify_return_error \
  -showcerts
```

This illustrative command asks the server to return the certificate matching SNI, checks the hostname, and reports verification errors. Results also depend on the trust store and OpenSSL version. Specifying an appropriate CA bundle for the environment may be needed; never resolve errors by disabling verification.

### Pre-production checklist

- [ ] Endpoint URLs use HTTPS and hostnames match the issuer configuration.
- [ ] Certificate chain builds up to a managed, trusted trust anchor.
- [ ] Leaf certificate is within its validity period and has a SAN matching the hostname/IP.
- [ ] Certificate has appropriate key usage and algorithms.
- [ ] Client supports secure TLS versions and does not fall back to HTTP.
- [ ] Returned metadata has `issuer` matching the trusted issuer exactly.
- [ ] Endpoints and JWKS URLs are validated against trust policy.
- [ ] No options disabling certificate verification exist in production configuration.
- [ ] Proxies and backends protect both connection legs per the threat model.
- [ ] Certificates have renewal, rotation, revocation, and monitoring procedures.

## 13. Common errors and proper fixes

| Error | Common cause | Proper fix |
|---|---|---|
| Certificate expired | Certificate expired or a node was not updated | Renew and deploy consistently; check all nodes, proxies, and system clocks. |
| Hostname mismatch | SAN does not match the URL hostname or client connected to the wrong host | Fix the URL or issue a certificate with the right SAN; never disable hostname verification. |
| Unknown CA / unable to build chain | Missing intermediate, CA missing from trust store, or internal CA not distributed | Configure the full chain and distribute the trust anchor via a trusted administrative channel. |
| Certificate not yet valid | Clock skew or certificate issued with a future start time | Synchronize time and re-check certificate validity dates. |
| Wrong certificate returned | Wrong SNI, proxy chose the wrong virtual host, or binding misconfiguration | Inspect SNI, hostname, listener configuration, and certificates on every node. |
| TLS handshake failure | Incompatible TLS version, cipher suite, algorithm, or client certificate requirement | Compare policies on both ends and enable supported secure versions/configurations. |
| Metadata endpoint changed hostname | Issuer or metadata configuration changed unexpectedly | Verify the issuer and change with the owner; never automatically send credentials to a new host. |
| Backend generates HTTP redirects | Proxy terminates TLS but backend does not recognize the trusted original scheme | Configure controlled proxy headers and protect the proxy-backend connection. |

Never resolve these errors by disabling certificate verification, trusting all CAs, skipping hostname checks, or sending sensitive data over HTTP. Those shortcuts turn an investigable configuration error into a vulnerability enabling server impersonation.

## 14. Misconceptions to avoid

- **"Having HTTPS means the endpoint is definitely trustworthy."** HTTPS only authenticates the server against CAs and hostnames trusted by the client; the application must still verify issuer, metadata, and tokens per OAuth/OIDC.
- **"A certificate signed by a trusted CA works for any hostname."** The certificate's SAN must match the hostname or IP in the URL.
- **"Sending the right SNI makes hostname verification unnecessary."** SNI helps the server choose a certificate; the client must still inspect the returned certificate.
- **"TLS authenticates the user."** A TLS server certificate authenticates the endpoint; user authentication belongs to OIDC or another identity mechanism.
- **"mTLS replaces access tokens and scopes."** mTLS authenticates the client at the connection layer; the API still makes resource authorization decisions.
- **"TLS terminates at the load balancer, so the internal network is safe."** The proxy-to-backend leg still requires protection based on the threat model.
- **"Fetching metadata over HTTPS means every URL inside it can be trusted."** Verify issuer, endpoint policies, and JWKS provenance; never automatically forward tokens to unfamiliar hosts.
- **"Certificate verification can be disabled temporarily in production."** Disabling verification removes protection against server impersonation and can expose credentials/tokens.

## 15. Takeaways

TLS protects connection confidentiality and integrity while helping clients authenticate servers. For HTTPS to be secure, clients must verify the certificate chain up to a trusted trust anchor, check validity periods and intended usage, and match SAN against the hostname or IP in the URL. SNI helps the server pick a certificate but does not replace hostname verification. Authorization, token, discovery, JWKS, UserInfo, introspection, revocation, and Resource Server endpoints all require secure connections. Metadata must bind to a trusted issuer; JWKS must come from the right source; and tokens still require signature/state, issuer, audience, expiration, and permission verification. mTLS can add client/workload authentication without replacing user authentication or API authorization. Never ignore certificate errors in production; resolve them by fixing hostnames, CA chains, clocks, TLS configuration, or certificate issuance and rotation processes.

## Reference standards

- RFC 8446 — *The Transport Layer Security (TLS) Protocol Version 1.3*.
- RFC 9110 — *HTTP Semantics*, relevant URI and HTTPS sections.
- RFC 9525 — *Service Identity in TLS*, service identity verification guidance.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- OpenID Connect Discovery 1.0 — OpenID Provider metadata discovery mechanism.
- RFC 8252 — *OAuth 2.0 for Native Apps*, redirect and loopback rules for native applications.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
