# Private key authentication

A background service **reports-worker** needs to obtain an access token to call the Reports API. Instead of placing a static **client_secret** in environment variables across many servers, the security team registers the service's **public key** at the Authorization Server and lets the service use its **private key** to sign a **JWT client assertion** whenever calling the token endpoint. The Authorization Server verifies the signature with the registered public key before deciding whether to issue an access token.

That is the idea behind **private key authentication** in OAuth 2.0, commonly implemented via the **private_key_jwt** method: **proving an OAuth client's identity through possession of a private signing key**, rather than sending a shared client secret. This approach is especially useful for **confidential clients** in machine-to-machine environments, yet it **does not automatically grant permissions to the client**, **does not automatically bind the access token to the signing key**, and **does not remove the responsibility to protect the private key**.

This lesson belongs to the **Client credentials** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It connects private key authentication to the trust model and lifecycle of JWTs, opaque tokens, access tokens, and refresh tokens in OAuth 2.0/OIDC: issuance, claim verification, scope/audience, key management, storage, revocation, and preventing stolen or replayed credentials.

After this lesson, you will distinguish **client authentication** from **grant** and **authorization**, understand JWT assertion structure, know how the client signs and the Authorization Server verifies, design key management/rotation, handle errors, and write both positive and negative tests.

## 1. Which question does client authentication answer?

In OAuth 2.0, the **Authorization Server (AS)** can issue an access token to a client after the client proves its identity and presents a valid grant. These two questions differ:

1. **Client authentication:** "Is the application calling the token endpoint genuinely the registered client?"
2. **Authorization grant evaluation:** "Is that client permitted to use this grant to receive a token for the requested scope and resource?"

A service can **authenticate accurately with a private key**, yet still be rejected if it is not allowed to use **client_credentials**, requests an out-of-policy **payments:charge** scope, or asks for an access token targeting an ungranted audience.

| Concept | Who verifies? | Proof / outcome |
|---|---|---|
| **Client authentication** | Authorization Server at the token endpoint | Shared secret, private key JWT assertion, mTLS, or registered mechanism |
| **Client Credentials grant** | Authorization Server | Grant type **client_credentials** and the client's own permissions |
| **Access token issuance** | Authorization Server | Issued token with appropriate audience, scope, lifetime, and token type |
| **Access token validation** | Resource Server | JWT signature or opaque token introspection; issuer, audience, lifetime, and profile |
| **Authorization at the API** | Resource Server / policy engine | Specific permissions of the service principal on endpoints or resources |

**Private key authentication is a client authentication method, not the name of an OAuth grant.** In the machine-to-machine example, we combine:

~~~text
grant_type = client_credentials
token_endpoint_auth_method = private_key_jwt
~~~

The **private_key_jwt** method can also be used at the token endpoint with other grants if permitted by the Authorization Server and client registration, such as when a confidential web client exchanges an authorization code. Conversely, the **JWT Bearer Authorization Grant** under RFC 7523 uses a JWT as the **grant** and carries a different **grant_type**; never confuse it with a JWT used for **client authentication**.

## 2. Why choose a private key over a shared client secret?

With **client_secret_basic** or **client_secret_post**, both the client and the Authorization Server know a shared secret used for authentication. If that secret leaks, anyone holding it can impersonate the client until it is revoked or rotated.

With **private_key_jwt**:

- The client **holds the private key** and creates a signature over a short-lived JWT client assertion.
- The Authorization Server **holds or fetches a trusted public key** bound to the registered client.
- Upon receiving the assertion, the AS verifies the signature and claims, then runs client/grant/policy checks.
- **The private key never needs to be sent in the HTTP token request**.

| Criterion | Shared client secret | Private key JWT authentication |
|---|---|---|
| Authentication material at client | Shared secret | Private signing key |
| Material AS needs to verify | Shared secret or corresponding verifier | Registered public key |
| Is the root secret/key sent in token requests? | Secret may be sent via Basic or body, protected by TLS | **Private key never sent**; signed assertion is sent |
| Key rotation management | Change shared secret on both sides | Register new key, switch signer, remove old public key |
| Notable risks | Secret copied, leaked via configs/logs | Private key exfiltrated to sign as client; JWT assertion replayed |
| Best suited for | Confidential clients with secure secret stores | Confidential clients capable of securing signing keys, potentially via KMS/HSM |

**A published public key is not a secret**. Security relies on the attacker **not possessing the corresponding private key** and the AS trusting only public keys registered to the exact client. If the private key is stolen, an attacker can sign fresh valid assertions; signatures cannot detect that the signer is an intruder.

Private key authentication is particularly advantageous when the private key is protected by a **KMS/HSM** or key store restricting export, controlling signing permissions, and auditing usage. If an application copies a PEM private key into every container image or repository, the security and operational benefits drop sharply.

## 3. Trust boundary: the public key must belong to the right client

An Authorization Server must never trust an arbitrary public key merely because a JWT supplies a **kid** or key-fetch URL. A protected **client registration** is required beforehand:

~~~text
Client registration (illustrative model):
  client_id: reports-worker
  token_endpoint_auth_method: private_key_jwt
  token_endpoint_auth_signing_alg: RS256
  registered_jwks_uri: https://keys.example.org/reports-worker/jwks.json
  allowed_grant_types: [client_credentials]
  allowed_scopes: [reports:read]
  allowed_resources: [reports-api]
~~~

Paths, key names, and configurations are examples only. An AS may register a **public JWK directly** instead of a **jwks_uri**, or support different algorithms per policy. The key source is **bound to `client_id` in a trusted registry**, never dynamically altered by callers in individual token requests.

~~~mermaid
flowchart LR
    K["Private key at reports-worker"] -->|"Signs JWT assertion"| J["Client assertion"]
    J -->|"POST /token"| AS["Authorization Server"]
    R["Client registry: client_id, alg, public JWK/JWKS URI"] --> AS
    AS -->|"Verify signature + claims + replay"| A{"Valid client?"}
    A -->|No| D["invalid_client / Reject"]
    A -->|Yes| P{"Grant, scope, audience permitted?"}
    P -->|No| E["Reject"]
    P -->|Yes| T["Issue access token"]
    T --> C["reports-worker"]
    C -->|"Bearer access token"| RS["Reports API"]
~~~

### Public JWK and private JWK differ

Example RSA **public JWK** published for the AS:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "reports-key-2026-11",
      "alg": "RS256",
      "n": "<public-modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
~~~

**n** here is only a placeholder, not a real modulus usable to verify signatures. A public JWKS contains only **public** components; for RSA, **never** include private fields such as **d, p, q, dp, dq, qi** in a public JWKS. For EC, the private component **d** must likewise never be published.

**The client's JWKS** is used by the AS to verify **client assertions**; **the Authorization Server's JWKS** is typically used by Resource Servers to verify **JWT access tokens signed by the AS**. These are **two purposes and two trust relationships**, even though both use JWK/JWS standards.

## 4. What does a JWT client assertion contain?

In **private_key_jwt**, the client constructs a **JWS JWT** signed with its registered private key. Example JOSE header:

~~~json
{
  "alg": "RS256",
  "kid": "reports-key-2026-11",
  "typ": "JWT"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "reports-worker",
  "sub": "reports-worker",
  "aud": "https://auth.example.org/oauth2/token",
  "iat": 1795400000,
  "exp": 1795400060,
  "jti": "assertion-example-91a6"
}
~~~

Values are for study only; timestamps are not real times. Real assertions must be **signed with a real protected private key** using timestamps from a trusted clock.

| Component | Meaning | Validation rule |
|---|---|---|
| **iss** | Client issuing the JWT assertion | For client authentication per RFC 7523, equals **client_id** |
| **sub** | Subject authenticated by the assertion | For client authentication per RFC 7523, also equals **client_id** |
| **aud** | Authorization Server as intended recipient | Accept only the AS audience configured for the token endpoint/profile |
| **exp** | Assertion expiration as NumericDate | Mandatory in RFC 7523; must not be expired |
| **iat** | Issuance timestamp as NumericDate | May be included to check max age/clock skew per policy |
| **jti** | JWT ID | Useful for detecting replayed assertions; if AS enforces replay prevention, must store/check it |
| **alg** | Signing algorithm in protected header | Accept only registered algorithms compatible with the public key |
| **kid** | Key identifier in header | Select keys only from **this client's trusted set** |

Per **RFC 7523**, **iss, sub, aud, exp** are baseline required claims for JWT client authentication; **iat** and **jti** are not always mandatory in RFC 7523, though an AS may require them per profile/security policy. For stronger anti-replay, use a **unique jti**, **short exp**, and an AS-side anti-replay cache/ledger.

### Do not confuse aud with the Resource Server audience

The assertion's **aud targets the Authorization Server**, e.g., token endpoint **https://auth.example.org/oauth2/token** per deployment contract. The access token subsequently returned by the AS may have **aud=reports-api**. These two audiences are **different**:

~~~text
Client assertion: aud -> Authorization Server / token endpoint
Issued access token: aud -> Resource Server / Reports API
~~~

Never put **aud=reports-api** inside a client assertion expecting the AS to accept it, and never use a JWT client assertion to call the Reports API. Under RFC 7523, the token endpoint URL **can** be an `aud` value; profiles like OIDC **private_key_jwt** typically identify the audience corresponding to the token endpoint. Check the **audience contract accepted by your AS**, rather than swapping issuer and endpoint URLs without configuration.

## 5. Client credentials flow with private_key_jwt

~~~mermaid
sequenceDiagram
    participant C as reports-worker
    participant K as KMS/HSM or private key store
    participant AS as Authorization Server
    participant RS as Reports API
    C->>C: Prepare iss=sub=client_id, aud, exp, jti
    C->>K: Request assertion signature using private key
    K-->>C: JWS signature; private key stays unexported with suitable HSM/KMS
    C->>AS: POST /token: client_credentials + client_assertion
    AS->>AS: Look up client registration and public JWK
    AS->>AS: Check alg/kid/signature/iss/sub/aud/exp/jti
    AS->>AS: Check grant, scope, audience, and client status
    AS-->>C: Access token for reports-api if permitted
    C->>RS: Bearer access token
    RS->>RS: Validate issuer, audience, exp, scope, business permissions
    RS-->>C: Permitted result
~~~

Distinguish **three independent proofs**:

1. The client assertion proves **the client calling the token endpoint** holds the registered private key.
2. **Client Credentials grant** indicates the AS is asked to grant permissions under **the client's own identity**, not automatically representing an end user.
3. The access token issued by the AS is the credential used at the **Resource Server**, which the API must verify separately.

**The Client Credentials grant usually does not need a refresh token**: a confidential client can authenticate to the AS to obtain a new access token when needed. OAuth 2.0 states refresh tokens **should not normally be issued** in this flow. If a different policy exists, scrutinize why an extra long-lived credential is added.

## 6. HTTP request: grant_type and client_assertion_type are two distinct fields

Example token endpoint request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread&client_id=reports-worker&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<signed-client-JWT>
~~~

In real requests, all values must be **properly form-URL-encoded**; the JWT assertion is a compact string of Base64url parts plus signature, not a raw JSON payload. Core fields:

| Parameter | Illustrative value | Meaning |
|---|---|---|
| **grant_type** | **client_credentials** | Client requests an access token under its own permissions |
| **scope** | **reports:read** | Desired permissions; AS must check and restrict |
| **client_id** | **reports-worker** | Identifies registered client; required or optional depending on AS/profile rules |
| **client_assertion_type** | **urn:ietf:params:oauth:client-assertion-type:jwt-bearer** | Indicates the JWT is a **client authentication assertion** |
| **client_assertion** | Signed JWT compact JWS | Proves signing authority with the client's private key |

**Important:** Never replace **grant_type=client_credentials** with **urn:ietf:params:oauth:grant-type:jwt-bearer** if the goal is solely authenticating the client via `private_key_jwt`. The **grant-type:jwt-bearer** value belongs to the **JWT assertion authorization grant** in RFC 7523, which follows separate subject/authorization rules. Both mechanisms use JWTs, yet serve **different roles**.

Never put private keys, PEMs, client secrets, or passwords in the request. TLS is mandatory to protect requests/responses; even a signed JWT client assertion remains an **authentication credential that can be replayed while unexpired if the AS lacks replay defenses**.

### Success response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token-for-reports-api>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
~~~

This example contains no real token. **expires_in=900** is an illustrative access token lifetime in seconds, not the TTL of the JWT client assertion. The AS must determine audience, scope, and lifetime from client/grant/policy, **never blindly copying every permission the client requests**.

## 7. Java: creating a client assertion with a private RSA key

The following example uses the **Nimbus JOSE + JWT** library API to illustrate creating an assertion in Java. It illustrates **signing logic only**, omitting private key loading, token endpoint configuration, and full OAuth handling. Use up-to-date libraries and compatible API versions in real systems.

~~~java
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.security.interfaces.RSAPrivateKey;
import java.time.Instant;
import java.util.Date;
import java.util.UUID;

public final class PrivateKeyJwtAssertion {
    private PrivateKeyJwtAssertion() {}

    public static String create(
            String clientId,
            String tokenEndpointAudience,
            String keyId,
            RSAPrivateKey privateKey
    ) throws Exception {
        Instant now = Instant.now();

        JWTClaimsSet claims = new JWTClaimsSet.Builder()
                .issuer(clientId)
                .subject(clientId)
                .audience(tokenEndpointAudience)
                .issueTime(Date.from(now))
                .expirationTime(Date.from(now.plusSeconds(60)))
                .jwtID(UUID.randomUUID().toString())
                .build();

        JWSHeader header = new JWSHeader.Builder(JWSAlgorithm.RS256)
                .type(JOSEObjectType.JWT)
                .keyID(keyId)
                .build();

        SignedJWT assertion = new SignedJWT(header, claims);
        assertion.sign(new RSASSASigner(privateKey));
        return assertion.serialize();
    }
}
~~~

Key considerations:

- **RSAPrivateKey** is assumed loaded from a **secure, authorized source**. Never hardcode private keys, commit PEMs to repositories, or print `privateKey` variables to logs.
- If the HSM/KMS **forbids exporting private keys**, replace direct **RSASSASigner** usage with a signing provider or vetted key-management service API; the private key never needs to sit on the application heap.
- **60 seconds** is only an illustrative assertion lifetime. The AS may enforce a different max TTL, clock skew, and extra claims. Always match AS policy.
- A **random UUID** as `jti` helps identify assertions. Uniqueness must meet replay-detection requirements; the AS must actually inspect and store `jti` to reject reuse.
- **tokenEndpointAudience** is the value accepted by the AS as `aud` for client assertions, not the Reports API URL.
- The **kid** field picks a registered key belonging to **this client**, not a self-supplied URL for the AS to fetch arbitrary keys.

### Sending the request via an HTTP client

Pseudocode:

~~~text
assertion = createPrivateKeyJwt(
    clientId = "reports-worker",
    aud = trustedTokenEndpointAudience,
    keyId = registeredKeyId
)

response = POST trustedTokenEndpoint over TLS
    Content-Type: application/x-www-form-urlencoded
    body:
      grant_type = client_credentials
      scope = reports:read
      client_id = reports-worker
      client_assertion_type =
        urn:ietf:params:oauth:client-assertion-type:jwt-bearer
      client_assertion = assertion

if response.success:
    use response.access_token only for approved Resource Server
else:
    handle OAuth error without logging assertion or credentials
~~~

Never queue/reuse assertions or cache one like a shared secret "to save signing cost." Clients should sign a **fresh assertion for each token request**, with a new `jti` and a short lifetime per policy.

## 8. How does the Authorization Server verify the client assertion?

A sound verifier does far more than call **decode JWT**. Verification should proceed in layers:

~~~mermaid
flowchart TD
    A["POST /token with client_assertion"] --> B{"Valid request and registered method?"}
    B -->|No| X["Reject: appropriate invalid_client/invalid_request"]
    B -->|Yes| C["Look up client registry by permitted client_id"]
    C --> D{"Client allows private_key_jwt?"}
    D -->|No| X
    D -->|Yes| E["Select public key belonging to this exact client"]
    E --> F{"Valid alg/key type and signature?"}
    F -->|No| X
    F -->|Yes| G{"iss=sub=client_id, right AS aud, valid exp/iat/nbf?"}
    G -->|No| X
    G -->|Yes| H{"Fresh jti, not replayed per policy?"}
    H -->|No| X
    H -->|Yes| I{"Client active, grant/scope/audience permitted?"}
    I -->|No| X
    I -->|Yes| J["Issue appropriate access token"]
~~~

Concrete verification steps:

1. **Parse request:** POST, form encoding, valid `client_assertion_type`, bounded assertion size; reject conflicting duplicate parameters.
2. **Identify client:** extract `client_id` per AS-supported mechanism and compare against the **verified assertion's `iss`/`sub`**. Unverified data only serves as a hint to look up the client in the registry allowlist.
3. **Verify registered method:** the client must be authorized for `private_key_jwt` and the matching algorithm/key.
4. **Select key:** within **that client's registered public keys**, optionally use **kid** to locate the right key. Never select a key belonging to another client or issuer just because `kid` matches.
5. **Cryptographic verification:** JWS signature, allowlisted algorithm, compatible key type, profile-compliant JWT/JOSE structure. **Never** accept **alg=none** or confuse asymmetric keys with HMAC keys.
6. **Verify claims:** **iss, sub, aud, exp** match; validate **iat, nbf, jti** when present or required by policy; reject wrong types, expired timestamps, or disallowed audiences.
7. **Anti-replay:** if using a `jti` cache, check and record **once per client/issuer and validity window**, protected atomically across clustered AS instances.
8. **Check client/grant state:** client active, `grant_type` enabled, scope/resource approved, reasonable rate limits applied.
9. **Issue token:** mint the access token only after every check passes; never write assertions/raw tokens to logs or traces.

**Never treat a valid signature as sufficient**: a validly signed assertion from the client with a **wrong aud**, **expired exp**, **mismatched iss/sub**, **reused jti**, or missing resource permission must be rejected by the corresponding check.

## 9. Issuer, subject, and audience: the most common confusion in client authentication

In the `private_key_jwt` example, **iss** and **sub** are both **reports-worker**, not the Authorization Server's issuer URL:

~~~text
JWT client assertion:
  iss = reports-worker
  sub = reports-worker
  aud = https://auth.example.org/oauth2/token

Issued OAuth access token afterward:
  iss = https://auth.example.org
  sub = reports-worker (depending on service token profile)
  aud = reports-api
~~~

The AS **receives and verifies the client assertion**. After authenticating the client, the AS becomes the **issuer of the new access token**, governed by its own key/trust policy.

| Mistake | Consequence | Right approach |
|---|---|---|
| Setting client assertion `iss` to AS URL instead of `client_id` | AS cannot identify client per RFC 7523 client authentication | **iss/sub must match `client_id`** |
| Using `aud=reports-api` inside the assertion | Assertion does not target the token endpoint/AS | Use **AS audience per contract** |
| Letting AS accept any `aud` | Assertion could be replayed at another endpoint sharing keys | Validate `aud` against exact permitted values |
| Omitting `exp` or setting `exp` far in the future | Stolen assertion remains replayable for a long window | Require valid `exp`, short TTL |
| Trusting `kid` before knowing the client | Might accept another client's key | Look up keys within **the client's registered key set** |
| Using decoded `iss`/`sub` as authentication proof | Caller-supplied claims trusted before signature verification | Establish authenticated client only **after verification** |

Timestamps **exp, iat, nbf** are **NumericDate** per JWT spec, measured in Unix epoch seconds, not milliseconds by default. Allow only a **small policy-bounded clock skew**, never stretching it indefinitely to hide clock sync failures.

## 10. Replay protection for JWT client assertions

A client assertion is itself a credential: if an attacker copies an unexpired JWS string, they can attempt replaying it at the token endpoint. A valid signature proves who **was able to create** the assertion, not that this is its first use.

### A safe lifecycle

~~~text
10:00:00  Client signs assertion A1:
          iss=sub=reports-worker, aud=token-endpoint,
          iat=10:00:00, exp=10:01:00, jti=J1
10:00:02  AS receives A1, verifies signature + claims + J1 unused
10:00:02  AS records J1 as used and issues access token
10:00:04  A1 is replayed with the same J1
10:00:04  AS detects replay and rejects per policy
~~~

Timestamps and TTLs are examples only. With **jti-based replay detection**, the AS needs:

- A composite key such as **(client_id, jti)**, optionally scoped by issuer/profile namespace.
- Retention window covering at least the **entire period the assertion could remain accepted**, including skew.
- An **atomic check-and-insert** operation on a shared state store; never rely on a single-node in-memory `Set` when running a cluster.
- Bounded TTLs, sizes, and request rates to mitigate memory exhaustion/DoS.
- Clear distinction between invalid-signature/claim JWTs and validly signed replayed JWTs; never log raw assertions.

**RFC 7523 does not mandate every implementation require `jti`**. However, if a system claims replay protection via `jti`, it must **actually enforce single-use state**. Tests checking merely that `jti` exists in the payload are insufficient.

### Concurrency and retries

If two token requests carrying the same assertion A1 hit two AS nodes simultaneously, a one-time-`jti` design must accept **at most one request**. If the first request succeeded yet the HTTP response was lost, the client should **mint a fresh assertion with a new `jti`**, rather than endlessly retrying A1. Issuing a new access token still remains subject to client policies, rate limits, and authorization checks.

Do not confuse assertion replay with **refresh token rotation** or **single-use authorization codes**. Each mechanism protects a different credential. In the Client Credentials grant, a **client requesting a new access token with a fresh assertion** is normal permitted behavior; **replaying the same assertion** may be rejected per replay policy.

## 11. JOSE headers, `kid`, and algorithm/key confusion risks

The JOSE header arrives before verification, so it is **untrusted**. Fields to handle carefully:

| Header | What is it for? | Security constraint |
|---|---|---|
| **alg** | JWT signing algorithm | Accept only algorithms registered/allowlisted for that client and key |
| **kid** | Selects a public key with matching ID in registry | Never treat `kid` as globally unique or authority to trust new keys |
| **typ** | JWT/JWS type indicator | Validate per profile if needed; never grant trust merely because `typ=JWT` |
| **jku/x5u** | May point to JOSE key/certificate sources | **Never** fetch and trust URLs from unverified assertions |
| **crit** | Critical JOSE header parameters | Libraries must process properly or reject |

### Key substitution attack

**Flawed** pattern:

~~~text
header = decodeHeader(clientAssertion)
jwks = fetch(header.jku)    # caller-supplied URL
key = jwks.find(header.kid)
if verifySignature(clientAssertion, key):
    acceptAsClient()
~~~

An attacker can point `jku` to their own public key and sign the assertion with their private key. Successfully verifying against a **key chosen by the attacker** does not prove they are the registered client.

**Right** pattern:

~~~text
candidateClientId = parseUntrustedClientIdentifier(request)
registration = trustedClientRegistry.lookup(candidateClientId)
require registration.active
require registration.authMethod == private_key_jwt

key = registration.authorizedPublicKeys.find(header.kid)
require allowedAlgorithmForClientAndKey(header.alg, key)
require verifyJwsSignature(assertion, key)
require verifiedClaims.iss == registration.clientId
require verifiedClaims.sub == registration.clientId
require expectedAudienceAndTimeAndReplayChecks(verifiedClaims)
~~~

This is **pseudocode**, omitting full parsing, error handling, caching, or SSRF protection. When fetching JWKS from a **registered `jwks_uri`**, the AS must restrict trusted origins, enforce TLS, validate certificates/redirects/caching, and control refresh rates. Identical **kid** values across two clients must never let Client A's key authenticate Client B.

Never let a JWT switch to **HS256** when the client registered **RS256**, or let **alg=none** slip past verification. **Algorithm confusion** is choosing the wrong key type/algorithm based on untrusted caller input.

## 12. Private key storage: controlling signing access matters more than file paths

A confidential client's private key is a **long-lived credential** capable of minting fresh assertions. Protection must match that risk:

1. **KMS/HSM or secure key store:** whenever possible, use **non-exportable** keys and scope signing APIs to workload identity.
2. **Least privilege:** only workloads authorized to sign for that client may access the key; separate key admin, deployment, and log-viewing roles.
3. **Never hardcode:** never put private PEMs in source code, Docker images, config repos, build artifacts, unit test outputs, or chats/tickets.
4. **Secret distribution:** if loading keys into processes is unavoidable, use secure delivery channels, OS permissions, minimal copies/backups, and proactive key rotation.
5. **Prevent exfiltration via observability:** never log private JWK fields, JWT client assertions, Authorization headers, or raw token endpoint requests.
6. **Monitor signing operations:** track signing counts, workload identities, key access errors, and anomalies without logging private keys or raw assertions.
7. **Per-environment keys:** never share private keys or client registrations across development, staging, and production.
8. **Prepare revocation procedures:** be ready to halt signing, pull exposed public keys, roll to new keys, and verify all AS instances.

**Private key authentication does not magically turn a browser SPA into a confidential client.** If a private key sits inside a JavaScript bundle or extractable/readable native app, attackers can extract the private key and sign assertions themselves. Client type depends on the ability to **keep credentials secret** in the real runtime environment, not the library name.

## 13. Key rotation, JWKS caching, and handling key compromise

In normal operations, private keys should be rotated to limit exposure. Illustrative workflow:

| Phase | Client / key | Authorization Server |
|---|---|---|
| **T0: baseline** | Client signs with **K1** | Public key **K1** registered and accepted |
| **T1: preparation** | Generate **K2** securely; not signing prod yet | Register public **K2**, allow **K1 + K2** during transition |
| **T2: switch signer** | Client mints new assertions with **kid=K2** | AS selects K2, verifies signature |
| **T3: verify rollout** | All instances use K2 | Observe zero valid assertions needing K1 past assertion TTL and cache windows |
| **T4: completion** | Stop using K1 | Remove/disable public K1, narrow trust |

**Do not remove K1 prematurely** while instances haven't switched signers; yet **do not leave K1 active forever** for compatibility. Account for JWKS/cache propagation delays in the schedule.

### When a private key is compromised: normal rotation is not enough

If **K1 is compromised**, an attacker can sign fresh assertions using K1. You must:

- **Stop trusting K1 as soon as possible across all Authorization Server instances**, including nodes holding stale JWKS caches.
- Investigate tokens issued to the client via suspicious assertions; revoke/constrain access tokens as needed per your revocation model.
- Audit key store, CI/CD, workload identity, log, and backup breach paths.
- Provision K2 safely, update registration, and verify signing access for legitimate workloads.
- Monitor impact: access tokens already validly issued by the AS to the attacker may remain accepted at Resource Servers without early revocation controls.

**Deleting a key from JWKS does not guarantee all caches immediately stop trusting it**, and **rotating a client private key does not mean the Authorization Server's private signing key leaked**. The two key types belong to distinct trust domains and require scoped incident handling.

## 14. Client authentication does not automatically make access tokens proof-of-possession

A dangerous misconception: "Because the client signed a JWT with its private key at the token endpoint, only that client can use the returned access token."

That is **not automatically true**.

**`private_key_jwt`** proves client identity **during the token request**. If the AS returns a **Bearer access token**, anyone stealing the bearer token string can attempt calling APIs within its audience/scope/lifetime, even **without possessing the private key** used for initial client authentication.

| Mechanism | What does it protect? | Automatically binds the access token? |
|---|---|---|
| **private_key_jwt** | Client authentication to AS via JWT signature | **Not by default** |
| **mTLS client authentication** | Client authentication at AS via certificate | Not automatically, unless AS/RS configure mTLS token binding |
| **mTLS-bound access token** | Requires certificate proof when presenting token | Yes, when RS validates binding per profile |
| **DPoP-bound access token** | Requires signed proof with matching key per request | Yes, when AS issues and RS verifies proof/token binding per protocol |
| **Bearer JWT/opaque access token** | Credential to access Resource Server | Replayable by token holder without sender constraining |

If defending against replay of stolen access tokens is required, design **sender-constrained tokens** such as mTLS/DPoP where supported, alongside TTLs, audience, scope, secure storage, and monitoring. Never confuse **client assertion signing keys** with **AS JWT access-token signing keys** or **DPoP keys**; keys may differ and must follow protocol contracts.

## 15. Roles of JWTs, opaque tokens, claims, scope, and audience

After verifying `private_key_jwt`, the AS can issue an access token to `reports-worker` as either **JWT** or **opaque**:

### JWT access token for the Reports API

Illustrative payload:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "reports-worker",
  "aud": "reports-api",
  "client_id": "reports-worker",
  "scope": "reports:read",
  "iat": 1795400000,
  "exp": 1795400900,
  "jti": "access-example-572"
}
~~~

This JSON is **not a signed JWT** and is illustrative only. If using the **RFC 9068 JWT access token profile**, the token must comply with profile-mandated claims/headers, be signed by an AS key trusted by the RS, and be thoroughly validated by the Resource Server.

### Opaque access tokens

If the AS issues an opaque access token, the Reports API typically checks it via **OAuth 2.0 Token Introspection (RFC 7662)** or a trusted state source:

~~~json
{
  "active": true,
  "client_id": "reports-worker",
  "sub": "reports-worker",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1795400900
}
~~~

**`active=true`** is status metadata, **not a substitute** for checking audience, token type, and policy. HTTP 200 from introspection does not guarantee the token is active. The Resource Server must confirm the token was issued for its API, is an access token, is unexpired, and is authorized for the action.

### Why not use a JWT client assertion to call the API?

A JWT client assertion typically has **aud=token endpoint/AS**, not **reports-api**, and its purpose is **client authentication**. Even if validly signed with `reports-worker`'s private key, the Reports API must **reject it if presented as a Bearer access token**. Likewise, refresh tokens or OIDC ID tokens must never substitute for access tokens at a Resource Server.

**Scope `reports:read`** lets the API evaluate read access for reports, without automatically permitting reading all reports across all tenants. The Resource Server still verifies resource ownership, tenant, service roles/policies, and current state.

## 16. Multi-client, multi-tenant, and safe public key selection

An AS manages many OAuth clients, each potentially registering multiple public keys with **overlapping `kid` values**. Key selection must therefore start from **client registration** and trust config:

~~~text
reports-worker:
    kid=prod-key   -> public key A

billing-worker:
    kid=prod-key   -> public key B
~~~

If an assertion claims **iss=reports-worker** yet is signed with **billing-worker**'s private key, the AS must never pick **public key B** merely because `kid` matches. The signature must be verified using the key registered for **reports-worker**; mismatch must fail.

For tenants:

- If each tenant has a separate OAuth client, **client_id + key registration + allowed grant/scope/resource** must stay strictly separated.
- If multiple tenants share one service principal, the AS and Resource Server need a **tenant authorization contract** so a client with generic scopes cannot freely pick any tenant.
- A client assertion **is not proof of user consent or tenant membership**. Never let callers embed arbitrary **tenantId** claims in assertions to unlock access.
- Promoting a client from staging to production should never mean merely changing audience; use **separate registrations and key policies**.
- Public keys fetched from a registered JWKS must stay bound to the right client, never taking URLs from the **iss** claim or **jku** header freely.

If a system runs multiple Authorization Servers, clients must sign assertions targeting the **exact AS/token endpoint audience** for that call, rather than reusing a broadly scoped assertion. In federated or brokered setups, acceptance criteria for each AS/profile must be specified explicitly.

## 17. OAuth errors and fail-closed behavior

The token endpoint should return errors matching the cause without exposing private keys, assertions, or sensitive payloads.

| Case | Common error | Safe behavior |
|---|---|---|
| Client assertion invalid signature | **invalid_client** | Issue no token |
| Client uses unregistered algorithm | **invalid_client** or contract-appropriate error | Never fall back to weaker `alg` |
| `iss`/`sub` mismatch `client_id` | **invalid_client** | Do not authenticate client |
| `aud` wrong AS/token endpoint | **invalid_client** | Reject assertions meant for other recipients |
| Expired or missing `exp` | **invalid_client** | Issue no token |
| Reused `jti` in profile requiring replay detection | **invalid_client** | Reject, log security event |
| Disabled client or revoked key | **invalid_client** | Reject new JWTs from client/key |
| Client authenticated yet grant disallowed | **unauthorized_client** | Refuse token for that grant |
| Requested scope invalid/over-privileged | **invalid_scope** or reject/narrow per contract | No privilege escalation |
| Malformed form body or missing required param | **invalid_request** | Issue no token |
| JWKS or client registry unreachable securely | Appropriate dependency error, e.g., **5xx/503** | **Fail closed**, never trust unverified JWTs |

Example client authentication failure:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
~~~

The HTTP status is **contextual**; RFC 6749 specifies rules for **invalid_client**, including cases using Authorization headers and corresponding challenges. Do not assume every AS returns 401 for every `invalid_client`. With **invalid_scope** or **unauthorized_client**, the issue lies in permissions/grants, not necessarily failed private key verification.

Logs should capture **normalized/controlled `client_id`**, request ID, error code, safe internal key ID, and latency; never record **client_assertion**, access tokens, raw JWT payloads, or private keys. Claims from unverified assertions must never enter audit logs as authenticated identities.

## 18. Private key authentication test matrix

Tests must assert **no token is issued** on failure cases, not merely check HTTP status codes.

| ID | Case | Expected outcome |
|---|---|---|
| **S01** | JWT assertion validly signed with registered private key, valid `iss`/`sub`/`aud`/`exp`, fresh `jti`, permitted grant/scope | **Success**, issues access token with right audience |
| **S02** | Client switches from K1 to registered K2 during rotation | **Success** with K2 per policy |
| **S03** | Client uses `private_key_jwt` with AS-permitted `authorization_code` grant | Client auth succeeds; grant still verified separately |
| **F01** | JWT payload tampered after signing | Rejected for invalid signature |
| **F02** | JWT signed with private key outside client's registration | Rejected |
| **F03** | Assertion claims Client A's `iss` yet signed with Client B's key sharing `kid` | Rejected; never picks keys across clients |
| **F04** | Header `alg=none` | Rejected |
| **F05** | Header switches RS256 to HS256 when client registered RS256 only | Rejected; no algorithm confusion |
| **F06** | Header `jku` points to attacker's JWKS | Untrusted URL ignored; rejected unless verified by registered key |
| **F07** | `iss` does not equal `client_id` | Rejected |
| **F08** | `sub` does not equal `client_id` | Rejected |
| **F09** | `aud=reports-api` instead of expected token endpoint/AS audience | Rejected |
| **F10** | `exp` in the past | Rejected |
| **F11** | `exp` missing, wrong type, or TTL exceeds policy | Rejected |
| **F12** | `nbf` in the future or abnormal `iat` per policy | Rejected |
| **F13** | `jti` matches used value in replay cache | Rejected per replay policy |
| **F14** | Two AS instances concurrently receive identical assertion/`jti` | At most one accepted if one-time-`jti` policy applies |
| **F15** | Wrong or unsupported `client_assertion_type` | Rejected |
| **F16** | Client not permitted to use `private_key_jwt` | Rejected |
| **F17** | Valid client auth yet disallowed `client_credentials` grant | Grant rejected |
| **F18** | Valid client auth yet over-privileged `scope=payments:charge` | Out-of-policy scope not granted |
| **F19** | Client requests audience outside approved resource list | Rejected |
| **F20** | K1 revoked yet lingering in one AS node's JWKS cache | K1 rejected per trusted revocation mechanism |
| **F21** | JWT client assertion sent as Bearer to Reports API | Resource Server rejects wrong type/audience |
| **F22** | AS returns JWT/opaque access token, Reports API gets wrong issuer/audience | Resource Server rejects |
| **F23** | Debug logs/APM/tracing enabled at token endpoint | Zero raw assertions, private keys, or access tokens |
| **F24** | AS temporarily unable to reach registry or registered public key | Fails closed without issuing tokens |

### Highest-value test assertions

- **S01** must verify the actual issued token, issuer/audience/scope/lifetime, and authorization at the Resource Server.
- **F01–F06** prove the AS never trusts a JWT merely because headers/payloads parse or match an arbitrary public key.
- **F07–F12** prove client authentication claims are strictly enforced.
- **F13–F14** prove the replay cache/one-time semantics work across **multiple instances**, when implemented as policy.
- **F17–F19** prove **successful client authentication does not grant arbitrary permissions**.
- **F20/F23** validate incident response and credential hygiene, often missed in unit tests.

For negative tests, use **test keys and test clients**. Never paste production private keys or bearer tokens into web tools or CI artifacts just to test signature checks.

## 19. Practical scenario: reporting and billing

Suppose a platform has two confidential clients:

| Client | Public key registration | Granted permissions |
|---|---|---|
| **reports-worker** | K1, K2 across rotation lifecycle | `client_credentials`, `aud=reports-api`, `scope=reports:read` |
| **billing-worker** | B1 | `client_credentials`, `aud=payments-api`, `scope=payments:charge` |

### Scenario A — Reports worker obtains a valid token

`reports-worker` signs an assertion with K2, setting **iss=sub=reports-worker**, **aud=token endpoint**, **short exp**, fresh `jti`. The AS verifies K2 belongs to `reports-worker` and issues an access token **aud=reports-api, scope=reports:read**. Reports API validates the access token and report-read permissions.

### Scenario B — Right key used to request Billing permissions

`reports-worker` signs validly with K2 yet sends **scope=payments:charge** asking for a Payments API token. **The AS must reject or deny out-of-policy permissions**, even though client authentication passed. A private key proves client identity; it does not make the client an administrator of every API.

### Scenario C — Stolen JWT client assertion

An attacker retrieves assertion A1 from debug logs and replays it within its lifetime. If the AS maintains a `jti` replay cache and A1 was already used, the request is rejected. If the AS lacks such replay controls, **signatures and `exp` alone cannot block replay inside the validity window**; tighten TTLs, lock down telemetry, and adopt matching replay policies.

### Scenario D — Private key K1 compromised

Unlike losing one assertion, an attacker can **mint countless new assertions** validly signed with K1. You must **stop trusting K1 at the AS**, audit issued tokens, and address tokens still able to reach APIs. Waiting for current assertions to expire is futile because the attacker keeps signing fresh ones until K1 is revoked.

### Scenario E — Bearer access token leaked while private key stays safe

An attacker holding the access token can call Reports API while unexpired, despite lacking the key to sign new client assertions. **`private_key_jwt` does not automatically block bearer access token replay**. Combine short TTLs, tight scopes/audiences, log/storage protection, and sender constraints when appropriate.

## 20. Implementation and operations checklist

1. **Right purpose:** Private key used solely for **client authentication**, not confused with JWT assertion grants or access tokens?
2. **Right client type:** Can the client securely protect the private key and is it registered as a confidential client?
3. **Proper registration:** Does the AS store **client_id, auth method, signing algorithms, public keys/JWKS URI, grant types, scopes/resources** in trusted configuration?
4. **Right form request:** **`grant_type=client_credentials`** and **`client_assertion_type`** complete, sending a JWT assertion rather than the private key?
5. **JOSE:** Per-client `alg` allowlist, matching key type, `kid` resolved solely within registration, arbitrary `jku/x5u` rejected?
6. **JWT claims:** `iss`/`sub` equal `client_id`, `aud` matches AS, valid `exp`; `iat`/`nbf`/`jti` per profile/policy?
7. **Replay:** Short-lived assertions, fresh `jti`, and atomic one-time cache if required by anti-replay policy?
8. **TLS:** Token endpoint and public JWKS URI over TLS with proper certificate verification; sensitive requests/responses unlogged?
9. **Key custody:** Private key in KMS/HSM/secure store, never in source, images, logs, or CI artifacts?
10. **Rotation:** Supports adding K2, switching signers, verifying all instances, and removing K1 after transition?
11. **Compromise:** Immediate **key-disable path**, stale cache eviction, and revocation/mitigation for issued tokens?
12. **Grant policy:** Authenticated clients prevented from escalating scopes, audiences, or ungranted user permissions?
13. **Access tokens:** JWT/opaque access tokens issued by AS with matching issuer, audience, scope, TTL, and profile?
14. **Resource Server:** API checks signature/introspection, exact audience, scope, expiration, and resource policies; rejects client assertions/ID/refresh tokens?
15. **Sender-constraining:** If preventing bearer access token reuse is needed, do AS and RS support separate DPoP/mTLS token binding?
16. **Observability:** Auditing only safe reason codes/request IDs/key labels; zero assertions, private keys, tokens, or sensitive decoded payloads?
17. **Tests:** Covered positive, wrong key, wrong client, wrong `aud`, expired, replay/concurrency, `alg` confusion, key rotation, and secret leakage cases?
18. **Dependencies:** When unable to verify keys/registry/AS state, does the system **fail closed** instead of permitting?

## 21. Self-assessment questions

**1. How does private key authentication differ from the Client Credentials grant?** Private key authentication verifies **who the client is**; Client Credentials grant governs **the client requesting tokens under its own permissions**. They are often paired yet are distinct concepts.

**2. Does the client send its private key to the token endpoint?** No. The client signs a JWT assertion with its private key; the AS verifies it with the registered public key.

**3. Why are `iss` and `sub` of a client assertion usually equal to `client_id`?** Per RFC 7523 client authentication, the JWT is issued by and represents the authenticating OAuth client itself.

**4. Is a JWT client assertion's audience the Reports API or the Authorization Server?** The Authorization Server/token endpoint per contract. Only the access token subsequently issued by the AS carries the Reports API audience.

**5. Can the same JWT assertion be reused across multiple token requests?** No. Fresh short-lived assertions with unique `jti` values per request help prevent replay; the AS must track `jti` state if enforcing one-time use.

**6. Is a validly signed `private_key_jwt` enough for the AS to grant every scope?** No. The AS still checks client status, `grant_type`, allowed scopes, audience, and resource policy.

**7. Does `kid` prove a public key belongs to a client?** No. `kid` is only a lookup label; the AS must search exclusively within **that exact client's registered public keys**.

**8. Can the AS download a JWKS from `jku` inside the JWT assertion to verify it?** Not by default. Key sources must come from **trusted registration**, preventing attackers from supplying their own keys or URLs.

**9. Does `private_key_jwt` automatically make the returned access token replay-resistant?** No. If the access token is a bearer token, anyone holding it can attempt using it; Resource Server anti-replay requires separate mechanisms like sender constraining when appropriate.

**10. If a private key leaks, is waiting for the current assertion's `exp` enough?** No. An attacker can sign fresh assertions; the AS must untrust the exposed key and handle issued tokens per incident policy.

**Key takeaway:** **`private_key_jwt` lets confidential clients prove possession of a private signing key to the Authorization Server without transmitting the private key in token requests.** The AS must verify **the public key registered to the exact client, algorithm/signature, `iss=sub=client_id`, AS audience, lifetime, and replay policy** before evaluating **grant, scope, and resource** to issue an access token. Private keys must be properly protected, rotated, and revoked; returned access tokens still require Resource Server validation of **issuer, audience, lifetime, and resource permissions**, and stolen bearer tokens still require separate anti-replay defenses.
