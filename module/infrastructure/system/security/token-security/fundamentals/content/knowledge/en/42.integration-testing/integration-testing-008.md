# Testing TLS

TLS protects transport between clients, the Authorization Server, the Resource Server, and internal services. In token security systems, an access token may be properly signed and validated yet still be exposed if a client sends it over an insecure connection, or if an intermediary impersonates a server to steal it. Therefore, integration testing must verify both the **TLS channel** and **HTTP-layer token authentication behavior**.

This lesson belongs to the **Integration testing** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on setting up a TLS test environment, verifying server certificates, hostnames, TLS versions, mutual TLS (mTLS), the OAuth 2.0 Token Endpoint, the Resource Server, and client-certificate-bound access tokens.

## 1. What Does TLS Protect in Token Flows?

TLS establishes an encrypted channel and authenticates peers per trust configuration. With standard HTTPS, the client verifies the server certificate and hostname; the server proves possession of the corresponding private key. With mTLS, the server also requests and verifies the client certificate during the TLS handshake.

An OAuth/OIDC flow often involves multiple independent connections:

~~~mermaid
flowchart LR
    C["Web / Mobile Client"] -->|"HTTPS + TLS"| AS["Authorization Server"]
    C -->|"HTTPS + Bearer Access Token"| RS["Resource Server"]
    RS -->|"HTTPS + client authentication"| AS
    RS -->|"TLS or mTLS"| DB["Internal Service / Data API"]
    AS -->|"TLS or mTLS"| KMS["Key / Certificate Service"]
~~~

Each connection must be tested for its specific role:

| Connection | What to Verify |
| --- | --- |
| Client → Token Endpoint | Client verifies the server certificate and hostname properly; tokens, authorization codes, and client secrets never travel over plain HTTP |
| Client → Resource Server | Access tokens are sent only over HTTPS; the API rejects sensitive requests over plaintext channels |
| Resource Server → Introspection Endpoint | TLS connection is verified; Resource Server credentials are protected |
| Service → Service | Peer certificates, trust chains, and workload permissions are verified; if using mTLS, client certificates are verified |
| Resource Server → Authorization Server JWKS/metadata endpoint | Connects to the exact configured issuer; never trusts URLs or keys self-specified by untrusted tokens |

TLS **does not replace** access token verification. TLS authenticates and protects the channel; the Resource Server must still verify signatures or introspection, issuer, audience, expiration, token type, scopes, and resource permissions.

## 2. Components of a TLS Test

A useful test suite should generate certificates with varying properties:

- **Root test CA:** a test-only root CA intentionally imported into the client's trust store.
- **Intermediate CA:** used to verify the server sends the complete certificate chain and the client builds the trust chain.
- **Server certificate:** carries a SAN matching the hostname used by the test client, a valid lifetime, and Extended Key Usage suitable for server authentication.
- **Client certificate:** used in mTLS, carries EKU suitable for client authentication, and is signed by a CA trusted by the server.
- **Untrusted certificate:** signed by a different CA to test untrusted scenarios.
- **Expired certificate:** expired to verify handshakes are rejected.
- **Wrong-hostname certificate:** carries a SAN that does not match the request hostname.

Never use production certificates, real private keys, or real user tokens in tests. Generate test-only CAs and key pairs, such as via build fixtures or an internal test PKI. Test private keys must have restricted access permissions and must never be accidentally committed into release artifacts.

Conditions that should be tested individually:

| Condition | Expected Result |
| --- | --- |
| Valid server certificate, trusted chain, matching SAN | TLS handshake succeeds |
| Signing CA not in trust store | Client rejects handshake |
| SAN does not match hostname | Client rejects handshake |
| Expired or not-yet-valid certificate | Handshake rejected |
| Server omits required intermediate certificate | Client fails to build trust chain and rejects |
| Certificate lacks appropriate EKU | Rejected per verification policy |
| Certificate rotated to a newly trusted CA | Connection succeeds during transition period |

## 3. Testing HTTPS Server Certificates and Hostnames

Clients must verify two distinct things: the certificate is signed by a trusted CA and the certificate represents the exact hostname in the URL. Checking only the certificate signature while skipping hostname verification still permits connections to an imposter server.

For example, if tests call `https://localhost:8443`, the server certificate needs SAN `DNS:localhost`. If calling by IP address `https://127.0.0.1:8443`, the certificate must carry an IP-type SAN; a DNS SAN does not automatically match an IP address.

### Creating an HttpClient Using a Test Trust Store

The Java example below builds a client trusting the test CA. Tests can also pass a client key store when mTLS is needed:

~~~java
static SSLContext createSslContext(
        KeyStore trustStore,
        KeyStore clientKeyStore,
        char[] clientKeyPassword
) throws GeneralSecurityException {
    TrustManagerFactory trustManagers =
            TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm()
            );
    trustManagers.init(trustStore);

    KeyManager[] keyManagers = null;
    if (clientKeyStore != null) {
        KeyManagerFactory clientKeys =
                KeyManagerFactory.getInstance(
                        KeyManagerFactory.getDefaultAlgorithm()
                );
        clientKeys.init(clientKeyStore, clientKeyPassword);
        keyManagers = clientKeys.getKeyManagers();
    }

    SSLContext context = SSLContext.getInstance("TLS");
    context.init(
            keyManagers,
            trustManagers.getTrustManagers(),
            new SecureRandom()
    );
    return context;
}

static HttpClient httpsClient(SSLContext sslContext) {
    return HttpClient.newBuilder()
            .sslContext(sslContext)
            .connectTimeout(Duration.ofSeconds(3))
            .build();
}
~~~

Required imports include `javax.net.ssl.*`, `java.security.*`, `java.security.KeyStore`, and `java.net.http.*`. In real tests, load trust stores and key stores from test-dedicated fixtures, manage passwords safely, and close streams after reading.

Java `HttpClient` performs hostname verification by default. Keep that behavior intact; never configure a trust-all trust manager, never disable endpoint identification, and never use a hostname verifier that always returns `true`. A test checking wrong hostnames must generate a certificate with a mismatched SAN, use a URL with the corresponding hostname, and verify the handshake fails.

### Example Test for an Untrusted Certificate

~~~java
@Test
void rejectsServerCertificateSignedByUnknownCa() throws Exception {
    SSLContext context = createSslContext(
            trustStoreContainingOnlyExpectedTestCa(),
            null,
            null
    );
    HttpClient client = httpsClient(context);
    HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://localhost:8443/health"))
            .GET()
            .build();

    IOException error = assertThrows(
            IOException.class,
            () -> client.send(
                    request,
                    HttpResponse.BodyHandlers.discarding()
            )
    );

    assertTrue(hasCause(error, SSLHandshakeException.class));
}
~~~

`trustStoreContainingOnlyExpectedTestCa()` is a fixture containing only the CA permitted by the test. In this case, the server must present a certificate signed by a different CA. The `hasCause` helper walks the cause chain because the JDK may wrap handshake errors inside `IOException`. Wrong-hostname and expired-certificate tests should be written similarly with matching fixtures.

TLS errors occur before an HTTP request is processed. Therefore, negative TLS tests should assert connection/handshake errors rather than expecting HTTP `401` or `403` from the application.

## 4. Testing TLS Versions and Cipher Configuration

Deployment policies should prefer TLS 1.3 and allow TLS 1.2 only with secure cipher suites when compatibility is still required. TLS 1.0 and TLS 1.1 are deprecated and must not be accepted. Inspect the actual runtime configuration of the server and critical clients rather than relying solely on configuration files.

With Java `HttpClient`, you can restrict the client's protocols in a test:

~~~java
static HttpClient clientWithProtocols(
        SSLContext context,
        String... protocols
) {
    SSLParameters parameters = new SSLParameters();
    parameters.setProtocols(protocols);

    return HttpClient.newBuilder()
            .sslContext(context)
            .sslParameters(parameters)
            .build();
}
~~~

After a successful HTTPS request, inspect the negotiated protocol:

~~~java
HttpResponse<Void> response = client.send(
        request,
        HttpResponse.BodyHandlers.discarding()
);

String negotiatedProtocol = response.sslSession()
        .orElseThrow()
        .getProtocol();

assertTrue(
        negotiatedProtocol.equals("TLSv1.3")
        || negotiatedProtocol.equals("TLSv1.2")
);
~~~

The test above verifies that the connection negotiated one of the permitted versions. To test that the server rejects legacy protocols, use a test client configured to support only that legacy protocol and confirm the handshake fails. However, some JDKs disable legacy protocols at runtime before sending requests; in that case, note the test client limitation and verify the server policy using a suitable TLS test client in the integration environment.

Avoid hardcoding a single cipher list across all JDKs and TLS versions. Valid cipher lists depend on the runtime, provider, TLS version, and deployment policy. Verify the deployed configuration, remove weak ciphers per the active security baseline, and test handshakes with permitted ciphers.

## 5. Testing Mutual TLS (mTLS)

In mTLS, the client presents its certificate during the TLS handshake, and the server verifies the chain, expiration, EKU, revocation policy, and identity per configuration. mTLS is commonly used for service-to-service communication or client authentication at the OAuth Token Endpoint.

Three minimum scenarios:

1. Client presents a valid certificate signed by a trusted CA: handshake succeeds.
2. Client sends no certificate when the server requires mTLS: handshake is rejected.
3. Client sends an untrusted, expired, or wrong-EKU certificate: handshake is rejected.

For test servers requiring client certificates, the equivalent of `need client authentication` must be enabled on the TLS listener. Depending on the server framework, the setting may be named `needClientAuth` or `client-auth=need`. Verify the exact listener/port being protected, because a server can accidentally enable mTLS on one connector while serving sensitive endpoints on another.

mTLS tests must cover both valid requests and missing-client-cert cases:

| Client Certificate | TLS Handshake | Application-Layer Outcome |
| --- | --- | --- |
| Trusted, valid certificate | Succeeds | Proceeds to token verification and authorization |
| No certificate sent, server requires mTLS | Fails | No HTTP response from application |
| Certificate signed by unknown CA | Fails | No HTTP response from application |
| Expired certificate | Fails | No HTTP response from application |
| Valid certificate, but client lacks business permissions | Succeeds | Rejected per authorization policy |

**mTLS authenticates the client at the connection layer; it does not automatically grant all business permissions.** A service with a valid certificate must still be authorized to call the corresponding API, tenant, and action.

## 6. Testing OAuth 2.0 with Certificate-Bound Access Tokens

RFC 8705 describes OAuth 2.0 Mutual-TLS Client Authentication and certificate-bound access tokens. For certificate-bound access tokens, the Authorization Server puts the client certificate's thumbprint in the `cnf.x5t#S256` claim. The Resource Server must verify that the client certificate actually used on the corresponding TLS connection matches that thumbprint.

This is a critical distinction:

- **mTLS alone:** the connection is authenticated with a client certificate; the access token can still act as a regular bearer token if unbound.
- **Certificate-bound access token:** the token is also bound to a specific certificate. An attacker who steals the token without possessing the corresponding private key cannot use it successfully over another connection.

Test matrix:

| Access Token | Connection Client Certificate | Expected Result |
| --- | --- | --- |
| Token bound to cert A | Valid cert A | Proceeds to scope/authorization checks |
| Token bound to cert A | Valid cert B with different thumbprint | Token rejected |
| Token bound to cert A | No client certificate | Handshake rejected if listener requires mTLS; otherwise token binding must still fail |
| Unbound token | Valid cert A | Standard bearer token policy applies |
| Token bound to cert A | Expired/untrusted cert A | TLS handshake fails |

Do not compare only the certificate subject or serial number; compute the thumbprint using the algorithm and encoding specified in RFC 8705. The check must bind to the verified certificate from the exact TLS connection handling the request.

If TLS terminates at a reverse proxy or load balancer, the Resource Server may not see the TLS client certificate directly. In that case, design a trusted mechanism to forward certificate identity from proxy to application: the proxy must strip any client-supplied headers that could spoof certificate info, only the authorized proxy may attach verified metadata, and the proxy → application hop must also be protected. Integration tests must send forged client headers to prove the application does not trust them.

## 7. Integrating TLS with the Token Endpoint and Resource Server

An end-to-end test should verify the client can fetch a token over HTTPS and use the access token against an HTTPS API:

~~~mermaid
sequenceDiagram
    participant Client
    participant AS as Authorization Server
    participant API as Resource Server
    Client->>AS: HTTPS /oauth/token
    AS-->>Client: access_token + expires_in
    Client->>API: HTTPS + Authorization: Bearer
    API->>API: TLS protects channel; verify token and permissions
    API-->>Client: 200 or authorization error
~~~

Scenarios to test:

- The Token Endpoint serves only over HTTPS in production-like environments; plaintext requests are not handled as normal token issuance flows.
- The client verifies the Authorization Server's CA and hostname before sending client secrets, authorization codes, or refresh tokens.
- The Resource Server accepts access tokens only over TLS connections per deployment policy.
- The Resource Server calls introspection/JWKS/metadata over trusted endpoints and verifies peer TLS.
- Redirects, proxies, or gateways do not leak Authorization headers, token bodies, client secrets, or authorization codes to other origins.
- When a server certificate expires or a CA is removed from the trust store, requests fail at the TLS layer and no tokens are issued or returned.

Do not rely on HTTP-to-HTTPS redirects to protect credentials. A client may already have sent sensitive data over HTTP before receiving the redirect; some clients also handle redirects by dropping or forwarding headers unexpectedly. Configure sensitive endpoints to accept HTTPS only and explicitly test plaintext behavior.

## 8. Distinguishing TLS Errors, Token Errors, and Permission Errors

Three error layers behave differently:

| Layer | Examples | Typical Observed Result |
| --- | --- | --- |
| TLS transport | Untrusted CA, wrong SAN, expired cert, missing mTLS client cert | Handshake/connect failure; no HTTP status |
| Token authentication | Valid TLS connection, but access token has bad signature, wrong issuer, wrong audience, expired, or revoked | HTTP `401 Unauthorized` with appropriate Bearer challenge |
| Authorization | Valid token, but missing scope, role, or resource permission | HTTP `403 Forbidden`; possibly with `insufficient_scope` |

A good integration test proves these layers are independent. For example:

1. Use an untrusted CA to prove the TLS client rejects before any request reaches the API.
2. Use valid TLS with a fake bearer token to prove the API returns `401`.
3. Use valid TLS and a valid access token lacking scope to prove the API returns `403`.
4. Use valid TLS and a token with sufficient scope to prove the endpoint succeeds.

Do not collapse every error into `401`. If the handshake fails, the application never received an HTTP request; if TLS succeeds yet the token is invalid, that is a token authentication failure.

## 9. Testing Certificate Rotation and Revocation

Certificates have a lifecycle: issuance, deployment, renewal, rotation, revocation, and trust anchor removal. Integration tests should test transitions rather than checking only a static certificate:

- **Normal renewal:** a new certificate from the same trusted CA can be deployed before the old certificate expires.
- **CA migration:** the trust store holds both the old CA and new CA during overlap; the server switches to the new certificate; clients still connect. Only after all peers migrate is the old CA removed.
- **Revoked certificate:** test behavior per CRL/OCSP policy or platform revocation mechanism. Do not assume every TLS stack automatically checks revocation unless that configuration is enabled and verified.
- **Trust store reload:** CA updates take effect in running processes per the actual deployment mechanism; do not assume modifying a trust store file updates existing connection pools automatically.
- **Connection pooling:** verify old TLS connections are closed/refreshed in time so new certificates and policies take effect.

With certificate-bound access tokens, certificate rotation can cause old tokens to no longer match the thumbprint. Clients must request new tokens bound to the new certificate per Authorization Server policy; tests should not expect old tokens to transfer automatically to the new certificate.

## 10. Test Suite Design and Fixture Management

Split suites by goal to isolate failure causes quickly:

| Group | Scope | Examples |
| --- | --- | --- |
| Server TLS tests | CA, chain, SAN, expiry, protocol, cipher | Trusted CA succeeds, wrong hostname, expired cert |
| mTLS tests | Client certificates and mutual authentication requirement | Valid cert, missing cert, unknown CA, expired cert |
| OAuth transport tests | HTTPS Token Endpoint, Resource Server, introspection | No secrets/tokens sent over HTTP |
| Token binding tests | RFC 8705 certificate-bound tokens | Matching thumbprint cert and mismatched thumbprint cert |
| Authorization tests | Scope/role after TLS and token validation | 401 invalid token, 403 insufficient permissions |
| Rotation tests | Replacing certs, CAs, and trust stores | CA overlap, cert switch, revocation |

Name fixtures by purpose, such as `server-valid-localhost.p12`, `server-wrong-san.p12`, `client-valid.p12`, and `client-untrusted.p12`. Do not store passwords in the repository if fixtures can be generated dynamically; if pre-generated fixtures are unavoidable, use test-only passwords with zero value outside the test environment.

Principles:

- Never use a trust-all TrustManager or disable hostname verification "just to make tests pass."
- Never use production certificates or share private keys across environments.
- Never log PEM private keys, passwords, access tokens, or refresh tokens.
- Check test clocks when creating certificates and tokens to avoid time-related failures.
- Use random or test-allocated ports to avoid collisions.
- Call only local/test endpoints; never let tests accidentally connect to production issuers or APIs.
- If testing CRL/OCSP, run a test responder or supported-layer mock; document which policy the test verifies.

## 11. TLS Testing Checklist for Token Security

- [ ] Clients verify certificate chains and hostnames of the Authorization Server.
- [ ] Clients verify certificate chains and hostnames of the Resource Server.
- [ ] Untrusted certificates, wrong SANs, and expired certificates cause handshakes to fail.
- [ ] Servers send all required intermediate certificates per configuration.
- [ ] Negotiated TLS versions stay within permitted policy.
- [ ] Weak protocols/ciphers are rejected per the active baseline.
- [ ] mTLS requires client certificates on the right listener and endpoints.
- [ ] Client certificates with wrong CA, expiration, or wrong EKU are rejected.
- [ ] Services with valid certificates must still pass authorization.
- [ ] Certificate-bound access tokens work only with certificates having matching thumbprints.
- [ ] Client-supplied certificate headers cannot spoof metadata from a reverse proxy.
- [ ] Token Endpoint, introspection, and APIs do not leak credentials over HTTP or redirects.
- [ ] TLS failures are distinguished from HTTP 401 and 403.
- [ ] Rotation, CA overlap, revocation, and trust store reload are tested using realistic mechanisms.
- [ ] Test fixtures contain only test-environment-dedicated data and private keys.

## 12. Comprehensive Scenario

A system has `auth.example.test` issuing access tokens and `orders.example.test` serving APIs. The API requires mTLS. A client fetches an access token over HTTPS, then calls `GET /api/orders` using client certificate A. The token contains `cnf.x5t#S256` matching certificate A's thumbprint.

Test sequentially:

1. Authorization Server CA and SAN are valid: client obtains the token.
2. Replace Authorization Server certificate with one signed by an unknown CA: client does not send the token request and the handshake fails.
3. Call the API with trusted certificate A: TLS succeeds, token binding matches, and API proceeds to check scope.
4. Keep the same access token but use certificate B: TLS may succeed because B is also trusted, yet the Resource Server rejects the token due to thumbprint mismatch.
5. Call the API with certificate A but missing scope: TLS and token binding succeed; API returns `403`.
6. Omit the client certificate: the mTLS-enforcing listener rejects right at the TLS handshake.

**Conclusion to prove through tests:** TLS authenticates peers and protects the channel; mTLS additionally authenticates the client; certificate-bound tokens tie bearer credentials to the certificate's key; the Resource Server must still validate tokens and permissions. Each layer has distinct success and failure conditions.

## 13. Reference Standards

- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS 1.3 protocol and handshake process.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325.html): secure TLS/DTLS configuration recommendations.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS for OAuth client authentication and certificate-bound access tokens.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer access token usage and transport protection requirements.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): checking token status via the introspection endpoint.
