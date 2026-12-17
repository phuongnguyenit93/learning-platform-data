# Mutual TLS and Certificate-Bound Access Tokens

A bearer access token can be used by any party holding it. If the token is copied from logs, memory, a device, or an insecure channel, an attacker who obtains the token can attempt API calls until the token expires or is revoked. Sender-constrained tokens mitigate this risk by binding the token to a cryptographic proof that only the party issued the token can produce.

With OAuth 2.0 Mutual TLS (mTLS) under RFC 8705, that proof is the client certificate presented during the TLS handshake. The authorization server can use the certificate to authenticate the OAuth client and simultaneously issue an access token bound to that certificate. When calling a resource server, the client must present the corresponding certificate; the resource server compares the certificate thumbprint against the binding information inside the token.

## 1. Bearer Tokens vs. Sender-Constrained Tokens

With a standard bearer token, usage rights are tied to possessing the token value. The resource server validates the token and its claims, then accepts the token sent in `Authorization: Bearer`. The sender does not need to prove that it is the client that originally received the token.

A sender-constrained token adds a condition: the sender must prove possession of the key or credential linked to the token. In mTLS, the client proves control of the private key corresponding to the client certificate during TLS establishment. The resource server checks whether the presented certificate is the exact certificate referenced by the token.

| Characteristic | Bearer Access Token | Certificate-Bound Access Token |
|---|---|---|
| Usage Requirement | Possession of a valid token | Possession of the token and proof of possession of the bound certificate's private key |
| Request Proof | Token in the HTTP request | Token plus the client certificate in the TLS handshake |
| Copied Token | Can be reused by whoever obtains the token | Insufficient to call the API without the corresponding private key/certificate |
| Infrastructure Dependency | Server-side TLS and token verification | Mutual TLS, certificate management, and binding checks at the resource server |

Certificate binding does not turn a token into an absolute secret. If an attacker obtains both the token and the private key, or compromises a device capable of using the private key, they can still impersonate the client. Therefore, mTLS must be paired with key protection, reasonable token lifetimes, access controls, and monitoring.

## 2. How Does Mutual TLS Work?

In standard TLS, the client verifies the server certificate to ensure it is connecting to the right server. In mutual TLS, the server also requires the client to present a certificate. The client proves possession of the private key through the TLS handshake authentication steps; the private key is never sent over the network.

```text
OAuth client                  Authorization Server / Resource Server
     |                                      |
     |------ initiate TLS handshake ------->|
     |<----- server certificate ------------|
     |------ client certificate ----------->|
     |------ proof of private key --------->|
     |<----- authenticated TLS connection --|
     |                                      |
     |------ HTTP request + access token -->|
     |<------------- response --------------|
```

The server validates the client certificate against its trust configuration, such as certificate chain, validity period, key usage, and revocation status per policy. The TLS handshake confirms that the connecting party controls the private key matching the presented certificate.

The client certificate contains the public key and identity attributes; the corresponding private key must be kept secret. The private key can reside in an HSM, smart card, hardware security module, or OS keystore. Do not embed shared private keys in application source code or extractable installation packages.

TLS server authentication must still be performed normally. mTLS does not replace the client's obligation to verify the server certificate, check the hostname, and use a secure TLS version/configuration.

## 3. Two Distinct Roles of mTLS in OAuth

RFC 8705 uses mTLS for two related yet independent purposes:

1. **OAuth client authentication:** the client proves its identity to the authorization server using a client certificate at the token endpoint or protected OAuth endpoints.
2. **Certificate-bound access token:** the authorization server binds the access token to the certificate's thumbprint; the resource server requires the same certificate when the token is used.

These two functions are not automatically synonymous. A client can authenticate with mTLS yet receive an unbound bearer token if the authorization server does not apply certificate binding. Conversely, a resource server receiving a client certificate is not enough to accept a token if the token was not issued for that certificate.

OAuth client registration can declare an mTLS authentication method such as `tls_client_auth` or `self_signed_tls_client_auth`. With `tls_client_auth`, the certificate is verified against the authorization server's trust anchors and registration rules. With `self_signed_tls_client_auth`, the authorization server verifies a self-signed certificate against the certificate metadata registered for the client. Choosing between them depends on the certificate issuance and management model.

When authenticating a client at the token endpoint, the authorization server must verify that the certificate belongs to the specific registered client. It should not simply accept any certificate with a valid chain; it must associate the certificate with the client ID per configuration and policy.

## 4. Certificate-Bound Access Tokens Under RFC 8705

When an authorization server issues a certificate-bound access token, the token contains confirmation information (`confirmation`) indicating the bound client certificate. For JWT access tokens, this is represented by the `cnf` claim and its `x5t#S256` member.

`x5t#S256` is the SHA-256 thumbprint of the X.509 certificate encoded in Base64URL without padding. Specifically, the value is computed over the DER encoding of the certificate:

```text
x5t#S256 = BASE64URL-NOPAD(SHA-256(DER(client_certificate)))
```

Illustrative payload example:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "service-order-api",
  "aud": "https://shipping.example.com/",
  "exp": 1796386600,
  "iat": 1796383000,
  "scope": "shipment:create",
  "cnf": {
    "x5t#S256": "W8zYpQe6p3X4Qm7r2nV5cA1bD9fG0hJkL2mN4oP6qRs"
  }
}
```

`cnf` is the claim confirming the sender-constraint method. The resource server must understand `x5t#S256` per RFC 8705 and check the thumbprint of the client certificate actually used on the connection. Do not treat the mere presence of `cnf` as sufficient; its value must match the certificate authenticated at the TLS layer.

For opaque access tokens, the resource server can obtain `cnf` information via an introspection response. The token lookup mechanism must be configured trustworthily and the response authenticated over a protected channel. Whether the token is a JWT or opaque, the resource server must still perform the certificate matching step.

## 5. Token Issuance and Usage Flow

A typical flow consists of the following steps:

1. **Client registration:** the client registers its mTLS method, certificate, or trust configuration with the authorization server.
2. **Establish mTLS connection to the token endpoint:** the client presents its certificate and proves possession of the private key.
3. **Client authentication and request validation:** the authorization server identifies the client and validates the grant, subject, scope, audience/resource, and relevant policies.
4. **Token issuance:** the authorization server creates the access token and attaches `cnf.x5t#S256` for the authenticated certificate.
5. **Calling the resource server:** the client opens an mTLS connection to the API, presents the corresponding certificate, and sends the access token.
6. **API verification:** the resource server authenticates the TLS client certificate, validates the access token, computes the certificate thumbprint, and matches it against the `cnf` claim or introspection data.
7. **Authorization checks:** after verifying the token and sender binding, the API enforces audience, scope, expiration, issuer, and business policies.

Example requests to the resource server can still use the `Bearer` authorization scheme:

```http
GET /v1/shipments HTTP/1.1
Host: shipping.example.com
Authorization: Bearer CERTIFICATE_BOUND_ACCESS_TOKEN
```

The difference lies in the TLS connection: the client must present the certificate bound inside the token. If only the bearer token value is sent over a TLS connection without the matching certificate, the resource server must reject it.

## 6. Resource Server Certificate Binding Verification

The resource server must check both the token and the certificate. A general sequence:

1. Validate the TLS client certificate against the API's trust configuration. Obtain the leaf certificate actually presented by the client, not a certificate self-declared in the HTTP request.
2. Verify the access token according to the chosen profile: signature or introspection, issuer, audience, expiration, and required claims.
3. Read `cnf.x5t#S256` from the verified JWT or trusted introspection response.
4. Compute SHA-256 over the DER encoding of the verified leaf certificate and encode as unpadded Base64URL.
5. Compare the two thumbprints using a safe comparison; if `cnf` is missing, malformed, or does not match, reject the token.
6. Enforce scope and business permissions after sender binding succeeds.

Illustrative pseudocode:

```text
function authorizeRequest(request):
    clientCertificate = requireAuthenticatedTlsClientCertificate(request.connection)
    token = requireBearerToken(request.headers)
    claims = validateAccessToken(token)

    expectedThumbprint = claims.cnf["x5t#S256"]
    actualThumbprint = base64urlNoPadding(sha256(der(clientCertificate)))

    if expectedThumbprint is missing or not constantTimeEqual(expectedThumbprint, actualThumbprint):
        rejectUnauthorized()

    requireExpectedAudience(claims.aud)
    requireRequiredScope(claims.scope)
    allowRequest()
```

This is pseudocode, not complete production code. `validateAccessToken` must verify the issuer and validity before using any claims. `requireAuthenticatedTlsClientCertificate` must retrieve the certificate from the authenticated TLS state. Thumbprint comparison is only meaningful when both inputs come from trusted sources.

If the API uses opaque tokens, replace reading JWT claims with introspection and extract `cnf` from the response. The resource server must not skip sender binding merely because the token is opaque or because introspection returns `active: true`.

## 7. When TLS Terminates at a Reverse Proxy or Gateway

In real-world deployments, TLS often terminates at a load balancer, API gateway, or reverse proxy before the request reaches the application. In that setup, the backend application may not directly observe the original TLS client certificate. If the gateway simply forwards headers sent by the client, an attacker can spoof certificate metadata.

There are two common design approaches:

- **Gateway enforces sender binding:** the gateway authenticates the client certificate, validates the token, and matches `cnf` before forwarding the request to the backend. The backend only accepts requests already checked by a trusted gateway.
- **Gateway securely forwards certificate identity:** the gateway strips any client-supplied certificate headers, then generates verified metadata over a protected backend channel. The backend trusts this header only when the request is guaranteed to come from an authenticated gateway, such as via internal mTLS or an equivalent authentication mechanism.

Do not trust common headers like `X-Client-Cert` or `X-Forwarded-Client-Cert` without controlling both their origin and transport path. The gateway must prevent clients from overwriting headers, restrict the backend to accept traffic only from the gateway, and protect metadata from tampering in transit. If the backend is directly reachable from an untrusted network, an attacker can bypass the gateway's verification layer.

Certificate forwarding must preserve the exact DER certificate or the thumbprint computed from the authenticated certificate. Do not substitute a subject name, serial number, or proxy-supplied string for `x5t#S256` without an equivalent verification process.

## 8. Certificate and Private Key Management

Certificate-bound tokens depend directly on certificate and private key lifecycles. Operations teams need procedures for issuance, distribution, rotation, revocation, and incident response.

- **Per-client issuance:** avoid sharing a single certificate and private key across multiple services. Dedicated certificates contain the blast radius when a workload is compromised and support auditing.
- **Private key protection:** prefer HSM, TPM, secure enclave, or OS keystores where appropriate. Restrict read and usage permissions on keys; do not export private keys unnecessarily.
- **Chain and usage verification:** check CA/trust anchors, validity period, key usage, and extended key usage against client certificate policies. Clearly define how self-signed certificates are handled if `self_signed_tls_client_auth` is used.
- **Revocation:** define certificate status checks such as CRL or OCSP if supported by infrastructure; additionally, revoke the associated client or tokens at the authorization server.
- **Rotation:** issue and register the new certificate before migrating workloads; ensure both the authorization server and resource server trust the new configuration during the transition window.
- **Handling old tokens:** tokens bound to the old certificate's thumbprint will no longer match the new certificate. The client must acquire new tokens after changing certificates, unless policies and configuration explicitly support multiple certificates.
- **Key compromise response:** revoke the certificate, halt or isolate the workload, invalidate related tokens, and review logs/audits to determine impact scope.

The thumbprint is computed over the entire DER certificate, not just the public key. When a certificate is renewed or reissued, its thumbprint usually changes even if the public key stays the same. Therefore, certificate rotation must be coordinated with obtaining new tokens and updating trust configurations.

## 9. Benefits and Limitations of Certificate Binding

Certificate-bound access tokens reduce the value of an isolated stolen token. An attacker possessing the token without the corresponding private key cannot establish mTLS with the bound identity. This mechanism fits service-to-service communication, workloads in managed certificate environments, and high-security APIs.

However, mTLS does not solve every risk:

- If a legitimate endpoint or process is compromised, an attacker can invoke operations using the private key even if the key cannot be exported.
- If both the token and the private key are exposed, the attacker can use both.
- If a gateway skips verification or forwards certificate identity insecurely, sender binding can be defeated at the architectural layer.
- If the resource server only checks the token signature without matching the thumbprint, the token continues to function as a bearer token.
- mTLS increases operational overhead for certificate management, client configuration, connections, proxies, and trust store operations.
- Certificate binding does not replace audience, scope, authorization policies, token expiration, or revocation.

For mobile apps or user devices, issuing and protecting client certificates must be evaluated against platform capabilities. Keys can be stored in secure hardware when supported, but device enrollment, replacement, and revocation procedures are still required. Never assume every mobile app can embed a shared certificate inside the application binary.

## 10. Comparing mTLS and DPoP

Both mTLS and Demonstrating Proof of Possession (DPoP, RFC 9449) can bind tokens to client-controlled proof, but their mechanisms differ:

| Criterion | mTLS Certificate-Bound Token | DPoP-Bound Token |
|---|---|---|
| Proof | Client certificate and private key in the TLS handshake | DPoP proof JWT signed with the client's private key per request |
| Protocol Layer | TLS connection | HTTP application layer |
| Required Infrastructure | Mutual TLS support and certificate management | DPoP support at the authorization server and resource server |
| Token Binding | `cnf.x5t#S256` referencing the certificate thumbprint | `cnf.jkt` referencing the JWK public key thumbprint |
| Typical Use Case | Workloads/servers with managed certificate infrastructure | Applications needing sender constraints without relying on end-to-end mTLS |

The two mechanisms cannot be swapped simply by changing a claim. The resource server must verify the corresponding proof type. DPoP proofs also bind to the HTTP method and URI, include issuance time and proof identifier, and can use nonces per policy; mTLS relies on the client certificate over the TLS connection.

## 11. Common Implementation Pitfalls

- **Enabling mTLS only at the token endpoint:** the client authenticates with a certificate, but the output token is unbound. Verify that the authorization server actually issues `cnf` when certificate binding is requested.
- **Not checking `cnf` at the resource server:** the API accepts the token without matching the certificate. Sender constraints must be enforced wherever the token is used.
- **Comparing the wrong data:** computing the thumbprint from the public key, subject DN, or PEM text instead of the DER certificate per RFC 8705.
- **Trusting client-supplied certificate headers:** attackers can inject forged headers. Use only certificates authenticated in TLS or metadata generated by a trusted gateway.
- **Sharing private keys:** a single compromised workload affects multiple clients. Issue per-client certificates and restrict key permissions.
- **Rotating certificates while retaining old tokens:** the thumbprints no longer match. Coordinate new certificate issuance with acquiring new tokens.
- **Skipping audience/scope checks:** sender binding only proves the sender holds the right credential; it does not prove the token is meant for the target API or action.
- **No plan for proxy TLS termination:** the backend may be unable to verify the real certificate. Design clear trust boundaries and metadata forwarding channels.
- **Ignoring certificate revocation:** a compromised certificate may continue to be accepted for some time if trust stores and revocation status are not updated.

## 12. Design and Operations Checklist

Before deploying certificate-bound access tokens, development teams should verify:

- [ ] Clients are registered with the proper mTLS client authentication method when using mTLS to authenticate at the authorization server.
- [ ] The authorization server issues tokens containing `cnf.x5t#S256` bound to the expected certificate.
- [ ] Private keys are protected and certificates are issued per client/workload per policy.
- [ ] Both the token endpoint and resource server configure TLS properly; the resource server authenticates client certificates.
- [ ] The resource server validates tokens, reads `cnf`, and compares the thumbprint against the actually authenticated leaf certificate.
- [ ] For opaque tokens, introspection responses are authenticated and provide the correct `cnf`.
- [ ] Gateways/proxies prevent clients from spoofing certificate headers; backends trust metadata only from authenticated sources.
- [ ] Audience, scope, issuer, expiration, and business policies are still enforced.
- [ ] Procedures exist for certificate issuance, rotation, revocation, and token reissuance when thumbprints change.
- [ ] Contingency plans exist for certificate expiration, revocation, private key compromise, or trust service outages.
- [ ] Logs and telemetry do not store access tokens, private keys, or sensitive certificate data beyond operational needs.
- [ ] Testing covers copied tokens used with wrong certificates, expired certificates, mismatched thumbprints, and proxied requests.

mTLS and certificate-bound access tokens add proof regarding the request sender. The authorization server binds the token to a certificate via `cnf.x5t#S256`, while the resource server validates the connection certificate and matches the thumbprint before granting access. Combined with proper key management, audience, scope, and revocation, this mechanism reduces the risk of stolen access tokens being reused from another client.
