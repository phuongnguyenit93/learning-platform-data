# Sender-Constrained Tokens and the Meaning of Proof of Possession

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Replay Prevention  
> **Scope:** Sender-constrained token and proof-of-possession mechanisms in OAuth/JWT at the protocol and architectural level; independent of Java, Spring, or any specific framework.

With a **bearer token**, any party holding the token can attempt to use it. If an access token is copied from logs, browser storage, a device, or an intermediary service, an attacker can replay the token while it remains valid. A valid JWT signature only proves the token was issued by an issuer possessing the corresponding key; it does not prove the current request comes from the exact client that was issued the token.

**Sender-constrained tokens** reduce this risk by binding the token to a client key or certificate. When using the token, the client must prove possession of the corresponding key. The recipient verifies both the token and that proof. Thus, stealing the access token string alone is typically insufficient to use the token from another device.

Two prominent OAuth mechanisms:

- **DPoP (RFC 9449):** the client signs a proof JWT for each HTTP request using the client's private key. The resource server checks the proof, request method/URI, access token, and the key bound to the token.
- **mTLS certificate-bound access token (RFC 8705):** the authorization server binds the token to a client certificate; the resource server checks that the certificate presented on the TLS connection has a thumbprint matching the token.

Proof of possession does not replace TLS, access token signature verification, audience checks, or authorization. It adds proof that the request sender possesses the key/certificate to which the token was bound.

## 1. Bearer Tokens and the Limits of Mere Token Possession

### 1.1. Bearer Tokens

In the bearer model, an access token is a "whoever holds the token can use the token" credential, provided the token remains valid and the request satisfies other policies.

Example:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
~~~

The resource server validates the token's signature or status, issuer, audience, expiration, scopes, and resource permissions. If an attacker obtains the token, they can send a similar request from another device or network.

### 1.2. Copied Tokens Can Be Replayed

Tokens can leak through:

- XSS or browser storage readable by JavaScript.
- Logs, tracing, analytics, URLs, or error reports.
- Endpoints controlled by malware.
- A compromised intermediary service or proxy.
- Backups, snapshots, or data stores holding tokens.
- Users accidentally sharing tokens.

If the token is purely a bearer credential, the resource server has no cryptographic evidence showing that the request came from the original device/client.

### 1.3. What Do Sender-Constrained Tokens Change?

With sender-constrained tokens, the issuer binds the token to the client's public key or certificate. The client must prove possession of the corresponding private key when calling an API.

~~~mermaid
flowchart LR
    A[Authorization Server] -->|Access token bound to key identity| C[Client holding private key]
    C -->|Token + proof of possession| R[Resource Server]
    X[Attacker with copied token only] -->|Lacks private key| R
    R --> D{Both token and proof valid?}
    D -->|Yes| E[Proceed to authorization checks]
    D -->|No| F[Reject]
~~~

An attacker holding only a copy of the token cannot generate a new proof without the private key. However, if the attacker obtains both the token and the private key, controls the client, or can invoke the signing operation as an oracle, this mechanism no longer protects under its original assumptions.

## 2. The Proof of Possession Concept and the cnf Claim

### 2.1. What Is Proof of Possession?

Proof of possession (PoP) is cryptographic evidence demonstrating that the request sender possesses or controls the key attached to a credential. The proof must bind to the exact token or request per the protocol.

A PoP mechanism typically includes:

1. **Key binding:** the issuer binds the token to a public key or certificate identity.
2. **Proof creation:** the client uses the corresponding private key to create a proof.
3. **Request binding:** the proof binds to the request or token usage context.
4. **Proof validation:** the resource server verifies the signature/proof and matches it against the token.
5. **Replay protection:** old proofs cannot be reused outside policy.

PoP proves control of a key; it does not automatically prove user presence, transaction consent, or resource authorization.

### 2.2. The cnf Claim

The **cnf** (confirmation) claim is defined in RFC 7800 to represent the key/proof information to which a token is bound. In common OAuth profiles:

- DPoP uses **cnf.jkt** to hold the JWK thumbprint of the client's public key.
- mTLS certificate-bound tokens use **cnf.x5t#S256** to hold the SHA-256 thumbprint of the client certificate.

Illustrative DPoP-bound JWT access token payload:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com",
  "exp": 1794800600,
  "cnf": {
    "jkt": "base64url-jwk-thumbprint"
  }
}
~~~

Illustrative mTLS-bound JWT access token payload:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "service-17",
  "aud": "https://api.example.com",
  "exp": 1794800600,
  "cnf": {
    "x5t#S256": "base64url-certificate-thumbprint"
  }
}
~~~

These are illustrative payloads, not signed tokens. **cnf** must reside inside content protected by the issuer or be returned via trusted introspection. The resource server must never trust a **cnf** self-submitted by the caller outside the token.

### 2.3. Token Signature and PoP Proof Perform Two Different Tasks

| Check | Question Answered |
|---|---|
| JWT access token signature | Did the issuer produce this token content and is it unmodified? |
| Claims **iss**, **aud**, **exp**, type | Is the token trusted, intended for this API, and still valid? |
| **cnf** | Which key/certificate identity is the token bound to? |
| DPoP proof or mTLS certificate | Does the current client prove control over that key/certificate? |
| Scope and resource authorization | Is the client/subject allowed to perform this operation? |

If the access token is a JWT, the resource server usually verifies the JWT signature and PoP separately. If the access token is opaque, the resource server can obtain **cnf** details from a validated introspection response. The combination must be defined in the contract.

## 3. DPoP: Application-Layer Proof Mechanism

### 3.1. How Does DPoP Work?

DPoP enables an OAuth client to generate a key pair and sign a proof JWT for each request. The public key is placed in the proof's protected header; the private key stays with the client.

High-level flow:

1. Client creates or selects a DPoP key pair.
2. Client sends a proof to the authorization server when requesting a token.
3. Authorization server verifies the proof and binds the token to the public key's thumbprint.
4. Client sends the access token along with a new proof to the resource server.
5. Resource server verifies the token, proof, request binding, and key binding.

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Create/hold DPoP key pair
    C->>AS: Token request + DPoP proof
    AS->>AS: Verify proof and compute JWK thumbprint
    AS-->>C: Access token + token_type DPoP + cnf.jkt
    C->>C: Create new proof for HTTP request
    C->>RS: Authorization: DPoP token + DPoP header
    RS->>RS: Verify JWT/token, proof, htm, htu, ath, nonce
    RS->>RS: Match proof key against cnf.jkt
    RS-->>C: Response
~~~

DPoP is an application-layer mechanism; requests must still travel over HTTPS. DPoP does not encrypt request contents and does not replace TLS.

### 3.2. DPoP Proof JWT

A DPoP proof is a separate JWT, not an access token. The header typically contains:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "public-coordinate-x",
    "y": "public-coordinate-y"
  }
}
~~~

The header contains the public JWK so the resource server can verify the signature. Never put private key parameters into the proof. The algorithm must be an asymmetric signature algorithm permitted by DPoP; never use **none** or HMAC.

An illustrative proof payload for a request to a resource server:

~~~json
{
  "jti": "proof-unique-id-001",
  "htm": "GET",
  "htu": "https://api.example.com/orders/42",
  "iat": 1794800100,
  "ath": "base64url-sha256-of-access-token",
  "nonce": "server-issued-nonce"
}
~~~

Key fields:

| Claim | Meaning |
|---|---|
| **jti** | Unique identifier of the proof; used to detect replayed proofs |
| **htm** | HTTP method the proof was created for |
| **htu** | Target HTTP URI the proof was created for; per RFC 9449 excludes query and fragment |
| **iat** | Timestamp when the proof was created |
| **ath** | Hash of the access token sent with the request at the resource server |
| **nonce** | Challenge value provided by the server when a nonce policy applies |

**nonce** is not mandatory in every deployment. When the server requires a nonce, the client must create a new proof containing the requested nonce. Examples illustrate structure only; coordinates, thumbprints, and hashes are not real usable data.

### 3.3. Sending a DPoP Request

The client sends the access token using the **DPoP** scheme and the proof in the **DPoP** header:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: DPoP eyJhbGciOi...
DPoP: eyJ0eXAiOiJkcG9wK2p3dCIs...
~~~

The resource server must verify both components. Simply accepting **Authorization: DPoP** without checking the proof, or verifying the proof without matching **cnf.jkt**, defeats the binding.

### 3.4. DPoP Verification Flow at the Resource Server

Conceptual flow:

1. Select the contract and validate the access token: signature or introspection, issuer, audience, token type, lifetime, and permissions.
2. Read **cnf.jkt** from the verified token.
3. Parse the DPoP proof as untrusted data; validate **typ**, algorithm, and public JWK.
4. Verify the proof signature using the public JWK in the header.
5. Compute the JWK thumbprint of the public key per RFC 7638 and match against **cnf.jkt**.
6. Verify **htm** matches the actual HTTP method.
7. Verify **htu** matches the target URI per RFC 9449 rules.
8. At the resource server, verify **ath** matches the hash of the access token sent with the request.
9. Verify **iat** falls within the allowed time window.
10. Verify **jti** has not been used; verify **nonce** if required by contract.
11. Only after all checks pass, proceed to resource authorization.

### 3.5. Binding htu and htm

**htm** prevents a proof generated for one method from being used for another. For example, a proof for GET must not be reused to call DELETE.

**htu** binds the proof to the target URI. When deploying behind a reverse proxy or API gateway, agree on the exact URI the resource server uses for comparison:

- Scheme, host, port, and path must be determined per standard rules.
- Query and fragment are excluded from **htu** per RFC 9449.
- Never trust **Host**, **Forwarded**, or **X-Forwarded-*** from arbitrary clients unless validated and normalized by the proxy.
- The proxy must forward original URI info over a trusted channel; the resource server and proxy must share identical canonicalization rules.

If both sides canonicalize URIs differently, valid requests may be rejected. If canonicalization is too loose, proofs could be used out of context.

### 3.6. Binding ath

When a DPoP proof accompanies an access token to a resource server, the **ath** claim binds the proof to that exact token. The resource server computes SHA-256 over the ASCII representation of the access token, Base64url-encodes it without padding, and matches it against **ath** per RFC 9449.

If an attacker swaps the access token while keeping an old proof, **ath** will not match. **ath** does not replace verifying the access token's signature or active status.

At the token endpoint, the proof proves key possession during the token request; since no access token accompanies that request, there is no access token **ath** to verify. Follow RFC 9449 context rules strictly.

### 3.7. Nonces in DPoP

An authorization server or resource server can require the client to use a server-issued nonce:

- Server returns the nonce in the **DPoP-Nonce** response header per the applicable flow.
- Client generates a fresh proof embedding the nonce in the **nonce** claim.
- Server checks that the nonce is valid, unexpired, and not misused against policy.
- Nonces may rotate per server, client, or session; clients must not assume a single nonce works everywhere.

Nonces give the server freshness control and reduce the chance of pre-computed proofs. They do not eliminate the need to verify **jti**, **iat**, and request binding.

## 4. mTLS Certificate-Bound Access Tokens

### 4.1. What Is mTLS in This Context?

mTLS is TLS in which the client also presents a certificate so the server authenticates the client at the connection layer. In OAuth certificate-bound access tokens, the authorization server ties the access token to the client certificate's thumbprint. The resource server inspects the client certificate on the current connection and compares it with the binding info in the token.

Do not confuse client certificates with server certificates:

- A server certificate lets the client verify the server.
- A client certificate is presented so the server can verify the client.
- A certificate-bound access token binds the token to a specific client certificate.

### 4.2. Token Issuance and Usage Flow

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: TLS handshake + client certificate
    AS->>AS: Validate client certificate
    C->>AS: Token request over mTLS
    AS-->>C: Access token with cnf.x5t#S256
    C->>RS: TLS handshake + same client certificate
    RS->>RS: Validate client certificate
    C->>RS: Request + access token
    RS->>RS: Match cert thumbprint with cnf.x5t#S256
    RS-->>C: Response if token and certificate are valid
~~~

Both the authorization server and resource server must understand the mTLS profile and certificate validation rules. Using plain HTTPS without presenting a client certificate does not satisfy certificate binding.

### 4.3. The cnf.x5t#S256 Claim

The **cnf.x5t#S256** claim holds the Base64url-encoded SHA-256 thumbprint of the client certificate per RFC 8705.

The resource server:

1. Verifies the access token or retrieves metadata via trusted introspection.
2. Reads **cnf.x5t#S256**.
3. Extracts the authenticated client certificate for the current connection.
4. Computes the thumbprint per RFC 8705 rules.
5. Compares it with the value in the token.
6. Rejects if no certificate is present, the certificate is invalid, or the thumbprint does not match.

Do not compare certificate subject names or issuer chains instead of thumbprints when the contract requires certificate binding. Two certificates can share a similar subject while having completely different key pairs.

### 4.4. TLS Termination at a Proxy or Load Balancer

In real architectures, TLS may terminate at a load balancer/API gateway instead of the resource server. In that case, ensure:

- The proxy genuinely requires and verifies the client certificate.
- The proxy transmits certificate/thumbprint metadata over an authenticated, protected internal channel.
- The proxy strips client-supplied headers that could spoof certificate identity.
- The resource server trusts certificate metadata only from configured trusted proxies.
- Direct bypass paths to the backend bypassing mTLS are blocked.
- Clear rules exist when proxies forward across multiple hops.

Never trust a header like **X-Client-Cert** simply because it appears in the request. If external clients can set that header themselves, attackers can spoof identities. Strip incoming headers, regenerate them at the trusted proxy, and protect the proxy-to-backend connection.

## 5. Comparing DPoP and mTLS

| Criterion | DPoP | mTLS Certificate-Bound Token |
|---|---|---|
| Proof | JWT proof signed with client private key | Client certificate in TLS handshake |
| Key identity in token | **cnf.jkt** | **cnf.x5t#S256** |
| Request binding | Method, URI, access-token hash, and proof claims | Certificate used on the TLS connection |
| Implementation layer | Application layer, via DPoP header | TLS and OAuth layers |
| Infrastructure support | Client builds proof, AS/RS verify DPoP | TLS client authentication at AS/RS or trusted proxy |
| Replay control | **jti**, **iat**, nonce, and request binding | TLS channel/certificate binding; still requires token and connection protection per profile |
| Browser compatibility | Deployable, though DPoP key must be protected | Depends on browser client certificate management capabilities |
| Proxy operations | Requires URI canonicalization and preserved proof headers | Requires secure forwarding of certificate identity |
| Key/cert replacement | Generate/bind token to new key | New certificate has different thumbprint; tokens need updated binding |

Both mechanisms require protecting private keys. DPoP does not replace mTLS for channel security; mTLS does not replace JWT, audience, or scope verification. Selection depends on client type, TLS infrastructure, key management capabilities, and compatibility requirements.

## 6. Selecting and Managing Client Keys

### 6.1. Distinguishing Issuer Keys from Client Keys

In a DPoP system:

- The **issuer signing key** signs the JWT access token so the resource server can verify the issuer.
- The **client DPoP key** signs proofs to prove the request comes from the party holding the private key.

These two keys have different owners, lifecycles, and purposes. Never use the authorization server's private signing key as a client DPoP key.

In mTLS:

- The **issuer signing key** protects the access token if the token is a JWT.
- The **client certificate private key** proves the client owns the certificate bound to the token.

Do not confuse the issuer's key ID with the thumbprint of the client's key/certificate.

### 6.2. Generating and Storing DPoP Private Keys

The client must:

- Generate the key pair using a cryptographic random source.
- Use an algorithm/curve supported by DPoP and all parties.
- Keep the private key in access-restricted storage; never send the private key in proofs.
- Never write private keys or serialized secrets to logs, unprotected storage, or telemetry.
- Define key scope: per client registration, browser profile, device, user session, or installation.
- Establish appropriate backup/recovery procedures; never copy keys arbitrarily across devices.

If a key is stored as a Web Crypto non-extractable key in a browser, exporting raw private key bytes may be restricted. However, malicious scripts executing in the same origin can still invoke signing operations permitted by the application if they access the key handle/runtime. Non-extractable does not mean XSS cannot use the key.

### 6.3. Key Lifecycle and Rotation

When a client key is compromised, lost, or changed:

1. Stop using the old key.
2. Generate a new key pair or certificate.
3. Request a new access token bound to the new key identity.
4. Revoke tokens/grants tied to the old key per policy.
5. Resource server rejects old tokens or proofs using the old key once revocation takes effect.
6. Purge the old key from storage and accessible devices.

You cannot alter **cnf.jkt** or **cnf.x5t#S256** in an already-signed token without the issuer minting a new token. If the client loses its private key, the client typically must re-run the token issuance flow to establish a new binding.

### 6.4. Sharing Keys Across Multiple Devices

If multiple devices share one DPoP private key or client certificate, revocation and auditing become much harder:

- One compromised device can impact all remaining devices.
- Proofs cannot be attributed to a specific device based solely on the shared key.
- Revoking one device may force key replacement for all of them.

If per-device revocation is needed, assign distinct key identities per device or installation with corresponding state management.

## 7. Replay Protection for Proofs

### 7.1. Why Do Proofs Also Need Replay Prevention?

A DPoP proof is a signed JWT. If an attacker copies both the HTTP request and the proof, they can attempt to re-send the proof while it remains accepted. Thus, the proof signature does not automatically make the proof single-use.

The resource server should verify:

- **jti** has not already been accepted within the replay window.
- **iat** falls within the allowed time window.
- Nonce is valid if required by the server.
- **htm**, **htu**, and **ath** match the current request/token.
- Key thumbprint matches **cnf.jkt**.

### 7.2. Replay Cache

A replay cache can use a composite key:

~~~text
replay_key = issuer_or_resource_context + jkt + jti
~~~

Record accepted proofs for at least as long as the proof acceptance window. TTL must account for clock skew and the maximum age the server accepts for proofs.

Do not use **jti** alone if multiple clients/key namespaces exist and ID collisions are possible. Do not store raw access tokens or private keys in the replay cache.

### 7.3. Multiple Resource Servers and Consistency

If the same proof can hit multiple nodes or regions:

- The replay cache must be shared or partitioned to ensure proofs are not unintentionally accepted twice.
- Updating **jti** must be atomic so two concurrent requests do not both pass.
- Define whether proof replay scope is per resource server, issuer, key, or entire trust domain.
- Cache TTL must cover the **iat** window and policy.
- Monitor cache outages, evictions, and replication lag.

If each node uses an isolated local cache, an attacker can replay the same proof to another node before state synchronizes. The architecture must evaluate this risk and select a fitting mechanism.

### 7.4. Nonces and Replay Caches Complement Each Other

Nonces tie a proof to a fresh server-issued challenge. Replay caches detect proofs whose **jti** has already been used. Both address different facets:

| Mechanism | Effect |
|---|---|
| **iat** | Bounds proof age |
| **jti** + replay cache | Detects the exact same proof being re-sent |
| **nonce** | Forces the proof to bind to a server-issued challenge |
| **htm**/**htu** | Ties the proof to HTTP method and URI |
| **ath** | Ties the proof to the access token |
| **cnf.jkt** | Ties the proof key to the token |

Do not treat nonces as a complete replacement for a replay cache if the contract requires detecting proof reuse.

## 8. Limitations of Sender-Constrained Tokens

### 8.1. Cannot Defend Against Attackers Obtaining Both Token and Key

If an attacker obtains both the access token and private key, they can mint new proofs. With mTLS, if an attacker possesses the client certificate's private key or controls the client TLS stack, certificate binding no longer protects.

Therefore, PoP shifts the bar from "stealing the token is enough" to "must control both the token and key/proof capability"; it does not eliminate the need to secure endpoints and key stores.

### 8.2. XSS Can Still Act Within the Session

In browser applications, XSS can:

- Call APIs directly within the origin using the user's privileges.
- Read access tokens if JavaScript stores them in web storage.
- Invoke DPoP signing functions if scripts can reach the key handle or signing API.
- Alter data before sending requests or trick users into confirming actions.

DPoP makes exfiltrated tokens harder to use from another device if the private key stays unexposed and signing capabilities are not abused. Still, DPoP does not replace XSS prevention, CSP, authorization, or transaction confirmation.

### 8.3. Does Not Automatically Protect Request Body or User Intent

Standard DPoP binds method, URI, and access token; it does not sign the entire HTTP body by default. If an endpoint transfers funds, changes emails, or performs sensitive actions, apply integrity/authentication to business payloads and confirm user intent per a separate threat model.

Never assume a valid proof implies the user saw or consented to the transaction details.

### 8.4. Does Not Replace Standard Token Checks

Even when PoP succeeds, the resource server must still check:

- Signature/active status of the access token.
- Issuer and audience.
- Token type/profile.
- Expiration and revocation status.
- Scopes, subject, actor, and resource permissions.
- Business constraints and risk policies.

A valid proof paired with an expired or wrong-audience token must still be rejected.

## 9. Deployment Across Gateways, Proxies, and Multiple Hops

### 9.1. DPoP Through a Reverse Proxy

Proxies must preserve the `DPoP` header and forward requests without altering the method/URI semantics verified by the resource server. If a proxy rewrites paths or schemes:

- Align the URI the client signs with the URI the resource server verifies.
- Use consistent canonicalization settings.
- Trust forwarded metadata only from authenticated proxies.
- Do not allow clients to override forwarded host/proto headers.
- Test both direct requests and gateway-routed requests.

### 9.2. mTLS Through TLS Termination

If TLS terminates at a gateway, the backend does not directly observe the original TLS client certificate. A trust model is needed for the gateway to pass certificate identity:

- Gateway validates the certificate and computes the thumbprint.
- Gateway strips all client-sent certificate headers.
- Gateway injects authenticated internal metadata.
- Gateway-to-backend connections are protected and the backend accepts traffic exclusively from the gateway.
- Backend matches the thumbprint against **cnf.x5t#S256**.

If the backend accepts certificate headers from the Internet or untrusted sources, attackers can spoof PoP identities.

### 9.3. Service Mesh and Multiple Hops

When requests traverse multiple services, decide which service is the bound sender:

- Does the original client retain the token and key?
- Does the gateway verify PoP and forward the verified identity?
- Does an intermediary service perform token exchange and become the new actor?
- Does the new token carry the target service's audience and appropriate **cnf**?

Never forward a DPoP/mTLS token as a plain bearer token after stripping proof/certificate binding. If an intermediary service must call downstream on the user's behalf, use delegation/token exchange and issue a token tailored to that service.

## 10. Verification Errors and Responses

### 10.1. Common Error Categories

| Error | Cause | Behavior |
|---|---|---|
| Token lacks **cnf** when endpoint requires sender constraint | Wrong token profile | Reject |
| DPoP proof missing or wrong **typ** | Malformed proof | Reject |
| Disallowed DPoP algorithm | Inappropriate algorithm | Reject |
| Invalid proof signature | Fails to prove key possession | Reject |
| JWK thumbprint mismatches **cnf.jkt** | Proof used a different key than token binding | Reject |
| **htm** or **htu** mismatch | Proof belongs to another request | Reject |
| **ath** mismatches access token | Proof bound to another token | Reject |
| **iat** too old/unreasonably in the future | Proof outside time window | Reject |
| **jti** already used | Replay | Reject |
| Missing/wrong nonce when required by server | Unsatisfied challenge | Reject and demand new proof per flow |
| Missing or invalid mTLS certificate | No authenticated client certificate | Reject |
| Certificate thumbprint mismatches **cnf.x5t#S256** | Token bound to a different certificate | Reject |

### 10.2. DPoP Error Responses

DPoP defines error responses such as **invalid_dpop_proof** and nonce challenge mechanisms per RFC 9449. When requiring a nonce, the server can return a fresh nonce so the client builds another proof. The client must not resend the stale proof; it must build a fresh proof with a new **jti** and the appropriate nonce.

Do not expose private key details, internal certificates, full thumbprints, or tokens in public error messages. Internal logs can record error codes, contract IDs, normalized key identifiers, and request IDs.

### 10.3. Distinguishing Authentication Errors from Authorization Errors

- Invalid token/proof/certificate: the request fails authentication.
- Valid token and proof, but missing scope or resource permissions: reject authorization.
- Mandatory status service or replay cache unavailable: handle per defined availability policy; never default to treating proofs as valid.

## 11. Example Contract Configuration

### 11.1. DPoP Profile

~~~yaml
sender_constraint:
  type: dpop
  token_type: DPoP
  confirmation_claim:
    name: cnf.jkt
    algorithm: jwk-thumbprint-rfc7638
  proof:
    typ: dpop+jwt
    allowed_algorithms:
      - ES256
    required_claims:
      - jti
      - htm
      - htu
      - iat
      - ath
    nonce_policy: server_challenge_when_required
    max_proof_age_seconds: 60
    replay_detection:
      enabled: true
      key: jkt_and_jti
  transport:
    tls_required: true
~~~

This is a conceptual configuration example, not a standard schema. Algorithms, durations, and nonce policies must conform to RFC 9449 and the specific profile. **ath** applies to proofs accompanying access tokens at resource servers.

### 11.2. mTLS Profile

~~~yaml
sender_constraint:
  type: mtls
  confirmation_claim:
    name: cnf.x5t#S256
    algorithm: sha256_certificate_thumbprint
  client_certificate:
    require_valid_chain: true
    check_validity: true
    check_revocation: according_to_pki_policy
  resource_server:
    compare_presented_certificate_thumbprint: true
    trusted_tls_terminators:
      - api-gateway-prod
  transport:
    tls_required: true
~~~

This is a conceptual example. Trust chains, certificate policies, TLS termination, and revocation must be specified per real PKI/infrastructure.

## 12. Sender-Constrained Token Testing Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| P01 | DPoP access token and proof with matching key, request, and `ath` | Eligible for acceptance after token/permission checks |
| P02 | Access token present, DPoP proof missing | Reject |
| P03 | Proof signed with key different from **cnf.jkt** | Reject |
| P04 | Proof **typ** wrong or missing | Reject |
| P05 | Proof uses **alg: none** or HMAC | Reject |
| P06 | **htm** differs from actual HTTP method | Reject |
| P07 | **htu** differs from target URI per canonicalization contract | Reject |
| P08 | **ath** mismatches access token | Reject |
| P09 | **iat** outside allowed window | Reject |
| P10 | Same **jti**/proof re-sent within replay window | Reject |
| P11 | Nonce required but missing or wrong | Return challenge/error per RFC 9449 |
| P12 | Two concurrent requests using same proof | Only the first request is accepted |
| P13 | DPoP token sent using Bearer scheme | Reject per profile |
| P14 | mTLS token without client certificate | Reject |
| P15 | Valid certificate with thumbprint different from **cnf.x5t#S256** | Reject |
| P16 | Client-sent certificate header through proxy | Distrust; proxy must strip and create trusted metadata |
| P17 | DPoP request through URI-rewriting proxy | Verify per agreed URI canonicalization |
| P18 | Client key rotated while token still bound to old key | Old token rejected or handled per transition policy |
| P19 | Access token expired while proof is valid | Reject |
| P20 | Valid token/proof lacking required scope | Reject authorization |
| P21 | Replay cache unavailable | Apply fail policy; never bypass replay checks outside contract |
| P22 | Attacker has token without private key | Cannot generate valid proof/certificate binding |

## 13. Design and Operations Checklist

**Token contract**

- [ ] Identify which endpoints/profiles require bearer vs. sender-constrained tokens.
- [ ] Select DPoP or mTLS based on clients, infrastructure, and threat model.
- [ ] Define **cnf.jkt** or **cnf.x5t#S256** and matching rules.
- [ ] Separate issuer signing keys from client PoP keys/certificates.
- [ ] Keep HTTPS/TLS mandatory; PoP does not replace channel protection.

**DPoP**

- [ ] Proofs use **typ=dpop+jwt** and an allowed asymmetric signature algorithm.
- [ ] Public JWKs contain no private parameters.
- [ ] Proof signature and JWK thumbprint match **cnf.jkt**.
- [ ] Validate **htm**, **htu**, **iat**, **jti**, and **ath** in context.
- [ ] Nonce policy is defined and clients generate fresh proofs upon challenge.
- [ ] Replay cache has proper namespace, TTL, atomicity, and multi-region handling.
- [ ] URI canonicalization across proxies is consistent.

**mTLS**

- [ ] Client certificates are authenticated at the TLS layer.
- [ ] Certificate thumbprint matches **cnf.x5t#S256**.
- [ ] TLS termination/proxies pass certificate identity over trusted channels.
- [ ] Client-supplied certificate headers are stripped.
- [ ] Processes exist for certificate issuance, rotation, expiry, and revocation.

**Key lifecycle and limitations**

- [ ] Client private keys are protected with clear scopes and lifecycles.
- [ ] Procedures exist for key rotation and issuing newly bound tokens.
- [ ] XSS, malware, and signing oracle risks are assessed.
- [ ] PoP is not treated as proof of user intent or access rights.
- [ ] Issuer, audience, expiration, status, scopes, and resource permissions are still validated.
- [ ] Tests cover replay, key mismatch, nonces, proxies, and dependency outages.

**Key takeaway:** Sender-constrained tokens make stealing an access token alone difficult to convert into unauthorized access from another client. DPoP proves private key possession via per-request proofs; mTLS proves the client uses the certificate bound to the token. Effectiveness relies on protecting keys, verifying **cnf**, preventing proof replay, and maintaining sound trust boundaries across proxies. PoP adds a defense layer for bearer tokens; it does not replace TLS, XSS prevention, or authorization.

## References

- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proofs, request binding, nonces, and token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound access tokens.
- [RFC 7800 — Proof-of-Possession Key Semantics for JSON Web Tokens (JWTs)](https://www.rfc-editor.org/rfc/rfc7800): the **cnf** claim and key confirmation semantics.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): computing thumbprints for public JWKs.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure and signatures.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWKs and key parameters.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and token structure.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): retrieving token status and metadata from the authorization server.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): practices for protecting OAuth tokens and sender-constrained tokens.
