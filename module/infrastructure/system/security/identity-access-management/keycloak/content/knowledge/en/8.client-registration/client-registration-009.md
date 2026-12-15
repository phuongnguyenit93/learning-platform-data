# Client Authentication Using Secrets, Keys, or Certificates by Profile

Client authentication is the step where an application proves its own identity to Keycloak via its registered method. It differs from user login, differs from service account permissions, and differs from an API verifying access tokens.

A backend can authenticate using a shared secret, a JWT signed with a private key, or a certificate in an appropriate X.509/mTLS architecture. Choosing correctly does not rely only on which method looks stronger, but must match **credential-holding capability, security profile requirements, integration libraries, and key lifecycle operational capacity**.

This lesson builds out how to select, configure, and verify those methods in a centralized identity management system. Examples apply broadly across backends, API gateways, and machine processes, independent of language or framework.

## 1. What Question Does Client Authentication Answer?

A token request may require multiple types of evidence:

```text
Which client is calling?
Can the client prove its identity?
Is the grant type permitted?
What permissions does the token subject hold?
Which scopes and audiences are permitted?
How will the token be protected when used at the API?
```

Client authentication answers the second question, based on Client ID and registered credentials. It does not automatically answer the remaining questions.

For example, `billing-worker` successfully authenticating with a private key still has no permission to approve invoices if its service account and role scopes are not granted accordingly. A backend authenticating with a secret also cannot exchange another client's authorization code for tokens just because it holds its own valid secret.

### Distinguishing Layers

| Layer | Example | Subject Proven |
|---|---|---|
| User authentication | Password, MFA, IdP login | User |
| Client authentication | Shared secret, signed JWT, certificate | Application/client |
| Authorization | Roles, scopes, policies | Permitted capabilities |
| Token usage protection | Checking bearer token or sender-constrained token | API request and related evidence |

A security profile must define each layer clearly. Picking a strong client authentication method does not compensate for overly broad roles or an API ignoring audience.

## 2. First, Can the Client Keep Credentials?

A static secret or private key embedded in JavaScript or a widely distributed app package cannot be treated as a shared secret reliably protected from users.

| Environment | Common Approach |
|---|---|
| Backend on organization infrastructure | Can use confidential client and server credentials |
| Machine-to-machine worker | Can use secret, private key, or certificate per profile |
| SPA running in browser | Public client with suitable flow, typically Authorization Code and PKCE |
| Widely distributed native app | Do not rely on shared static embedded credentials; design per appropriate native profile |

PKCE does not turn a public client into a confidential client. It protects a relationship in the authorization code flow with a verifier; it does not provide a static shared secret kept secret across all devices.

An architecture using per-device or hardware-backed private keys may have a different model, but must be designed and registered explicitly. Do not merely switch from a secret string to a private key file inside the app package and consider the issue solved.

## 3. Authentication Profile as a Contract Between Parties

"Profile" here refers to a set of requirements defined by an organization or applicable standard, such as:

```text
client type: machine-to-machine backend
method: private_key_jwt
algorithms: only approved and supported algorithms
assertion lifetime: short, clearly bounded
key identifier: kid required per contract
replay protection: policy and verification in place
public key source: registered JWKS
rotation process: overlap window and deadline to remove old keys
```

The profile must align with the capabilities of Keycloak, OAuth libraries, proxies, and key stores in the deployed version. Metadata advertising server-supported methods does not mean every client is already permitted to use all of them.

You can inspect OIDC metadata, including `token_endpoint_auth_methods_supported` when published. Afterward, you must still inspect the client's actual authenticator and active policies.

Client Policies/Client Profiles in Keycloak can help enforce certain requirements when supported by the version and corresponding executors. Do not assume naming a profile automatically enforces every condition. Verify generated configurations, server behavior, and requirements that must be executed in external infrastructure.

If applying a standard profile, suitability may also encompass grant flows, redirect URIs, PKCE, request signing, token binding, and other requirements. Do not slap a compliance label on simply because private key or mTLS was selected.

## 4. Comparing Main Options

| Method | What Client Holds | What Keycloak Needs to Verify | Primary Operational Point |
|---|---|---|---|
| Direct client secret | Shared secret | Secret or corresponding verification data | Secret distribution and rotation |
| JWT signed with shared secret | Shared secret used for MAC | Corresponding shared secret | No private/public key separation benefits |
| JWT signed with private key | Private key | Registered public key/cert/JWKS | Managing key ID, algorithms, cache, and rotation |
| X.509/mTLS per configuration | Private key and client certificate | Trust chain, TLS config, and identity mapping | PKI, proxies, expiration, and proof of key possession |

Authenticator names in the Keycloak UI may correspond to groups such as Client ID and Secret, Signed JWT, Signed JWT with Client Secret, or X.509 Certificate. Names, detailed choices, and published protocol methods may vary by version.

Selecting an authenticator does not mean every protocol variant in that group is supported or enabled. Both sides must agree exactly on method, algorithm, and proof transmission.

## 5. Authenticating with a Shared Secret

### Direct Client Secret

Common OAuth methods include:

- `client_secret_basic`: passing credentials via HTTP Basic per OAuth rules.
- `client_secret_post`: passing client parameters in form body when supported and permitted.

HTTP Basic uses encoding for representation, not security encryption. TLS remains required. Do not manually concatenate strings and ignore special character encoding; use a library implementing the method properly.

Conceptual example for client credentials:

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <value generated by OAuth library>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Do not put secrets in URLs. Both Authorization headers and form bodies must also be scrubbed from logs, tracing, and error messages.

### JWT Signed with Shared Secret

With a `client_secret_jwt`-style method, the client builds an assertion verified using the shared secret per an allowed algorithm. The secret is not sent verbatim in the same manner as Basic/Post, yet both parties still share the secret.

This does not turn the secret into an asymmetric key pair. Anyone holding the exposed secret can forge corresponding assertions. Sufficient entropy, explicit allowed algorithms, assertion lifetime, and appropriate replay protection are required.

Do not allow arbitrary algorithm selection from the JWT header. The server must check method and algorithm against registered configuration, preventing symmetric vs. asymmetric key confusion.

### When Is It Appropriate?

Shared secrets can fit when a system has a moderate number of clients, consumers are well-managed, and the profile accepts that method. The advantage is relatively simple integration; the control focus is distributing, copying, and rotating the shared secret.

Do not use the same secret across unrelated clients or between development and production. If one consumer is compromised, the blast radius of affected credentials must be bounded.

## 6. Authenticating with `private_key_jwt`

In this model, the client holds a private key and signs a JWT assertion. Keycloak verifies it using a registered public key or one fetched from a configured trusted key source.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Client key store
    participant I as Keycloak
    C->>K: Request to sign assertion
    K-->>C: Signed JWT
    C->>I: Token request with client_assertion
    I->>I: Verify client, key, signature, claims, and policy
    I-->>C: Token or error
```

The private key never needs to be sent to Keycloak for it to verify the client's signature. Public keys or public certificates are not secrets, yet the integrity of the key registration process is a critical security factor.

### Assertions Are Not Access Tokens

Example unsigned header and payload:

```json
{
  "alg": "RS256",
  "kid": "billing-worker-key-2026-02",
  "typ": "JWT"
}
```

```json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://identity.example.test/realms/workforce/protocol/openid-connect/token",
  "iat": 1800000000,
  "exp": 1800000060,
  "jti": "assertion-f61d9d75"
}
```

Timestamps and the 60-second lifetime illustrate one profile choice only, not Keycloak defaults or values for direct reuse.

In the assertion:

- `iss` and `sub` identify the client per the authentication contract.
- `aud` must match what the server accepts for that method; the token endpoint URL is a common choice in corresponding profiles.
- `exp` bounds the time window during which the assertion can be accepted.
- `iat` and other time conditions must account for allowed clock skew.
- `jti` provides an identifier so replay-prevention mechanisms can recognize the assertion.
- `kid` helps select the right public key from the trusted key set.

Do not infer that simply having `jti` means replay is blocked. Verify that the server has a corresponding replay detection mechanism, retention period, and consistent behavior when requests hit different nodes in a cluster.

### Token Request

```http
POST /realms/workforce/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=billing-worker&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<signed-jwt>
```

Real requests must be properly form-encoded. The example contains no private key and cannot execute without generating a valid assertion.

Do not simultaneously add Basic authentication as a fallback if the profile requires `private_key_jwt`. The client must use its registered method; automatically downgrading to a weaker credential upon error can break intended policy.

### Public Keys and JWKS

If using a registered JWKS:

- The key-serving endpoint must be configured and integrity-protected.
- Keycloak must select keys from the trusted source, never from an arbitrary URL self-declared inside the JWT.
- Algorithms and key types must match permitted methods.
- Changing `kid`, adding new keys, and caching must be planned.
- Do not let an unknown `kid` lead to skipping verification or fetching an untrusted source.

A public JWKS does not mean every internal endpoint should be allowed as a key source. URL registration and key retrieval paths must consider network boundaries, configuration edit permissions, and related infrastructure requirements.

## 7. Authenticating with Certificates and mTLS

mTLS adds client proof of possession of the private key corresponding to a certificate during TLS handshake establishment. At the appropriate layer, the server verifies the certificate chain and uses an identity from the certificate to identify the permitted client.

Two tasks must be distinguished:

1. The certificate is accepted at the TLS layer per trust configuration.
2. That certificate is accurately mapped to a registered client permitted to call the endpoint.

A certificate issued by a trusted CA should not automatically turn every subject holding a cert from that CA into whichever client they choose.

### Requirements to Define

| Component | Question |
|---|---|
| Trust store/CA | Which issuing chains are trusted? |
| Client identity | Which Subject/SAN or criteria are used and verified? |
| Mapping | Which certificates are allowed to represent which Client IDs? |
| Expiration | What happens when a certificate expires or is not yet valid? |
| Revocation | Does the system check revocation, via which mechanism, and with what latency? |
| Private key | How does the workload hold and use the key? |
| TLS termination | Does Keycloak see the certificate directly or receive it via a proxy? |

Do not use an overly broad Subject DN expression to skip proper mapping work. Also, do not assume every CRL/OCSP or revocation check works automatically without configuring and testing it.

Keycloak's X.509 authentication capabilities, published mTLS methods, and specific settings depend on version/profile. Do not treat different TLS client authentication labels as arbitrarily interchangeable options.

### When TLS Terminates at a Proxy

If a proxy terminates mTLS and forwards certificate info to Keycloak, the trust boundary expands to the proxy and the backend path behind it.

Ensure:

- The proxy actually verified the certificate per policy.
- The header carrying certificate info is generated or sanitized by the proxy.
- External requests cannot reach the backend directly and spoof that header.
- Keycloak trusts information only from designated proxies via a supported mechanism.
- The proxy–backend channel and network access permissions are appropriately protected.

A self-declared `X-Client-Cert` header is not proof of private key possession. Do not use "having a certificate string in a header" as a substitute for mTLS or verification from a trusted proxy.

## 8. mTLS Authentication Does Not Automatically Make Tokens Certificate-Bound

This is the most commonly misunderstood boundary.

```text
mTLS client authentication:
  proves the client when requesting a token

mTLS certificate-bound access token:
  token is bound to the certificate and the recipient verifies the binding on use
```

If you only authenticate the client at the token endpoint and then issue an ordinary bearer token, anyone holding that token can still use it in the bearer model wherever the API accepts it.

For tokens to be certificate-bound, the entire corresponding design is required:

- Keycloak issues tokens under a supported and configured binding mechanism.
- Tokens carry corresponding confirmation evidence, such as `cnf` information per profile.
- The client calls the API over a channel presenting the matching certificate.
- The API or trusted component enforces the binding check against the actual certificate.

Merely seeing a `cnf` claim is insufficient if the API ignores it. Likewise, selecting an X.509 authenticator does not prove the full sender-constrained token pipeline is deployed.

If the profile requires token binding, a test using a valid token with the wrong certificate must be rejected at the recipient. This is a different verification from the token endpoint rejecting a client missing a certificate.

## 9. Choosing a Method by Operational Needs

| Need | Option to Consider | Accompanying Conditions |
|---|---|---|
| Ordinary backend with good secrets store | Shared secret per accepted profile | Clear rotation and secret read permissions |
| Avoid sharing private keys with server | `private_key_jwt` | Public key, assertion, and cache management |
| Organization with suitable PKI/workload identity | X.509/mTLS | Trust chain, client mapping, proxy, and cert rotation |
| Profile mandates certificate-bound tokens | mTLS with certificate-bound token mechanism | API must enforce binding |
| SPA/public client | Suitable public client flow | No static shared secrets/private keys embedded |

Do not pick a method just because it involves fewer clicks in the Admin Console. Likewise, do not deploy private keys when operations teams do not yet know how to rotate keys or handle expiration incidents.

A well-governed secret can satisfy concrete requirements. A private key copied into a repository or an unrotated certificate still poses serious risk. A profile must cover both technology and process.

## 10. Configuring Under a Single Contract

A deployment process should include:

1. Select the right realm and client; confirm Client ID and administrative internal ID.
2. Determine if the client can hold credentials and enable appropriate client authentication.
3. Choose an authenticator/method consistent with the client library.
4. Set up secret, public key/JWKS, or certificate config per method.
5. Apply algorithms and assertion/certificate conditions per profile.
6. Verify allowed grants, service account roles, and role scope mappings separately.
7. Verify proxy, TLS, and issued audience.
8. Perform acceptance and rejection verifications using live requests.

Do not copy another client's configuration and just change the name. It may carry grants, roles, redirect URIs, or key paths broader than needed.

For public clients, do not enable client authentication just to silence a warning when no component actually protects credentials. Fix the integration model to match the client type.

## 11. Rotating Without Creating Control Gaps

### Shared Secret

Inventory all consumers, determine old secret behavior on regeneration, and check overlap support in the current configuration. Do not assume two secrets are always valid.

Update the secrets store, replicas, and caches; confirm the old credential is removed per plan. Avoid regenerating on every deployment or blindly retrying a credential creation call.

### Private Key / JWKS

A plan typically requires:

```text
publish new public key to registered source
wait/verify verifiers can fetch the new key
switch client to sign with new key and new kid
monitor authentication success across the cluster
remove old key after calculated transition window
```

The transition window must factor in assertion lifetimes, clock skew, in-flight requests, and key caching. Do not leave old keys around indefinitely. When a private key is compromised, transition windows must be evaluated as incident response, not normal rotation schedules.

### Certificates

Coordinate certificate issuance, trust stores if changing CAs, mapping criteria, and consumers. A new certificate having a similar Subject does not prove every component will accept it; some systems pin certificates or use other identifiers.

Monitor expirations and test rotation before expiry. Do not resolve certificate incidents by turning off verification or widening matchers to accept all certificates.

### New Credentials Do Not Revoke Old Tokens

Rotation blocks or changes client authentication for subsequent requests. It does not alter already signed access tokens or close separate application sessions.

If credential exposure is suspected, identify tokens requested during the affected window, granted scopes/roles, remaining lifetimes, and resulting actions. Token/session revocation plans must follow mechanisms supported by the system.

## 12. Replay Prevention and Cluster Consistency

Short-lived assertions can still be replayed if captured and the recipient does not enforce corresponding controls. For profiles requiring replay protection, check:

- Whether a fresh `jti` is generated for each authentication.
- Whether the server recognizes already used assertions.
- Whether storage mechanisms and retention windows match assertion lifetimes.
- Whether the same assertion sent to another node is rejected as required.
- Whether clock skew is overly wide relative to the profile.
- How infrastructure errors in replay checking are handled.

Do not describe "signed JWT" as synonymous with replay protection. Signatures prove integrity and origin under a trusted key; replay protection requires additional controls.

Similarly, in a high-availability Keycloak cluster, verify that new keys, policies, and related state are handled consistently. Do not test one request through one node and conclude rotation or replay protection meets cluster-wide requirements.

## 13. Monitoring and Diagnosing Without Leaking Credentials

Useful operational logs may include:

- Client ID, realm, and expected authentication method.
- Timestamp, outcome, and appropriate error code.
- Credential version identifier or `kid` when safe to log.
- Reference to configuration change or rotation.
- Processing node and necessary request correlation info.

Do not log:

- Shared secrets or private keys.
- Complete client assertion JWTs.
- Access tokens, refresh tokens, or cookies.
- Full token request form bodies and Authorization headers.

A short-lived assertion is still sensitive evidence while usable. Do not paste it into tickets just to ask someone to read claims; extract selected fields and strip secret values per procedure.

### Common Errors

| Symptom | Cause Categories to Check |
|---|---|
| `invalid_client` | Wrong realm/client, wrong method, wrong secret, unaccepted signature or certificate |
| Only some replicas fail after rotation | Consumers/caches not updated consistently |
| Assertion rejected | Audience, timestamps, algorithm, kid, key, or replay |
| Certificate valid at TLS yet client rejected | Client identity mapping and policy misconfigured |
| Client authenticates yet lacks API permissions | Grant, roles, scopes, audience, and API policy |
| Bound token still works with another cert | Check binding issuance and enforcement at recipient |

Do not elevate permissions or enable fallback methods to fix an error before identifying its cause. A library error sending the wrong audience should be fixed in the assertion contract, not by disabling audience validation.

## 14. Profile-Based Verification Matrix

| Case | Expected Outcome |
|---|---|
| Valid credential, valid method, allowed grant | Client authentication succeeds; permissions still follow config |
| Right Client ID without required proof | Rejected |
| Valid shared secret when client requires `private_key_jwt` | No automatic downgrade outside policy |
| Assertion with valid signature yet wrong audience | Rejected |
| Expired assertion or out-of-window timestamp | Rejected |
| `kid` outside trusted key set | Does not skip verification or load arbitrary sources |
| Replayed assertion | Outcome satisfies profile's replay protection requirements |
| Repeated request through another cluster node | Still satisfies declared controls |
| Certificate from trusted CA not belonging to that client | Mapping rejected |
| Certificate header supplied externally | Not treated as trusted mTLS proof |
| mTLS auth yet token is bearer | Do not claim token is certificate-bound |
| Bound token used with wrong certificate | Rejected by recipient |
| Rotation completed | Old credential stops authenticating past allowed window |
| Credential revoked while old token still valid | Token validity handled and assessed separately |

Client authentication is high quality when method, credentials, and verification conditions align with an explicit profile. Secrets, private keys, and certificates are different tools; protective value comes from proper registration, complete verification, lifecycle operation, and preserving boundaries between client authentication, authorization, and token usage.