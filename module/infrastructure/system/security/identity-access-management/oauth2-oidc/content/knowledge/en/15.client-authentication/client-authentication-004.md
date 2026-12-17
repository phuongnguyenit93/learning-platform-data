# mTLS client authentication when supported

Mutual TLS (mTLS) enables both ends of a TLS connection to verify each other's certificates. In OAuth 2.0, the Authorization Server can use the client-side TLS certificate to authenticate a confidential client at the token endpoint or other supported endpoints. This approach is commonly called **mTLS client authentication**. The client proves possession of the private key corresponding to its certificate during the TLS handshake, rather than merely sending a `client_secret` in an HTTP request.

mTLS can only be used when the Authorization Server publishes and supports this method, the client has registered the appropriate certificate/certificate identifier, and the TLS infrastructure forwards client identity reliably. Distinguish mTLS client authentication from **certificate-bound access tokens**: authenticating the client at the token endpoint does not automatically bind the access token to the certificate. To protect API calls with proof-of-possession, the Authorization Server must issue a certificate-bound token and the Resource Server must verify that binding according to RFC 8705.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module distinguishes OAuth 2.0 used for authorization from OpenID Connect used for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## 1. What problem does mTLS client authentication solve?

In OAuth 2.0, a confidential client needs to prove its identity when calling the token endpoint. Common methods include `client_secret_basic`, `client_secret_post`, `private_key_jwt`, and mTLS client authentication. With mTLS, the client presents a certificate during the TLS handshake and proves possession of the corresponding private key. The Authorization Server verifies the certificate and matches the certificate identity against the client registration.

General workflow:

1. The organization registers the client and configures an mTLS method supported by the Authorization Server.
2. The client is issued a client certificate and private key, or manages its own key pair/certificate under a registered self-signed model.
3. The client opens an HTTPS connection to the mTLS endpoint of the Authorization Server.
4. During the TLS handshake, the server requests a client certificate; the client sends its configured certificate chain or certificate and proves private key possession.
5. The Authorization Server validates the trust chain, validity period, intended key usage, revocation status, and maps the certificate to the registered client.
6. If authentication succeeds, the client proceeds to send OAuth requests, such as exchanging an authorization code or refreshing a token.
7. The Authorization Server processes the grant and returns a token response according to granted permissions.

```mermaid
sequenceDiagram
    participant C as OAuth confidential client
    participant AS as Authorization Server
    participant CA as PKI / Certificate Authority
    C->>CA: Enroll and receive client certificate
    CA-->>C: Certificate + chain
    C->>AS: HTTPS connection to mTLS endpoint
    AS-->>C: TLS CertificateRequest
    C->>AS: Client certificate + proof of private key
    AS->>AS: Verify chain, validity, purpose, revocation, and client mapping
    AS-->>C: TLS handshake succeeds
    C->>AS: Token request (grant_type, code, redirect_uri, ...)
    AS->>AS: Authenticate OAuth client and validate grant
    AS-->>C: Token response or error
```

mTLS authenticates the endpoint of the TLS connection. It does not replace checking the authorization code, PKCE, redirect URI, `state`, scope, audience, or grant conditions. These are distinct layers of protection.

## 2. Two mTLS client authentication methods in RFC 8705

RFC 8705 defines two client authentication methods based on TLS certificates:

| Method | Certificate model | How the Authorization Server trusts the client |
|---|---|---|
| `tls_client_auth` | Certificate issued by a CA in a PKI trusted by the Authorization Server. | Verifies the certificate chain up to a trust anchor and matches registered certificate attributes to the client. |
| `self_signed_tls_client_auth` | Client uses a self-signed certificate. | Matches the public key/certificate against a registered key, typically via the client's `jwks` or `jwks_uri`. |

Both methods require the client to prove possession of the private key during the TLS handshake. The difference lies in how trust in the certificate is established:

- With `tls_client_auth`, trust originates from the PKI and CAs configured as trusted on the Authorization Server.
- With `self_signed_tls_client_auth`, trust originates from the public key registered by the client with the Authorization Server; a self-signed certificate is not trusted merely because its self-signature is valid.

Do not automatically fall back from one method to another when authentication fails. The client registration must declare a specific method, and the Authorization Server must enforce that exact method.

## 3. Client registration and certificate mapping

The Authorization Server needs to know which certificate belongs to which client. RFC 8705 describes metadata for registering certificate-identifying attributes for `tls_client_auth`, including subject DN or corresponding Subject Alternative Name (SAN) attributes. Depending on the profile and product, mapping may rely on:

- Subject Distinguished Name (DN), such as `CN=payments-client,OU=Platform,O=Example Corp,C=VN`.
- SAN DNS name.
- SAN URI.
- SAN IP address or email, if permitted by the method and deployment policy.

Conceptual metadata example:

```json
{
  "client_id": "payments-service",
  "token_endpoint_auth_method": "tls_client_auth",
  "tls_client_auth_san_dns": "payments-client.example.test"
}
```

This example only illustrates the registration concept. Exact field names must follow RFC 8705 and the capabilities of the Authorization Server; do not invent custom metadata fields and assume every provider supports them. When using `self_signed_tls_client_auth`, the client registers the corresponding public key using `jwks` or `jwks_uri` via supported dynamic/static client registration.

### Mapping rules

- Client ID is the application's OAuth identifier; the certificate is the authentication proof bound to that client.
- Only accept certificates matching the metadata registered for that exact client.
- Do not map solely by Common Name if the profile requires SAN or if name collisions are possible.
- Do not accept a certificate that is PKI-valid but not bound to the current client.
- If a client has multiple certificates during a rotation period, only accept certificates that are registered and within their validity period.

## 4. How should the Authorization Server verify the certificate?

A successful TLS handshake alone is not enough to deem an OAuth client valid. The Authorization Server needs to verify both the certificate and the binding between the certificate and the client registration.

Checks typically include:

1. **Certificate chain:** the certificate is signed by a configured trusted CA/trust anchor; the chain is complete and properly ordered.
2. **Validity period:** `notBefore` and `notAfter` are valid for the current time, accounting for clock skew per policy.
3. **Key usage and EKU:** the certificate is permitted for client authentication under the PKI profile, usually requiring an appropriate Extended Key Usage such as `clientAuth`.
4. **Certificate status:** revocation checks via CRL, OCSP, or the PKI mechanism chosen by the organization; do not assume an unexpired certificate has not been revoked.
5. **Subject/SAN mapping:** certificate attributes must match the metadata registered for the exact `client_id`.
6. **Algorithm policy:** signature algorithm, key type, and key length must fall within permitted policy.
7. **Private-key possession:** the TLS handshake must prove the client holds the private key; simply sending a certificate file is insufficient.
8. **Client binding:** the OAuth request must be processed in the context of the authenticated client; do not let a client ID in the body override the identity derived from the certificate.

If any mandatory check fails, the Authorization Server must reject client authentication and issue no tokens. Error responses should not expose trust store details, internal CA names, or sensitive key information.

## 5. Configuring the token endpoint and other endpoints

mTLS client authentication is typically used at the token endpoint. Depending on the Authorization Server, it may also be supported at the introspection endpoint, revocation endpoint, or other OAuth endpoints requiring client authentication.

The client must identify exactly which endpoints require mTLS and use the exact hostname/port published by the provider. Some platforms provide a dedicated hostname for mTLS, while others use the same endpoint with different TLS policies. Do not assume that every endpoint on the same domain requires or accepts a client certificate.

Example token request after the mTLS handshake succeeds:

```http
POST /token HTTP/1.1
Host: mtls.login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=payments.read
```

In this example, the client authentication proof resides in the TLS handshake; the request body does not need to send `client_secret`. The Authorization Server still checks the grant, client registration, scope, and token issuance policy. If the client uses the Authorization Code Grant, the request also contains `code`, `redirect_uri`, and other required parameters; PKCE is still verified per transaction.

## 6. mTLS client authentication does not mean certificate-bound access token

This is the most important distinction when designing:

- **mTLS client authentication:** the certificate authenticates the client when the client connects to the Authorization Server, for example at the token endpoint.
- **Certificate-bound access token:** the access token is bound to the client certificate; when calling the Resource Server, the client must prove possession of the private key corresponding to that certificate.

A client may use mTLS to authenticate when obtaining an access token while the Authorization Server still issues a standard bearer token. If the token is a bearer token, any party holding the token can attempt to use it within its validity window, barring other system controls. Obtaining a token over mTLS does not automatically turn it into a proof-of-possession token.

When the Authorization Server supports certificate-bound access tokens under RFC 8705, it embeds certificate-binding information into the token, typically via the `cnf` claim with the certificate thumbprint `x5t#S256`. The Resource Server must:

1. Verify the access token by issuer, signature or introspection, audience/resource, expiration, and permissions.
2. Read the confirmation claim `cnf` according to the supported profile.
3. Obtain the client certificate used in the TLS connection of the API request.
4. Compute the SHA-256 thumbprint in the specified format and match it against `cnf.x5t#S256`.
5. Reject the request if the certificate does not match or lacks valid TLS client certificate proof.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: mTLS token request (client certificate)
    AS->>AS: Authenticate client via certificate
    AS-->>C: Access token with cnf.x5t#S256
    C->>RS: API request over mTLS + access token
    RS->>RS: Verify access token and audience
    RS->>RS: Compute TLS certificate thumbprint
    RS->>RS: Match cnf.x5t#S256
    alt Certificate matches
        RS-->>C: Proceed to scope/permission checks
    else Mismatch or missing certificate
        RS-->>C: Reject request
    end
```

Certificate-bound tokens reduce the risk of a token being replayed from another machine that only possesses the token string. However, if an attacker steals both the token and access to the private key/certificate, or compromises the client itself, risk remains.

## 7. mTLS at the Resource Server and TLS termination

To verify a certificate-bound access token, the Resource Server needs to know which client certificate actually participated in the TLS handshake. If TLS terminates at a CDN, load balancer, or reverse proxy, the backend application may not directly observe the client certificate.

Risks to handle:

- A proxy may drop the client certificate or fail to pass required information to the Resource Server.
- A header such as `X-Client-Cert` can be spoofed by an external client if the proxy does not strip incoming headers and overwrite them with trusted values.
- The proxy-to-resource-server channel might be unprotected or fail to authenticate the proxy.
- A proxy might verify a client certificate but map the wrong certificate to a downstream request.

If TLS termination sits at a proxy, design an explicit trust boundary:

1. The proxy is the only component allowed to verify client certificates at the edge.
2. The proxy strips any certificate headers sent directly by the client.
3. The proxy inserts certificate metadata only after verifying the TLS handshake.
4. The proxy-to-backend connection is protected with internal TLS/mTLS, and the backend trusts only authenticated proxies.
5. The backend verifies that certificate metadata is bound to the exact request and cannot be replayed or tampered with in transit.
6. If the trust chain cannot be guaranteed, the Resource Server must not treat a certificate header as proof of possession.

Whenever possible, verify certificate-bound tokens at the component that actually terminates TLS, or design end-to-end mTLS to the Resource Server. Never assume an ordinary header is equivalent to a TLS-verified client certificate.

## 8. Client certificate lifecycle

Client certificates have their own lifecycle and operational risks. An expired certificate, a revoked certificate, or a leaked private key can prevent a client from authenticating or allow an attacker to impersonate the client.

### Provisioning

- Verify the client owner and intended certificate usage.
- Use an organization-approved CA and PKI profile.
- Set subject/SAN attributes that map unambiguously to the client registration.
- Limit validity lifetime per policy; do not issue excessively long-lived certificates merely to reduce operational work.
- Store private keys in an HSM, KMS, or appropriate secret vault when feasible; restrict read and export permissions.

### Rotation

1. Issue a new certificate before the current certificate expires.
2. Register the new certificate with the Authorization Server and update any required mappings.
3. Allow a controlled overlap window if the system supports multiple certificates.
4. Deploy clients with the new certificate and verify token endpoint functionality.
5. Remove the old certificate from the registration after confirming no valid clients still use it.
6. Monitor authentication logs to detect clients still presenting the old certificate.

### Revocation and key compromise handling

When a private key is suspected of compromise:

- Revoke the certificate via the CA/PKI and update revocation status per policy.
- Remove the certificate/key from the client registration or disable the client if necessary.
- Rotate the key and issue a new certificate after remediating the root cause.
- Evaluate tokens/grants issued during the exposure window; revoke related refresh tokens or grants where possible.
- Inspect anomalous requests at the token, introspection, revocation, and Resource Server endpoints.
- Do not merely delete the certificate file on the client machine and consider the incident resolved; trust must be invalidated on the Authorization Server and related components.

## 9. Storing and protecting private keys

Public certificates can be distributed, but private keys must be protected as high-value credentials.

- Do not commit private keys into source control, container images, packages, or public configuration files.
- Restrict access by workload identity under the principle of least privilege.
- Prefer an HSM/KMS or hardware-backed signing/handshake mechanism when supported by the environment.
- Maintain proper backup/restore procedures without creating sprawling copies of keys.
- Monitor key usage, permission changes, exports, and authentication failures.
- Separate certificates/keys across production, staging, development, and different clients.
- Do not share a single private key across multiple clients without an explicit, approved design.

## 10. When should mTLS client authentication be used?

mTLS is appropriate when an organization can operate PKI and needs certificate-based client authentication, for example:

- Internal or B2B services with stable workload identities.
- Financial, payment, or partner integrations requiring strong machine authentication.
- Confidential clients with solid certificate and private key management infrastructure.
- Architectures needing to bind access tokens to client certificates to mitigate token replay from other environments.

mTLS carries significant operational overhead: CA provisioning, renewal, revocation, trust anchor distribution, TLS termination handling, supporting multiple endpoints, and debugging certificate errors. If an organization cannot manage PKI securely, enabling mTLS without controlling the certificate lifecycle can create new points of failure. Compare it against other methods such as `private_key_jwt` based on threat model, platform capability, and organizational policy.

## 11. Comparing mTLS with other client authentication methods

| Method | Client proof | Advantages | Risks/operations |
|---|---|---|---|
| `client_secret_basic` | Shared secret in HTTP Basic Authorization | Simple, widely supported | Secret can leak via config/logs; requires rotation and secret storage. |
| `private_key_jwt` | JWT client assertion signed by private key | Does not send shared secret; can use centrally managed signing keys | Requires managing keys, `aud`, `exp`, `jti`, assertion replay, and JWKS. |
| `tls_client_auth` | PKI certificate and private key in TLS handshake | PKI-based, connection-layer authentication | Requires operating CA, certificate mapping, revocation, and TLS termination. |
| `self_signed_tls_client_auth` | Registered self-signed certificate and private key | No public CA required; client manages private key | Requires precise key/certificate registration and rotation management. |

No single method automatically fits every client. Choose based on key protection capabilities, PKI infrastructure, deployment model, interoperability requirements, and API risk level.

## 12. Common pitfalls

- **Assuming mTLS is enabled by default:** check Authorization Server metadata and client/endpoint configuration.
- **Confusing mTLS client authentication with certificate-bound tokens:** tokens are certificate-bound only when issued by the Authorization Server per profile and verified by the Resource Server via `cnf`.
- **Trusting any certificate with a valid chain:** you must still map the certificate to the right `client_id` and check purpose, validity, and revocation.
- **Checking only Common Name:** CNs can collide or fail profile requirements; use subject/SAN mapping per RFC and registration.
- **Trusting certificate headers from the internet:** clients can forge headers; proxies must strip incoming headers and insert data only after verification.
- **Ignoring TLS termination:** backends may lack reliable client certificate proof if proxies do not forward it over a protected channel.
- **Sharing private keys across environments:** a key leak in staging can impact production.
- **Lacking a rotation process:** expired certificates cause outages or force keeping old certificates too long.
- **Failing to revoke on key compromise:** attackers can keep authenticating until trust is invalidated.
- **Assuming mTLS replaces PKCE/state/redirect URI validation:** these mechanisms protect different parts of the authorization flow.

## 13. Test matrix

| Test case | Expected result |
|---|---|
| Client with valid, registered PKI certificate | TLS handshake and client authentication succeed. |
| Certificate issued by an untrusted CA | Reject handshake or client authentication. |
| Expired certificate | Reject. |
| Revoked certificate | Reject per revocation-checking policy. |
| Valid certificate whose subject/SAN does not match client | Reject client authentication. |
| Unregistered self-signed certificate | Reject `self_signed_tls_client_auth`. |
| Private key does not match certificate | TLS proof-of-possession fails. |
| Client sends `client_id` differing from certificate mapping | Reject; do not allow body/header to override client identity. |
| New certificate registered during rotation window | Only authorized certificates can authenticate. |
| Old certificate removed from registration | Reject old certificate. |
| Forged certificate header sent directly to backend | Backend does not trust client-supplied headers. |
| Certificate-bound token with matching certificate | Resource Server verifies `cnf.x5t#S256` and proceeds to permission checks. |
| Certificate-bound token with different certificate | Resource Server rejects request. |
| Bearer token obtained via mTLS without `cnf` | Do not treat token as certificate-bound; process per bearer token profile. |

## 14. Takeaways

mTLS client authentication uses TLS certificates and proof of private key possession to authenticate confidential clients with the Authorization Server when supported and registered. RFC 8705 defines `tls_client_auth` based on PKI and `self_signed_tls_client_auth` based on registered self-signed certificates. The Authorization Server must verify the chain, validity period, purpose, revocation status, subject/SAN, and mapping to the exact client. mTLS client authentication does not automatically bind access tokens to certificates; certificate-bound access tokens require the `cnf` claim, and the Resource Server must match the TLS certificate thumbprint. Protect private keys, manage provisioning/rotation/revocation, and design clear trust boundaries when TLS terminates at a proxy. mTLS complements PKCE, redirect URI validation, scopes, and token validation rather than replacing them.

## Reference standards

- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, client authentication and token endpoint.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- RFC 5280 — *Internet X.509 Public Key Infrastructure Certificate and CRL Profile*.
- RFC 8446 — *The Transport Layer Security (TLS) Protocol Version 1.3*.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
