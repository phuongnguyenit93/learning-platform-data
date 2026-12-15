# Do Not Encrypt Instead of Authorizing

A **Payments API** service receives an access token in **JWE** format. The service decrypts it cleanly, observes `sub=user-42` and `scope=orders:read`, and immediately allows `POST /payments/transfer`. The implementer explains: "The token was encrypted with Payments API's key; anyone without the key couldn't create the token, so no extra permission checks are needed."

That argument fails on two layers. First, **ability to decrypt** does not prove the token was **issued by a trusted Authorization Server**: in some JWE styles, anyone holding the recipient's **public encryption key** can build a valid ciphertext; the AEAD authentication tag confirms integrity only under that encryption key/context and does not manufacture an issuer signature. Second, **even a validly issued token** may **not target Payments API**, may lack `payments:write`, may be expired or revoked, or may belong to a user who does not own the source account.

**Do not encrypt instead of authorizing** is the principle of keeping three questions cleanly separated:

1. **Confidentiality:** Who may read token contents? → JWE encryption and decryption key control.
2. **Authenticity and token validity:** Did a trusted issuer emit the token, with the right purpose, audience, timestamps, and status? → JWS signature or an equivalent profile-defined origin authentication mechanism, plus claims/state checks.
3. **Authorization:** May the subject and client perform a **specific action on a specific resource** right now? → Resource Server scopes, policies, tenant, ownership, roles/attributes, and business rules.

The three questions are related, yet **none automatically replaces the other two**.

This lesson belongs to the **Token encryption** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. It connects token encryption with trust models, JWT/opaque tokens, access/refresh/ID tokens, OAuth 2.0/OIDC, scope, audience, claims, issuance, verification, storage, revocation, and preventing token theft or replay.

After this lesson, you will be able to explain precisely what JWE protects, design a **decrypt → verify provenance → validate token → evaluate authorization** pipeline, avoid confusing JWE with JWS, establish resource-level API policies, apply sender-constrained tokens when needed, and test cases where a valid encrypted token **still lacks permission**.

## 1. A Decryptable Token Can Still Be an Unauthorized Request

Suppose a retail system issues a JWT access token containing:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "client_id": "sales-web",
  "exp": 1795400900
}
~~~

This is an **illustrative payload**, not an actual signed token or ciphertext. The Authorization Server might sign and encrypt the token so **Orders API** can read it. An implementation flaw at **Payments API** could check only that the JWE decrypts with a shared key, then grant **money transfer** privileges despite:

- `aud=orders-api` not targeting Payments API.
- `scope=orders:read` not granting `payments:write`.
- No account ownership or transfer limit checks.
- `exp` potentially expired, or the grant already revoked.
- The token potentially being an **ID token** rather than an access token if handlers fail to distinguish profiles.

Another access-control failure: the access token is validly issued by AS for Payments API with `payments:read`, yet user-42 may view only account **A**. If the API checks `scope` alone and returns data for account **B**, that is **Broken Object Level Authorization (BOLA/IDOR)**. Token encryption **cannot fix this bug**.

**Core message:** JWE restricts who reads **claims**; the Resource Server must still prove the request has the **right subject, right client, right resource, right action, and right time**.

## 2. Distinguishing Four Protection Layers

| Layer | Question | Common Tools | If Missing |
|---|---|---|---|
| **Transport security** | Is data protected in transit between two endpoints? | TLS/HTTPS, certificate verification | Token eavesdropped or altered on the wire |
| **Confidentiality at token layer** | Who reads sensitive claims in the token outside transit? | JWE, key management | JWT payload readable by token holders |
| **Cryptographic integrity / issuer authenticity** | Was the token unaltered and from a trusted issuer? | JWS signature, or origin authentication per profile | Forged tokens or self-asserted claims accepted |
| **Authorization / lifecycle** | Does the token have enough privilege at request time? | Issuer/audience/type/time validation, scopes, ABAC/RBAC, consent, revocation | Valid tokens misused or overprivileged |

**TLS does not replace JWE:** HTTPS protects each connection hop, yet tokens can sit in logs, browser storage, queues, caches, or pass across services after TLS termination. JWE limits claim exposure when tokens are stored or forwarded.

**JWE does not replace TLS:** JWE does not protect every HTTP header, URL, cookie, endpoint identity, or request metadata; leaked bearer tokens can still be replayed even when ciphertext is unreadable.

**JWS does not encrypt payloads:** a compact signed JWT (`header.payload.signature`) is Base64URL-encoded, not ciphertext. Anyone holding the token can read the payload while unable to alter it with a valid signature.

**JWE does not replace JWS when issuer signatures are required:** AEAD integrity proves data was not altered unexpectedly in a ciphertext verified under the receiver's key; with recipient public-key encryption, **anyone with the public key can craft new ciphertexts**. Origin must be checked separately.

## 3. JWE Has Five Parts; JWS Typically Has Three

A common **JWS Compact Serialization**:

~~~text
BASE64URL(protected_header) .
BASE64URL(payload) .
BASE64URL(signature)
~~~

A **JWE Compact Serialization** has **five** parts:

~~~text
BASE64URL(protected_header) .
BASE64URL(encrypted_key) .
BASE64URL(iv) .
BASE64URL(ciphertext) .
BASE64URL(authentication_tag)
~~~

When using `alg=dir`, `encrypted_key` may be empty per JWE. Counting dots aids **initial syntax classification**, never proving a token is valid or authorized.

### Illustrative JWE Header

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "payments-encryption-2026-11",
  "cty": "JWT"
}
~~~

Where:

- `alg`: **content encryption key management/wrapping** algorithm (e.g., RSA-OAEP-256 or ECDH-ES per profile).
- `enc`: **authenticated content encryption** algorithm (e.g., A256GCM).
- `kid`: hint selecting a registered key matching recipient/issuer/key purpose; not authority to pick arbitrary keys.
- `cty=JWT`: indicates plaintext is a nested JWT per profile; **does not guarantee inner content is signed**.

**The JWE protected header is authenticated alongside ciphertext** in proper JWE usage, yet before decryption/authentication finishes, the application must never trust those fields. Even with a valid tag, headers never override **allowed `alg`/`enc`, recipient, token profile, and issuer policies**.

### JWT, JWS, and JWE Are Not Synonyms

| Situation | Confidentiality? | Issuer Signature? | Ready for API Authorization? |
|---|---|---|---|
| AS-signed JWS JWT | Payload readable | Yes if key/alg/issuer trusted and verified cleanly | **Not yet**; check claims/policy |
| JWE wrapping unsigned JSON claims | Yes for selected recipient | **Not by default** | **No** |
| JWE wrapping AS-signed JWS | Yes | Yes **after verifying inner JWS** | **Not yet**; check policy |
| Opaque token via introspection | No self-readable claims in string | Depends on AS model; usually no client-side JWS | **Not yet**; check active/aud/scope/policy |

**Not seeing claims because they are encrypted** does not make the claims true or permissions broader.

## 4. Confidentiality, Integrity, and Authenticity Must Not Collapse into One

JWE commonly uses **Authenticated Encryption with Associated Data (AEAD)**. When configured properly, the authentication tag catches unauthorized changes to ciphertext and protected header/AAD.

However, **"authentication" in AEAD does not always authenticate Authorization Server identity**:

1. If the recipient publishes a **public encryption key**, anyone knowing that public key can create a JWE addressed to the recipient. Successful decryption **does not prove who encrypted it**.
2. If sender and receiver share a **symmetric encryption key** under a protected profile, a valid tag can show the ciphertext came from **a key holder**. Yet that does not identify a **unique issuer** if multiple services share the key, and provides no non-repudiation.
3. If encrypt-then-transport is used **without signing**, any endpoint holding the recipient's public key can send self-asserted encrypted claims. The token stays "decryptable" yet untrustworthy as an access token.
4. Even when AS is the genuine source, **request authorization** still depends on resources, actions, tenants, grants, and current policy.

~~~mermaid
flowchart TD
    A["JWE decrypt + tag validation succeeds"] --> B{"Inner issuer authenticity verified?"}
    B -->|No| X["Reject; decryption is not issuer proof"]
    B -->|Yes| C{"Token claims & purpose valid?"}
    C -->|No| X
    C -->|Yes| D{"Audience/scope/client binding match?"}
    D -->|No| X
    D -->|Yes| E{"Current resource/tenant policy allows action?"}
    E -->|No| X
    E -->|Yes| F["Allow"]
~~~

**Never equate "decrypted cleanly" with "signature verified."** If a system picks an encryption-only profile relying on a symmetric key for trust, it must document **every key holder, authorized token issuers, and key-purpose boundaries** and verify that contract; never assume that behavior by default in OAuth/OIDC.

## 5. What Is Protected and Unprotected When Tokens Are Encrypted

Suppose a JWE access token contains:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "payments-api",
  "scope": "payments:read",
  "tenant_id": "tenant-a",
  "exp": 1795400900
}
~~~

**JWE hides claims from parties without the decryption key**, reducing exposure of subject/tenant/metadata when ciphertexts are observed. Yet:

| Threat | What Encryption Helps With | What Else Is Needed? |
|---|---|---|
| Third party reads claims from intercepted JWT | Hides claim contents | Key management and data minimization |
| Attacker tampers with ciphertext | AEAD tag detects tampering | Allowed algorithms, right recipient key, safe error handling |
| Attacker crafts new JWE with RS public key | **Does not prevent** self-encrypting ciphertexts | Issuer authenticity/JWS or profiled sender authentication |
| Attacker captures unexpired bearer JWE | **Does not stop verbatim replay** | TTL, sender constraint, audience/scope, revocation |
| Token has read scope when API needs write | **Does not solve** | Authorization policy |
| Token has audience for another API | **Does not solve** | Enforce `aud` |
| User removed from tenant | **Not automatically detected** | Current tenant membership/ABAC and revocation policy |
| Private decryption key leaks | Confidentiality compromised | Key custody, rotation, incident response |
| Token written into access logs | Claims stay hidden, yet ciphertext is bearer credential | Never log tokens; limit retention |

**Ciphertext remains a credential.** Encrypting claims does not make a token safe to expose in URLs, analytics, browser history, chat, screenshots, Redis keys, or error responses.

## 6. OAuth 2.0: Who Grants Authority, Who Protects Resources?

Core roles:

~~~mermaid
sequenceDiagram
    participant U as Resource Owner
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>AS: Authenticate/consent per flow
    C->>AS: Grant + client authentication/PKCE per policy
    AS->>AS: Evaluate grant, client, scope, audience
    AS-->>C: Access token (potentially JWE)
    C->>RS: Bearer access token + resource request
    RS->>RS: Decrypt, verify provenance, validate token
    RS->>RS: Scope + current object/tenant authorization
    RS-->>C: Allow or reject
~~~

- **Authorization Server (AS)**: issues tokens per grant/client/user policy, setting claims, lifetimes, audiences, and protection profiles.
- **Resource Server (RS)**: validates tokens against the issuer, confirms the token targets this API, and authorizes **the specific request**.
- **Client**: presents tokens to call resources; cannot self-authorize permissions by encrypting a payload.
- **Resource Owner/User**: may consent to access scopes; consent does not automatically grant access to every resource object.

**Holding a decryption key does not make a party an issuer.** Payments API holds a private key to decrypt JWEs addressed to itself; **it must never arbitrarily mint AS access tokens**.

### Scope Is Not Permission for Every Object

Having `scope=payments:read` means the client may query Payments API for authorized resources. It does not mean:

~~~text
payments:read  =>  read all transactions of all users
~~~

Rather:

~~~text
token is valid AND aud permits payments-api
AND scope includes payments:read
AND user/client can access requested account/transaction
AND current business policy permits request
~~~

A well-encrypted JWT checking only scope remains vulnerable to **BOLA and horizontal/vertical privilege escalation**.

## 7. Processing Order: Decrypt → Verify Provenance → Validate Claims → Authorize

For profiles requiring JWTs **both signed and encrypted**, a common pattern is **JWS inside JWE** (sign then encrypt).

~~~text
Authorization Server:
  claims
    -> create JWS / sign with AS private signing key
    -> encrypt JWS into JWE for Payments API public encryption key
    -> issue encrypted access token

Payments API:
  JWE decrypt with recipient private decryption key
    -> recover inner JWS
    -> JWS verify with AS public signing key from trust store/JWKS
    -> check iss/aud/exp/nbf/token type/scope
    -> check account/tenant/ownership/current policy
    -> allow or reject
~~~

### Distinguish Two Key Sets

| Key | Who Holds Private/Secret? | Used For |
|---|---|---|
| **AS signing private key** | AS/KMS signing service | Sign JWS so Resource Servers verify origin |
| **AS signing public key** | RS fetches from trusted JWKS | Verify AS signature; **does not decrypt** |
| **RS recipient decryption private key** | Authorized Payments API/key service | Decrypt JWEs sent to Payments API |
| **RS recipient encryption public key** | Obtained by AS via trusted registration | Encrypt JWEs for Payments API |
| **Symmetric content-encryption key (CEK)** | Generated/managed per JWE `alg`/`enc` | Encrypt content; does not inherently represent issuer |

**Never use one key for everything** just to reduce config files. Signing, encryption, DPoP sender proofs, and mTLS client authentication belong to distinct trust domains.

### JWS-Only, JWE-Only, and Nested JWT

There is no rule that *every* access token must use JWE or nested JWT. Design follows **token profile and AS–RS contract**:

- **JWS-only JWT** usually suffices when claims are non-sensitive, integrity/authenticity are needed, and RS verifies offline.
- **JWE** helps when claims require recipient confidentiality and architecture supports encryption key distribution.
- **Nested JWS-in-JWE** helps when both confidentiality and issuer signatures are needed.
- **Opaque tokens + introspection** avoid distributing self-contained claims and give AS centralized state checks; still require token-leak prevention and permission checks.

**Never implement nested JWTs by guesswork.** JOSE/JWT libraries must enforce exact profiles, header/claim layers, allowed algorithms, and decrypt/verify errors.

## 8. JWT Access Tokens, ID Tokens, and Refresh Tokens Are Not Interchangeable

| Type | Primary Consumer | What Must Be Understood When Encrypted |
|---|---|---|
| **Access token (AT)** | Resource Server validates, client presents to call APIs | JWE does not replace checking `aud`, `scope`, `exp`, type, and resource policy |
| **Refresh token (RT)** | Authorization Server token endpoint | Never accepted as Bearer access token; needs client/grant binding, rotation/revocation |
| **OIDC ID token** | Relying Party/client confirming authentication outcome | Even an encrypted ID token is not an API access token |
| **Authorization code** | Token endpoint exchanges code via client/redirect/PKCE binding | Never accepted as bearer token; short-lived/single-use |
| **Opaque access token** | RS calls AS introspection or trusted state service | Need not be JWE; AS manages active/claims per policy |
| **DPoP proof JWT** | Proves sender holds key when using bound AT | Not an access token and grants no permissions alone |

An **encrypted ID token** can carry `sub` and `aud=shop-web-client`, cleanly decrypted and verified by RP. If Payments API accepts it as Bearer because "decryption succeeded," that is **token substitution/confusion**: wrong audience and token purpose even with the right issuer.

**Never determine token type merely by "having five JWE parts."** Encryption format does not semantically distinguish access, ID, and refresh tokens. Profiles must define outer/inner headers, claims, and permitted endpoints.

## 9. Audience and Recipient Encryption Keys Are Two Separate Constraints

A JWE encrypted with **Payments API's** public key can decrypt at Payments API. Yet does `aud` actually say **payments-api**? The answer must come from **trusted claims and the AS–RS contract**, not from which public key was used.

Example:

~~~text
JWE recipient key = payments-api encryption key
inner JWT aud = orders-api
inner JWT scope = orders:read

Decrypt = OK
Issuer JWS signature = OK (assuming signed by AS)
Audience = WRONG
Decision = REJECT
~~~

The same holds when **multiple Resource Servers share a decryption key**. Sharing a decryption key between Payments and Orders never proves a token is meant for both.

### Tenant/Context Isolation

With multiple tenants/issuers:

1. Determine trusted issuer/profile **from configuration**, never auto-discovering URLs from unverified tokens.
2. Select decryption keys by governed **recipient/tenant registration**, never a global `kid`.
3. After decrypting, verify issuer signature and `iss` against allowlist.
4. Check `aud` and token purpose.
5. Check **tenant membership and object rights** per current policy.
6. Never cache authorization decisions across tenants/objects solely from the encrypted token.

**Decrypting within a tenant does not authorize access to that tenant.** Valid tokens belonging to a different account must still be denied.

## 10. Claims Can Be Forged If Decrypted Plaintext Is Trusted Directly

Especially with JWE using **public-key encryption**, an attacker knows the public key and can encrypt arbitrary JSON for the recipient:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "admin-user",
  "aud": "payments-api",
  "scope": "payments:write",
  "exp": 1895400900
}
~~~

If an app treats this plaintext as an **issuer-signed access token** merely because the AEAD tag passed, it accepts **completely forged claims**. An attacker-written `iss` inside the payload **proves nothing about the issuer**.

### Public-Key Encryption Does Not Prove Who Encrypted

~~~mermaid
sequenceDiagram
    participant X as Attacker
    participant K as Public encryption key of Payments
    participant RS as Payments API
    X->>K: Obtain published/registered public key
    X->>X: Craft forged admin/high-scope claims
    X->>X: Encrypt into syntactically & AEAD-valid JWE
    X->>RS: Send self-crafted JWE
    RS->>RS: Decrypt & verify AEAD tag OK
    alt Trust plaintext directly
        RS-->>X: Risk of unauthorized privilege grant
    else Check issuer signature / trusted origin then policy
        RS-->>X: Reject lacking AS origin proof
    end
~~~

This **illustrates a verifier bug** when accepting JWE-only credentials without issuer authentication. It does not mean JWE cryptography was broken: algorithms worked fine; **the flaw lies in the application trust model**.

### Where Must Claims Come From?

- From a **JWS JWT verified against a trusted issuer's signing key** (when profile mandates signed tokens).
- Or from an **authenticated AS status/info source**, e.g., an introspection response for the exact caller/issuer.
- Or from an **encryption-only protocol with an explicit alternative origin authentication/binding mechanism**; never assumed in general OAuth access-token handling.

**Never derive permissions from raw JSON simply because it parsed inside a JWE.**

## 11. Scope, Roles, and Claims Do Not Replace Per-Object Authorization

**Scope** typically describes what an OAuth client may request from a Resource Server. It rarely captures fine-grained user rights over individual business records.

Suppose a token is properly issued and protected by AS via JWS-in-JWE:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "client_id": "finance-bff",
  "aud": "payments-api",
  "scope": "payments:read payments:write",
  "tenant_id": "tenant-a",
  "exp": 1795400900
}
~~~

Client calls:

~~~http
POST /accounts/account-B/transfers HTTP/1.1
Host: payments.example.org
Authorization: Bearer <encrypted-access-token>
Content-Type: application/json

{"to_account":"account-C","amount":500}
~~~

Suppose **account-B belongs to tenant-B**, while the token belongs only to **tenant-A**. Even though decryption, issuer signature, `exp`, `aud`, and scope all pass, Payments API must **reject** because ownership or tenant boundaries fail.

### A Complete Authorization Decision

\[
\text{ALLOW} =
\text{ValidToken}
\land \text{CorrectAudience}
\land \text{RequiredScope}
\land \text{CurrentSubjectPolicy}
\land \text{ObjectAccess}
\land \text{BusinessConstraints}
\]

Where **ValidToken** covers origin/integrity, token purpose, time, and status per profile; **ObjectAccess** and **BusinessConstraints** evaluate current business data.

| Condition | Example | Decision Source |
|---|---|---|
| Token purpose | Access token, not ID token | AS–RS profile |
| Issuer | `https://auth.example.org` on allowlist | Trusted AS config |
| Audience | `payments-api` | Resource Server contract |
| Scope | `payments:write` | Verified claims, policy mapping |
| Subject/client | User-42, finance-bff permitted to call API | Token claims + current policy |
| Tenant membership | Is User-42 still in tenant-A? | Trusted identity/tenant authority |
| Object ownership | Does Account-B belong to tenant-A/authorized user? | Business database |
| Business constraints | Limits, account status, dual approval | Rules engine / transaction state |

### RBAC/ABAC and Stale Claims

Self-contained JWTs capture **roles** or **groups** at issuance time. If an admin removes the **treasurer** role afterward, JWE still decrypts cleanly, signatures remain valid, and claims keep holding the stale role until expiry or revocation. For high-risk actions, check **current authorization policy**, grant epochs/denylists, or use short token lifetimes meeting approved freshness SLOs.

**Encryption hides role/group claims from unauthorized holders; it never keeps that information up to date.**

## 12. Expiration, Not-Before, and Revocation Still Apply

A properly JWE-encrypted token does not invalidate itself when stale; RS must actively enforce:

- **`exp`**: reject expired tokens.
- **`nbf`** when present and applicable: reject before active time.
- **`iat`** and reasonable lifetime per profile/risk policy when needed.
- **Grant/client/user status**: is the token still permitted by AS/RS policy or disabled?
- **`jti` / token identifier**: used for denylisting/replay detection when architecture requires, without assuming every JWT must persist `jti`.
- **Issuer/audience/type/scope**: still mandatory after successful decryption.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: JWE access token
    RS->>RS: Decrypt + verify inner issuer signature
    RS->>RS: Claims exp/nbf/aud/scope pass
    RS->>RS: Check current policy/denied grants if required
    RS-->>C: Allow if authorized
    Note over AS: AS revokes token or grant
    C->>RS: Replay same JWE
    RS->>RS: Crypto layer may still pass
    RS->>RS: Revocation/current policy must block
    RS-->>C: Reject per revocation policy
~~~

**Revocation does not mutate ciphertext.** When AS revokes a refresh token, it blocks obtaining new tokens; already-issued access tokens may stay valid depending on policy. With offline JWT verification, RS will not observe early revocation without fresh state.

### RFC 7009 and RFC 7662

- **RFC 7009 (Token Revocation):** client asks AS to revoke a token; not a JWE decryption endpoint.
- **RFC 7662 (Token Introspection):** authorized RS/caller queries AS for token state/metadata; `active=true/false` does not replace resource permissions.
- **JWE:** hides token contents from parties without the decryption key; does not carry live revocation state.

If RS caches `active=true` too long, revoked tokens remain usable during the stale window. **Encrypting/decrypting does not make caches fresher.** Sensitive APIs need bounded TTLs, invalidation, and/or fresh state sources matching freshness SLOs.

## 13. Encrypting Bearer Tokens Does Not Stop Theft or Replay

Bearer tokens follow the rule that **anyone presenting a valid token can attempt to use it**. An attacker holding an intact copy of **JWE ciphertext** generally **needs no decryption** to replay the token.

~~~text
Attacker finds JWE bearer token T in a log.

T is ciphertext; attacker cannot see sub/scope/tenant.

However:
  attacker -> POST API
  Authorization: Bearer T

RS decrypts T itself and checks privileges for subject inside T.
If T is valid and not sender-constrained:
  attacker can be treated as legitimate token holder.
~~~

Key takeaway:

| Defense | Protects | Does Not Protect |
|---|---|---|
| JWE | Limits claim exposure inside token | Does not stop verbatim ciphertext replay |
| TLS | Protects over authenticated transit | Does not stop token leaks from logs/client storage |
| Short-lived AT | Limits exposure window if leaked | Does not stop attacker using before `exp` |
| Narrow audience/scope | Limits reachable APIs/actions | Does not stop abuse within granted privileges |
| DPoP/mTLS sender-constrained AT | Requires possession proof/channel per profile | Requires AS/RS verifying `cnf` and proof properly |
| Revocation/denylist/introspection | Cuts off token after state change when implemented | Does not guarantee zero latency at every RS |
| Secure storage/redaction | Reduces token theft risk | Does not replace token validation/authorization |

### Sender-Constrained Tokens

With DPoP, an access token binds to a client's JWK thumbprint; RS verifies the **DPoP proof** for method/URI/token, timestamp, and nonce/`jti` per profile. With mTLS-bound tokens, RS verifies certificate binding.

**The DPoP sender key differs from AS's JWT signing key and RS's JWE decryption key.** Never skip sender proofs merely because the token decrypted; the proof must bind to the **current request**.

**Never keep bearer JWEs in logs or analytics** claiming "nobody can read claims": the ciphertext string itself suffices as an API credential.

## 14. Key Management: Encryption Keys, Signing Keys, and Usage Rights

A signed-then-encrypted JWT architecture maintains at least two independent key lifecycles:

~~~text
Authorization Server / Signing Service:
  AS private signing key -> signs inner JWS
  AS public signing key  -> trusted issuer JWKS for RS verify

Payments API / Recipient:
  Payments public encryption key -> AS uses to encrypt outer JWE
  Payments private decryption key -> RS/KMS uses to decrypt
~~~

**Never turn AS signing JWKS directly into recipient encryption JWKS.** Both may use JWK/JWKS format with `use=sig` or `use=enc`, yet trust origin, owner, purpose, access permissions, and rotation differ.

| Key | Keep Secret? | Permitted Action | If Compromised |
|---|---|---|---|
| AS signing private key | **Yes** | Sign tokens per issuance policy | Attacker can forge AS tokens |
| AS signing public key | No | Verify issuer signature | Cannot sign tokens |
| RS decryption private key | **Yes** | Decrypt tokens addressed to RS | Historical/current claims encrypted to this key risk exposure; assess timeframe/scope |
| RS encryption public key | No | Encrypt tokens for RS | **Does not prove sender is AS** |
| Symmetric encryption key/CEK | **Yes** | Encrypt/decrypt per JWE profile | Loss of confidentiality; possible loss of authenticity in symmetric schemes |
| DPoP sender private key | **Yes, at client** | Sign proof of possession | Attacker can impersonate sender if also holding token |

### Least Privilege and KMS/HSM

- Only the AS token issuer may **sign** JWTs; never distribute signing private keys across RSs.
- Only the legitimate RS/recipient may **decrypt** its tokens; partition key permissions by environment/tenant.
- AS uses registered/approved public encryption keys for the exact RS, never fetched arbitrarily from client HTTP requests.
- KMS/HSM helps enforce key custody, auditing, and export limits, yet **decrypt permission** must still be restricted. A service allowed to decrypt is not automatically allowed to **authorize API requests**.
- Never share **the same key material** across encryption, HMAC JWTs, cache HMAC fingerprints, and DPoP in an app just for admin convenience.

### Rotating Recipient Encryption Keys

~~~text
Phase A: RS holds private key D1; AS knows public E1.
Phase B: RS provisions D2, publishes E2 via trusted registration.
Phase C: AS begins encrypting new JWEs to E2; RS retains D1+D2
         long enough to decrypt valid previously issued tokens.
Phase D: After all old JWEs needing support expire/retire,
         RS disables D1 and destroys/archives per policy.
~~~

**When a decryption key is compromised**, you may need to **retire D1 early and reissue tokens** instead of waiting out a scheduled overlap. If old JWE ciphertexts were captured and the private key leaks later, decryptability of historical data depends on algorithm/protocol, CEK/key agreement, and key protection; never claim every JWE offers PFS.

## 15. JWE Algorithms: Allow Only Controlled Profiles

JOSE/JWE distinguishes:

- **`alg`**: key management or exchange for the content-encryption key.
- **`enc`**: content encryption and integrity checking algorithm.
- **`kid`**: key ID of the **recipient encryption key** in JWE context (not automatically an issuer signing key).

Illustrative policy example:

~~~yaml
acceptedEncryptedTokenProfile:
  expectedIssuer: "https://auth.example.org"
  expectedAudience: "payments-api"
  tokenPurpose: "oauth_access_token"
  outerJwe:
    acceptedKeyManagementAlgorithms: ["RSA-OAEP-256"]
    acceptedContentEncryptionAlgorithms: ["A256GCM"]
    decryptionKeyOwner: "payments-api"
  innerJws:
    required: true
    acceptedSignatureAlgorithms: ["RS256"]
    signingKeySource: "trusted-issuer-jwks"
  rejectUnknownIssuer: true
  rejectUntrustedKeyUrls: true
  rejectUnsecuredJwt: true
~~~

**This is a hypothetical policy**, not a default OAuth or library profile. A system may adopt ECDH-ES and other content algorithms if supported and reviewed. Never let token headers dictate which algorithms are accepted.

### Pitfalls to Avoid

1. **Disallow `alg=none`** in flows needing issuer signatures on inner JWS.
2. Do not accept **RSA1_5** solely for legacy compatibility when modern policy disallows it; favor configurations mitigating padding-oracle risks.
3. Never arbitrarily accept `dir` with a symmetric key "borrowed" from another system when contract mandates public-key encryption.
4. Never enable `zip`/compression for tokens mixing secrets with attacker-chosen data without evaluating side channels/size; block decompression bombs.
5. Never skip **IV uniqueness/non-reuse** checks per algorithm if the app encrypts itself; use JOSE/AEAD libraries generating IV/CEK safely.
6. Never trust unverified JWE headers `jku`, `jwk`, `x5u` directly as key sources.
7. Never use encryption keys to verify JWS signatures just because `kid` collides.
8. Never hand-roll AES-GCM tag checking or padding logic; use maintained cryptographic libraries.

**Using the right crypto algorithms is insufficient**: validate contents per profile, issuer, and API permissions.

## 16. Storage, Transport, and Logging: Ciphertext Is Not Harmless Data

JWE tokens remain **bearer credentials** in many designs. Even with unreadable claims, **token strings** and **key material** require strict storage policies:

| Where Tokens Appear | Common Mistake | Safe Practice |
|---|---|---|
| HTTP access logs | Logging raw `Authorization` | Redact header prior to logging |
| APM/tracing | Capturing full request/response bodies containing tokens | Sanitize sensitive fields, allowlist fields |
| Browser URL | `?token=<JWE>` | Never pass AT/RT in URLs |
| SPA storage | Long-lived RT/AT storage ignoring XSS | Use BFF or appropriate storage/rotation mechanics |
| Redis keys | Using raw token as cache key | HMAC fingerprint namespaced by issuer/RS |
| Message brokers | Putting raw AT in long-lived payloads | Avoid shipping credentials; use audience-bound tokens/profiled identity context |
| Error responses | Returning plaintext claims on decrypt error | Return generic error, zero secret leaks |
| KMS audit | Recording raw ciphertext/CEK or decrypted output | Audit key ID, actor, action, reason, never raw sensitive data |

### TLS Remains Mandatory

Token encryption does not replace **server authentication** and request protection via TLS. An attacker could modify request method/path/body or capture JWEs on unencrypted links. When signatures/PoP do not bind method/path, an attacker can replay a stolen bearer token to invoke different endpoints within its granted scope.

### Data Minimization

If an API needs only `sub`, `aud`, `scope`, and expiry, never stuff national IDs, addresses, bank details, or health records into tokens claiming "it's JWE so it's safe." RSs holding decryption keys, admins/operators with decrypt access, and archived ciphertext copies all remain risk surfaces. **Not embedding sensitive data is stronger protection than encrypting and distributing it widely.**

## 17. Fail-Closed Error Handling for Decryption and Verification

A Resource Server may encounter:

- Malformed JWE ciphertext, missing segments, or oversized tokens.
- Protected header requesting disallowed `alg` or `enc`.
- Key `kid` not belonging to registered recipient.
- Invalid AEAD tag, decryption failure.
- Missing inner JWS or invalid signature.
- Wrong issuer, audience, expiry, token type, or scope.
- Denied by object/tenant policy.
- Transient KMS/decryption service error.

**Never let any of these become Allow.** Distinguish **invalid token** from **infrastructure unable to verify token** when picking HTTP responses; yet neither **executes the protected operation**.

~~~mermaid
flowchart TD
    A["Receive encrypted access token"] --> B{"Valid profile/format/header?"}
    B -->|No| X["Reject - token invalid"]
    B -->|Yes| C{"KMS/key available and permitted?"}
    C -->|No| Y["Fail closed - dependency error"]
    C -->|Yes| D{"JWE decrypt + AEAD verify?"}
    D -->|No| X
    D -->|Yes| E{"Inner issuer signature/provenance valid?"}
    E -->|No| X
    E -->|Yes| F{"Time, type, iss, aud, scope valid?"}
    F -->|No| X
    F -->|Yes| G{"Current resource authorization allows?"}
    G -->|No| Z["Reject - insufficient rights"]
    G -->|Yes| H["Allow"]
~~~

### Watch Out for Error Oracles

Never expose messages like **"IV valid yet tag wrong at byte 7,"** **"which decryption key is active,"** or **"decrypt OK, user-42 belongs to tenant-B"** to unauthenticated callers. Internal error differentiation aids operations, yet public error bodies should reveal minimal info and omit raw tokens, plaintext claims, or sensitive key identifiers.

**Never create a fallback like "if decrypt fails, parse token as plaintext JWT and trust claims"** unless the system deliberately configures distinct token profiles with independent validation pipelines and zero trust downgrade.

## 18. HTTP: Valid Encrypted Token Yet Insufficient Permissions

### Missing Scope Case

~~~http
POST /payments/transfer HTTP/1.1
Host: payments.example.org
Authorization: Bearer <encrypted-jwe-access-token>
Content-Type: application/json

{"from":"account-A","to":"account-B","amount":500}
~~~

After decrypting and verifying the issuer signature, Resource Server receives:

~~~json
{
  "aud": "payments-api",
  "scope": "payments:read",
  "sub": "user-42"
}
~~~

**Must deny** an operation needing `payments:write`. Per OAuth Bearer rules (RFC 6750), insufficient scope can return **403 Forbidden** with an `insufficient_scope` challenge when appropriate:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="payments:write"
Cache-Control: no-store
~~~

Illustrative header example; never include account details, plaintext JWTs, or key secrets in error responses.

### Unauthenticated Issuer Case

A JWE crafted by an attacker using the public encryption key yet **lacking a valid inner JWS** must be rejected during validation. Depending on framework, an API may return:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

**Never return 403 after skipping the issuer signature** simply because the self-declared scope looked sufficient: the token is not even valid enough to enter authorization.

### Valid Token Yet Wrong Account Case

If `scope=payments:write` passes yet user-42 lacks access to account-B, the API must deny per **resource-level authorization policy**, typically **403** or **404** when hiding resource existence is part of policy. Never let an encryption claim or recipient key replace ownership checks.

## 19. Java: Illustrating the Decrypt, Verify, Authorize Pipeline

The Java snippet below is **architectural pseudocode**, not a copy-paste JOSE implementation for production. Assumed interfaces are supplied by your application/framework:

~~~java
public final class ProtectedPaymentsAuthorization {
    private final TrustedIssuerRegistry issuers;
    private final TrustedRecipientKeyStore decryptionKeys;
    private final JoseVerifier jose;
    private final CurrentPolicyService policy;
    private final Clock clock;

    public AuthorizationDecision authorize(
            String compactJwe,
            PaymentOperation operation,
            RequestContext request
    ) {
        // Never decode payload and trust claims.
        // Issuer/recipient configuration comes from trusted deployment context.
        TrustedTokenProfile profile =
                issuers.profileFor(request.apiId(), request.tenantContext());

        if (!profile.acceptsJweInput(compactJwe)) {
            return AuthorizationDecision.rejectInvalidToken();
        }

        RecipientKey recipient = decryptionKeys.forConfiguredRecipient(
                profile.recipientId()
        );
        // Nested JWE/JWS verification must check alg/enc/kid, AEAD tag,
        // and inner JWS signature against pinned issuer signing keys.
        VerifiedJwt claims = jose.decryptAndVerifySignedJwt(
                compactJwe, recipient, profile.allowedJoseAlgorithms(),
                profile.trustedIssuerSigningKeys()
        );
        if (claims == null || !claims.isAccessToken()
                || !claims.issuerEquals(profile.issuer())
                || !claims.audienceContains("payments-api")
                || !claims.isWithinTimeWindow(clock.instant())
                || !claims.hasScope(operation.requiredScope())) {
            return AuthorizationDecision.rejectInvalidOrInsufficient();
        }

        // Only now check authorization for the concrete action.
        if (!policy.canPerform(
                claims.subject(),
                claims.clientId(),
                request.tenantContext(),
                operation.accountId(),
                operation.action(),
                operation.amount())) {
            return AuthorizationDecision.deny();
        }
        return AuthorizationDecision.allow();
    }
}
~~~

**These interfaces do not ship built-in**; they demonstrate logical ordering. Implementers need a maintained JOSE library supporting JWE/JWS, fail-closed exception handling, `SecurityFilterChain`/middleware wiring, authentication/authorization contexts, and real issuer/recipient key registration.

### Invariants to Check During Code Review

1. `claims` is constructed **only after both JWE authentication/decryption and inner issuer signature verification succeed** per profile.
2. Never let untrusted `request.tenantContext()` pick arbitrary issuer/recipient keys. Trust mappings must be pre-approved; token tenant claims must be validated and re-bound.
3. `hasScope` never replaces `policy.canPerform`.
4. KMS errors, missing keys, parse errors, or unknown issuers must **reject**, never falling back to plaintext.
5. For sender-constrained tokens, check **DPoP/mTLS proofs** on the request; the snippet omits that step.
6. When an API requires revocation freshness, `isWithinTimeWindow` does not replace checking grant/revocation state.
7. Never write tokens or decrypted claims into logs inside exception handlers.

**Keep authorization at the Resource Server** even when AS checked the grant at issuance. Account privileges, limits, tenant memberships, and resource states can change after the token is minted.

## 20. Java: Policy-Level Separation of Scope from Object Rights

A clean policy interface:

~~~java
public interface PaymentAccessPolicy {
    boolean canWriteAccount(
            String subjectId,
            String clientId,
            String tenantId,
            String accountId,
            long transferAmountMinorUnits
    );
}

public final class TransferAuthorization {
    private final PaymentAccessPolicy currentPolicy;

    public TransferAuthorization(PaymentAccessPolicy currentPolicy) {
        this.currentPolicy = currentPolicy;
    }

    public boolean mayTransfer(
            VerifiedJwtToken token,
            String requestedTenantId,
            String sourceAccount,
            long amountMinorUnits
    ) {
        if (!token.isValidAccessTokenFor("payments-api")
                || !token.hasScope("payments:write")) {
            return false;
        }
        return currentPolicy.canWriteAccount(
                token.subject(),
                token.clientId(),
                requestedTenantId,
                sourceAccount,
                amountMinorUnits
        );
    }
}
~~~

`VerifiedJwtToken` is a value type **constructed solely after trusted cryptographic/token validation**, never from unverified JSON decoding. `PaymentAccessPolicy` must verify tenant membership, ownership, account status, and limits against authoritative business data with proper transactions/locking for asset-moving operations.

**Using `amountMinorUnits` (e.g., cents) instead of floating-point numbers** illustrates avoiding numeric representation bugs; while unrelated to JWE itself, it highlights how real authorization hinges on **amount**, object, time, and business data rather than token claims alone.

## 21. Spring Security: Do Not Confuse JWS JWT Support with Nested JWE Support

Frameworks like Spring Security Resource Server ship built-in validation for **signed JWT access tokens** via issuer JWKS public keys and mapping claims to authorities. Yet that **does not mean** a `JwtDecoder` configured for JWS automatically supports **JWE compact serialization** or nested JWE/JWS.

### Distinguishing the Right Adapter

~~~text
JWS-only token:
  Bearer JWT
    -> trusted JwtDecoder / JWS verification
    -> claims validators
    -> authorization manager / policy

JWE containing signed JWT:
  Bearer JWE
    -> custom JWE processor / JOSE library configured for recipient
    -> decryption + authenticated tag validation
    -> trusted inner JWS verifier
    -> JWT claims/profile validators
    -> authorization manager / policy
~~~

A common bug is thinking **"because Spring has JWT support, just Base64URL-decode the JWE segments and map claims to authorities."** With JWE, ciphertext is not trustworthy JSON claims, and inner JWS must be verified post-decryption. Use a **maintained adapter/profile** instead of bypassing signatures when framework defaults lack JWE support.

### Mapping Claims to Authorities Is Not Final Authorization

Suppose once the token is fully verified, the framework maps `scope=payments:write` to authority `SCOPE_payments:write`. A rule:

~~~java
// Illustrative Spring Security method security.
@PreAuthorize("hasAuthority('SCOPE_payments:write')")
public void transfer(TransferRequest request) {
    paymentService.transfer(request);
}
~~~

This rule **checks only coarse functional privilege**. It does not prove:

- Subject owns **sourceAccount**.
- Request matches the right tenant.
- Amount lies within limits with required approvals.
- Account is not frozen/closed.
- Current user/role state still permits the action post-issuance.

Enforce policy **in the service/authorization manager** using authenticated principal, tenant, account ID, and business context prior to committing transactions. Never let the client supply `canTransfer=true` in the payload.

### Never Blindly Promote Claims to Roles

~~~text
Dangerous:
  any token claim "role":"ADMIN"
  -> authority ROLE_ADMIN
  -> allow privileged operations

Safe:
  verified token issuer/type/audience
  -> map scope/role per AS–RS contract
  -> current authorization policy if needed
  -> object-level checks
~~~

A role claim from another issuer or an ID token for another audience must never grant API permissions even if the library decodes/decrypts cleanly.

## 22. Gateways, BFFs, and Microservices: Decryption Boundary Is Not Authorization Boundary

In distributed systems, a gateway may decrypt JWE upfront and pass user context to internal services. That avoids distributing private decryption keys to every service, yet creates a new trust boundary.

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|Bearer JWE| G["API Gateway: decrypt + verify"]
    G -->|trusted auth context| O["Orders Service"]
    G -->|trusted auth context| P["Payments Service"]
    O --> A["Order policy + ownership"]
    P --> B["Payment policy + limits"]
~~~

### Problem If Passing Self-Asserted Headers Only

~~~http
X-User-Id: user-42
X-Scope: payments:write
X-Tenant-Id: tenant-a
~~~

If Payments Service trusts those headers **on every request** without guaranteeing only the trusted gateway produced them, clients can bypass the gateway or spoof headers to escalate privileges.

Defenses:

1. Gateway must **strip/overwrite identity headers** coming from clients, never forwarding raw `X-User-Id`.
2. Backends accept identity context solely over **authenticated internal channels/protocols** like mTLS and trusted network identities; never rely on "being on a private network" alone.
3. Optionally issue a separate **short-lived internal signed assertion** with explicit audience and purpose, which the service also verifies and authorizes.
4. Every service **still checks object-level authorization**, never granting access to all orders/payments merely because the gateway decrypted the token.
5. When one service calls another, use token exchange/delegation or audience-bound tokens per profile; **never forward the exact same bearer token blindly across all APIs**.

**Gateway authentication ends at one trust boundary; resource authorization stays with the service executing business logic.** Edge JWE encryption does not automatically distribute fine-grained permissions to downstream microservices.

### Never Dump Plaintext Claims into Queues Arbitrarily

Decrypting tokens at the gateway and dumping all plaintext claims into Kafka/queues defeats the original confidentiality goal. If workers need identity context, pass only **verified minimal information** scoped to the exact job/tenant/action, using envelope encryption/ACL/retention for sensitive fields. Never pass raw bearer tokens unless delegation contracts demand it and recipients are authorized to hold credentials.

## 23. Caching: Optimizing Decryption Must Not Cache Allow Indefinitely

JWE decryption and JWS verification cost CPU and KMS round trips. An app may cache verification outcomes:

~~~text
cache[HMAC(cacheKeySecret, encryptedToken)] = {
  verifiedIssuer: "https://auth.example.org",
  subject: "user-42",
  audience: "payments-api",
  scope: ["payments:read"],
  exp: ...
}
~~~

**This cache stores verified token evidence**, and must never store **"user-42 can transfer from account-B"** as a blanket flag across requests.

### Positive Cache Risks

| Cache Kind | What May Be Cached? | Key Limits |
|---|---|---|
| Decryption key handle / KMS metadata | Key IDs, trust config per policy | Rotation, emergency compromise, key usage permissions |
| Verified JWT metadata | Claims from decrypted/verified token | Never exceed `exp`, issuer/audience/type binding, or revocation freshness |
| Introspection `active=true` | AS status at a point in time | Short hard TTL per policy, invalidate on revoke, non-sliding |
| Authorization decision | Rights on specific action/object/tenant | Only when key captures full context with proper policy invalidation |
| User role/group membership | Current membership state | Cache per separate freshness SLO; JWT encryption does not keep this fresh |

Revoking a token does not "corrupt its ciphertext." If a cache still serves **verified=true** and skips checking revocation status, the revoked token stays usable. Systems must enforce:

- **Fixed TTL** on cached positive token states.
- Check `exp` on every request; never use stale expired entries.
- Namespace cache keys by issuer, RS audience, token purpose, and HMAC token fingerprint.
- Never cache broad `allow` entries by subject/scope across multiple objects.
- On key compromise, **invalidate cached key trust and verified token evidence** so data verified by a distrusted signing key is purged.
- KMS outages must never fall back to **trust any claims** or keys outside policy.

### Pre-Decrypted Token Caching

Storing plaintext claims inside shared Redis creates a new exposure point for data JWE originally hid from intermediate infrastructure. Consider **in-memory caches within the trusted boundary**, TTL/ACLs, encryption at rest, and data minimization. **Encrypting tokens in transit never guarantees decrypted claims stay secret if the app logs or caches them insecurely.**

## 24. When a Signing Key or Decryption Key Is Compromised

The two incident types carry different consequences and need different playbooks.

### A. AS Private Signing Key Leaked

An attacker can forge **valid inner JWSs under the old key**. If Payments API's public encryption key is also published, the attacker can wrap forged inner JWSs in JWE. Both **crypto layers will pass** until the signing key is distrusted.

Response:

- Stop issuing tokens under the leaked key and generate a new signing key in KMS/HSM.
- Push **distrust/deny key ID** to all verifiers, including JWKS caches.
- Audit token lineage and revoke grants/ATs/RTs per threat model.
- Review APIs at risk of abuse, audit requests, and privilege modifications.
- Never claim "signing key rotated" while Resource Servers still trust the old key.

### B. RS Private Decryption Key Leaked

An attacker can decrypt JWEs addressed to that key if they hold ciphertexts and algorithms/profiles allow. Yet **knowing the decryption private key does not automatically let the attacker sign AS inner JWSs**.

Response:

- Disable/rotate the recipient key and update the public encryption key in trusted AS registration.
- Ensure AS **stops encrypting** new tokens with the public key matching the leaked private key.
- Assess privacy exposure of **previously captured ciphertexts** and retention risks.
- Rotate/revoke tokens per policy if the confidentiality breach enables token theft/replay or secondary attacks.
- Audit KMS decrypt permissions, access logs, backups, and plaintext caches.

| Incident | Confidentiality Lost? | Issuer Authenticity Lost? | Core Action |
|---|---|---|---|
| RS decryption private key leaked | **At risk** | Not automatically if AS signing key stays safe | Rotate encryption key, assess exposed data |
| AS signing private key leaked | Ciphertexts not necessarily exposed | **Yes** for the leaked signing key | Emergency key distrust, reissue credentials |
| Shared symmetric JWE key leaked | Yes | May lose sender attribution if same secret authenticates | Rotate and isolate parties holding key |
| Raw JWE bearer token leaked | Claims may stay hidden | Signature may remain valid | Revoke token, block replay per policy |
| JWT `aud` wrong while crypto passes | Not a key incident | Not a key incident | Fix validation/authorization at RS |

**Never use key rotation as a substitute for resource checks.** A Payments API lacking object authorization will still let a valid user transfer money from the wrong account after every key rotates cleanly.

## 25. Five Common Operational Scenarios

### Scenario A — Token Encrypted for Orders Sent to Payments

Orders API and Payments API share a **legacy decryption key** from past deployment. Token has `aud=orders-api`, `scope=orders:read`, validly signed by AS and encrypted under the shared key. Payments API decrypts cleanly. **Decision:** reject due to **wrong audience and scope**; split recipient keys along security boundaries where feasible.

### Scenario B — User Holds Scope Yet Does Not Own Object

User-42's access token carries `payments:write`, while account-B belongs to user-99. Even with valid JWE and JWS, **transfer must be denied**. Validate against authoritative account ownership and policy rather than trusting a caller-supplied `account_id`.

### Scenario C — Attacker Knows Public Encryption Key

Attacker builds a JWE with claims `role=admin` using RS's public key. Decryption passes, yet **no AS-signed inner JWS exists**. Proper pipeline rejects before mapping roles to authorities. **AES-GCM was not broken**; the bug was confusing encryption with authentication.

### Scenario D — Attacker Holds Unexpired Intact JWE

Token is copied from an HTTP access log. The attacker cannot read claims yet sends `Authorization: Bearer <token>` verbatim. The system blocks it only if expired, revoked, mismatched on audience/scope, or missing required sender proofs. **Never rely on ciphertext alone against replay.**

### Scenario E — Privileges Changed While Token Remains Unexpired

User-42 loses `payments:write` at 10:02 while the JWT has `exp=10:30`. JWE/JWS stay valid. If RS checks only cached token scope, it grants stale privileges. Systems must define freshness SLOs — e.g., checking membership/policy per request, grant epochs, introspection, or short access-token TTLs. **Ciphertext does not mutate when admins revoke roles.**

## 26. Should You Use JWE, JWS-Only, or Opaque Tokens?

Not every system needs JOSE-level encryption for access tokens. Choose based on **threat model**, claim sensitivity, AS/RS boundaries, key management readiness, and revocation requirements.

| Option | Strengths | Limitations | Consider When |
|---|---|---|---|
| **JWS-only JWT access token** | Offline RS verification; fewer network introspection calls; no recipient decryption keys | Claims readable; early revocation needs extra mechanics | Minimal non-sensitive claims; many RSs verifying |
| **JWS-in-JWE access token** | Keeps issuer signature while hiding claims from parties lacking decryption key | Adds key management, parsing, KMS cost, rotation, profile complexity | Claims require confidentiality in transit and storage |
| **JWE-only under special trusted-origin profile** | Confidentiality, can use symmetric-source authentication in narrow architectures | **Does not prove AS issuance by default**; public-key encryption never authenticates sender | Only when profile defines issuer auth/binding and passes security review |
| **Opaque access token + introspection** | RS avoids self-contained claims; AS checks status centrally | Adds AS dependency; introspection/caching must be secured | Need centralized status/metadata and no public token claims |
| **Reference token + secure server-side session** | Keeps data/credentials inside controlled infrastructure | Server owns session/storage/availability/authorization | BFF / server-rendered apps where appropriate |

### Four Decision Questions

1. **Must claims sit inside the token at all?** If not, prefer data minimization or opaque references.
2. **Who truly needs to read claims?** Encrypt to exact recipients; avoid spreading private decryption keys widely.
3. **What issuer proof is required?** Signed JWT/AS introspection/profiled source authentication; never equate decryption with provenance.
4. **Who authorizes the request?** The Resource Server using current data, regardless of token format.

**Do not adopt JWE merely to "make tokens more secure" without knowing how keys will be distributed and where authorization executes.** Encryption improves confidentiality; it never makes authorization decisions more granular or fresher.

## 27. Test Matrix: Valid Ciphertext Yet Unauthorized Request

Run the matrix with **test tokens/keys issued by a test AS**, a **real JOSE library**, a **test Resource Server**, and a **test permissions database**. Verify both crypto/token validity and API authorization; asserting only "decrypt OK" is insufficient.

| ID | Category | Case | Expected Result |
|---|---|---|---|
| **S01** | JWE | JWE uses valid recipient key and approved `alg/enc` | Decryption/AEAD tag succeeds |
| **S02** | Nested | JWE wraps JWS signed by trusted AS | Inner JWS verifies cleanly |
| **S03** | Token | Issuer, audience, exp, type, and scope valid | Passes token validation layer |
| **S04** | Authorization | User has scope and owns exact account | Allowed per current policy |
| **S05** | Tenant | User authorized on account in requested tenant | Allowed if all other checks pass |
| **S06** | Rotation | New recipient key registered; RS retains old valid key | Decrypts both new/old tokens during overlap |
| **S07** | Key separation | JWE uses RS encryption key; inner JWS uses AS signing key | Cleanly isolated trust domains |
| **S08** | Sender constraint | AT bound via DPoP/mTLS, valid proof on request | Proceeds to claims/policy authorization |
| **F01** | JWE | One byte of ciphertext modified | AEAD/decrypt fails; reject |
| **F02** | JWE | Authentication tag modified | Reject; no plaintext released |
| **F03** | JWE | `alg` outside allowlist | Reject; no fallback |
| **F04** | JWE | Unapproved `enc` | Reject |
| **F05** | JWE | Header requests `RSA1_5` when profile allows only `RSA-OAEP-256` | Reject |
| **F06** | JWE | Header `kid` points to another recipient/trust context | Reject |
| **F07** | JWE | Oversized JWE / excessive decompression expansion | Parser guards CPU/memory |
| **F08** | Provenance | Attacker uses public encryption key to craft JWE with `role=admin`, no AS JWS | Reject issuer authentication |
| **F09** | Provenance | Valid JWE yet forged inner JWS signature | Reject |
| **F10** | Provenance | Inner JWS signed by a different issuer | Reject per exact trusted issuer |
| **F11** | Provenance | Inner JWS `alg=none` | Reject under signed-token profile |
| **F12** | Provenance | Inner JWT signed with client's key instead of AS | Reject wrong signing authority |
| **F13** | Provenance | Header `jku` points to attacker domain | Never fetch/trust arbitrary keys |
| **F14** | Provenance | Outer JWE `cty=JWT`, plaintext is unsigned JSON claims | Reject if profile requires JWS |
| **F15** | Claims | Cryptographically valid token with `aud=orders-api` at Payments API | Reject |
| **F16** | Claims | Token `iss` differs from expected issuer | Reject |
| **F17** | Claims | Token past `exp` | Reject |
| **F18** | Claims | `nbf` in future beyond leeway | Reject |
| **F19** | Purpose | Encrypted OIDC ID token sent as API Bearer | Reject |
| **F20** | Purpose | Refresh token sent as API Bearer | Reject |
| **F21** | Purpose | Authorization code / DPoP proof used as access token | Reject |
| **F22** | Scope | `payments:read` token calls `payments:write` endpoint | Reject insufficient scope |
| **F23** | Object | User has `payments:write` yet account belongs to another user | Reject BOLA |
| **F24** | Tenant | User-42 removed from tenant-B | Reject even if token retains stale tenant/role |
| **F25** | Role | Self-contained `role=admin` yet current policy revoked privilege | Reject per required freshness/policy |
| **F26** | Business | Account frozen or over limit | Reject even with valid crypto |
| **F27** | Business | Transaction needs dual approval yet only one given | Reject |
| **F28** | Revocation | Access token revoked while ciphertext and signature remain valid | Reject via required revocation mechanism |
| **F29** | Revocation | Refresh token revoked while AT not yet revoked by AS | Never assume AT inactive automatically; follow AS/RS policy and SLO |
| **F30** | Replay | Attacker replays stolen unexpired bearer JWE | Test proves JWE alone does not stop replay |
| **F31** | DPoP | DPoP-bound AT lacks proof | Reject |
| **F32** | DPoP | Proof has wrong method/URI/token hash or replayed `jti` | Reject per profile |
| **F33** | mTLS | mTLS-bound AT with cert mismatching `cnf` | Reject |
| **F34** | Key | RS attempts using AS signing key to decrypt JWE | Reject key purpose mismatch |
| **F35** | Key | RS private decryption key revoked/retired | Never use out-of-policy keys |
| **F36** | Key | AS signs with compromised distrusted signing key | Reject even if cached JWKS still holds key |
| **F37** | Multi-issuer | Two issuers share `kid`; RS picks wrong key | Reject; separate issuer namespaces |
| **F38** | Multi-tenant | JWE decrypts with shared key, yet `aud` and tenant mismatch | Reject |
| **F39** | Gateway | Client injects `X-User-Id` or `X-Scope` | Gateway/RS distrusts unauthenticated headers |
| **F40** | Microservice | Gateway verifies token while backend skips ownership check | Test catches BOLA; backend must deny |
| **F41** | Storage | Raw JWE written into access logs | Test detects credential leakage |
| **F42** | Storage | Decrypted plaintext claims saved in unprotected shared cache | Test flags privacy/control flaw |
| **F43** | Availability | KMS unavailable, decryption incomplete | Fail closed; never return Allow |
| **F44** | Error oracle | Public error prints `sub`, key ID, plaintext on decrypt failure | Never leak secrets/metadata |
| **F45** | Fallback | JWE decrypt fails yet app parses unverified JSON and allows | Test catches severe fail-open bug |
| **F46** | Cache | Verified token cache past TTL/exp still accepted | Reject / revalidate per policy |
| **F47** | Cache | Policy changes while cached `allow` keyed by user/scope lacks resource ID | Reject or invalidate per current policy |
| **F48** | Cache | Introspection active cache stale past AS revocation | Never exceed revocation freshness SLO |
| **F49** | Logging | JOSE library exception logs raw ciphertext/tag/plaintext | Redact and control audit access |
| **F50** | Parsing | Nested JWE has unexpected layers/encodings | Reject ambiguous representations |
| **F51** | Issuance | AS lets client self-assert `scope=admin` and signs/encrypts unchecked | Issuance must check grant/consent/client and resource binding |
| **F52** | Data minimization | Access token packs unneeded PII despite encryption | Security/privacy review catches and strips |

**When tests fail, isolate which layer failed**: transport, decryption, issuer provenance, token claims, scope, resource authorization, revocation, or operational key state. Never fix an **authorization** gap by loosening JWE algorithms or adding another layer of encryption.

## 28. Four Practical Integration Tests

### Test A — Forged JWE Encrypted by Attacker with Public Key

~~~text
Given:
  Payments API accepts only JWS-in-JWE from pinned issuer.
  Attacker knows Payments API's public encryption key.
When:
  Attacker encrypts JSON:
    {"sub":"admin","aud":"payments-api","scope":"payments:write"}
  producing valid encryption/AEAD JWE lacking AS inner JWS.
Then:
  Payments API may decrypt the valid ciphertext.
  Inner provenance validation fails.
  API rejects, performs no payment, creates no ADMIN principal.
  Public error exposes no keys/claims.
~~~

**Goal:** prove **decryption success ≠ issuer authentication**. This is the key test preventing the misconception that JWE replaces signatures/origin proofs.

### Test B — Validly Issued Token for Wrong Tenant/Account

~~~text
Given:
  AS issues JWS-in-JWE AT1 for user-42:
    iss=trusted AS
    aud=payments-api
    scope=payments:write
    tenant_id=tenant-a
  Account B belongs to tenant-b.
When:
  User presents AT1 to transfer from Account B.
Then:
  JWE decryption succeeds.
  Issuer JWS/claims verification succeeds.
  Required scope may pass.
  Current policy rejects due to wrong tenant/ownership.
  No transfer executes, zero transactional side effects.
~~~

**Goal:** prove **issuer token validity ≠ object-level authorization**. Must execute inside the service/transaction, not just at the gateway.

### Test C — Revoked Token with Unchanged JWE

~~~text
Given:
  AT1 is an active bearer JWS-in-JWE.
  RS uses introspection or denylist/grant epoch per policy.
When:
  t0: AS revokes AT1 itself.
  t1: Client/attacker replays intact AT1 ciphertext.
Then:
  JWE decrypt / inner JWS signature may still pass.
  RS rejects AT1 once revocation state propagates
  within the system's freshness SLO.
  Never serve infinite cached allow based on crypto verification success.
~~~

**Goal:** prove **encryption is neither revocation nor replay prevention**. If offline JWTs lack early revocation, tests must record the **real limitation** rather than pretending instant cutoff exists.

### Test D — Decryption Key Failure and Fallback

~~~text
Given:
  Payments API needs private key D1 in trusted KMS to decrypt.
When:
  KMS returns unavailable or D1 is disabled.
Then:
  Token validation cannot finish.
  API fails closed / returns appropriate dependency error.
  No fallback to JSON parse, unsecured JWT, or another tenant's key.
  No payment side effects execute.
  Logs record reason code/correlation ID only, zero plaintext.
~~~

**Goal:** ensure availability outages never become paths that **bypass encryption, verification, or authorization**.

## 29. Implementation Checklist: Do Not Encrypt Instead of Authorizing

1. **Define the goal:** Do you know why JWE is needed over JWS-only or opaque tokens?
2. **Data minimization:** Must sensitive claims live inside the token at all?
3. **Trusted issuer:** Does Resource Server maintain an issuer allowlist without auto-discovering from unverified tokens?
4. **Recipient key:** Does the public encryption key come from trusted RS/client registration, never a user-supplied URL?
5. **Key separation:** Do signing keys, decryption keys, and sender proof keys have separate purposes and owners?
6. **JWE algorithms:** Are only approved `alg`/`enc`/recipients accepted via a JOSE/AEAD library?
7. **Authenticated ciphertext:** Are JWE tags and protected headers verified before trusting plaintext?
8. **Issuer provenance:** In signed-token profiles, is the **inner AS JWS signature** verified with trusted keys?
9. **Nested profile:** Are exact JWE/JWS layer count, `typ`/`cty`, structure, and anti-downgrade rules enforced?
10. **Token purpose:** Are AT, RT, ID token, authorization code, and DPoP proof distinguished?
11. **Issuer/audience:** Are exact trusted `iss` and expected resource `aud` checked?
12. **Validity:** Are `exp`, `nbf`, time policies, and key/grant state enforced when needed?
13. **Scope:** Is scope checked against HTTP actions/API operations?
14. **Subject policy:** Are current account/tenant/role states checked when risk requires?
15. **Object-level authorization:** Are permissions checked against the **real resource ID**, never trusting caller-asserted IDs blindly?
16. **Business constraints:** Are limits, account state, approvals, and transaction consistency enforced?
17. **Replay:** Is it understood that copied bearer JWEs can still replay? Add DPoP/mTLS where suitable?
18. **Revocation:** Are early-revocation/freshness SLO mechanisms built when tokens are revoked?
19. **Caching:** Are verified-token caches, active-status caches, and object-policy caches separated without infinite Allow caching?
20. **Key rotation:** Are recipient key registration, overlap, and emergency distrust planned?
21. **KMS:** Are decrypt/sign permissions restricted per issuer/tenant/workload with auditing and incident response?
22. **Transport:** Is TLS with proper certificates enforced, never dropping HTTPS because of JWE?
23. **Storage:** Are raw JWEs/Authorization headers kept out of logs, URLs, and Redis keys?
24. **Plaintext lifecycle:** Do decrypted claims have access control, retention, and redaction?
25. **Error handling:** Do invalid tokens and KMS failures fail closed without unsecured parsing fallbacks?
26. **Gateway:** Are identity headers authenticated/overwritten while backends still enforce resource policies?
27. **Monitoring:** Are decrypt failures, signature failures, insufficient scopes, policy denials, and revocation lag measured?
28. **Testing:** Are forged ciphertexts, missing JWS, wrong aud/scope, BOLA, replay, expired/revoked, wrong key, and outage scenarios tested?

## 30. Self-Assessment Questions

**1. Does successful JWE decryption prove the Authorization Server issued the token?** Not by default. With public-key encryption, anyone holding the recipient's public key can build ciphertexts; profile-appropriate issuer authenticity is needed, typically verifying an inner JWS.

**2. If ciphertext has a valid AEAD tag, is `role=admin` trustworthy?** No. AEAD protects encrypted content under a key/context, yet does not prove AS granted that claim per grant and policy.

**3. Does encryption replace digital signatures?** No. Encryption and signatures serve different purposes. With signed-then-encrypted JWTs, decrypt outer JWE and verify inner JWS.

**4. Does a JWS-only JWT hide claims?** No. Compact JWS payloads are normally just Base64URL-encoded and readable by token holders.

**5. Must every token use JWE?** No. Choose JWS-only, JWS-in-JWE, or opaque + introspection based on threat model, data sensitivity, and trust architecture.

**6. Why must a JWE encrypted for Payments API still check `aud`?** Recipient encryption keys are not authorization audiences. A token may decrypt at a recipient yet target a different API.

**7. Does a token with `scope=payments:write` grant editing any account?** No. Ownership, tenant, current policy, limits, and business constraints still apply.

**8. When a token is revoked, does its JWE ciphertext change?** No. Cryptography remains valid; the RS needs mechanisms to observe revocation per SLO.

**9. Does an attacker holding a stolen JWE Bearer token need the private key to call the API?** No. If the token remains valid and lacks sender constraints, they can replay the raw ciphertext.

**10. What do DPoP/mTLS protect that JWE does not?** They bind access tokens to a **sender key/certificate**, curbing replay when someone holds only the token string. RS must verify the proof/binding per profile.

**11. Can an encrypted ID token serve as an access token?** No. ID tokens are for RPs under OIDC, differing in purpose and audience from RS access tokens.

**12. Can AS's signing private key be shared to Payments API to decrypt JWEs?** Do not mix trust/key purposes. AS signs with its signing key; Payments API decrypts with a separately managed recipient decryption key.

**13. When KMS is unreachable, can decryption be skipped and claims trusted?** No. Absent valid token proof, fail closed and handle the dependency fault.

**14. If a gateway decrypts and verifies tokens, may backends skip object authorization?** No. Gateways can authenticate identity; services remain responsible for resource/action permissions and must receive context over authenticated channels.

**15. If the signing private key leaks, does JWE still protect the API?** An attacker can sign forged inner JWSs and encrypt them for RS using its public key; execute emergency distrust of the signing key rather than assuming JWE replaces signature trust.

**16. Does a leaked private decryption key automatically forge issuer signatures?** Not necessarily. Yet confidentiality of tokens for that recipient is compromised; rotate keys and assess exposed tokens and data.

**17. Why avoid stuffing lots of PII into encrypted tokens?** Tokens are copied and decrypted at authorized parties, and retention/key-compromise risks remain. Data minimization limits blast radius by design.

**18. What is the single most important test for this lesson's principle?** Send a JWE that **decrypts cleanly yet lacks a valid issuer signature**, and a valid JWE/JWS with **wrong scope, audience, or object ownership**; every one must be rejected.

## 31. Standards and Summary

When designing to real profiles, cross-check:

- **RFC 7516 — JSON Web Encryption (JWE):** JWE structure, protected headers, key management, and authenticated encryption.
- **RFC 7515 — JSON Web Signature (JWS):** content signatures/MACs.
- **RFC 7517 — JSON Web Key (JWK):** public/private JWKs, key purposes, and JWKS distribution.
- **RFC 7518 — JSON Web Algorithms (JWA):** `alg`, `enc`, key types, encryption/signing algorithms.
- **RFC 7519 — JSON Web Token (JWT):** claims and nested JWT processing when applicable.
- **RFC 8725 — JWT Best Current Practices:** preventing algorithm confusion, token substitution, and cross-JWT confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** validation and token type requirements for the access-token profile when used.
- **RFC 6749 — OAuth 2.0:** AS/RS/client roles, scopes, and authorization grants.
- **RFC 6750 — Bearer Token Usage:** bearer tokens and HTTP error semantics.
- **RFC 7009 — Token Revocation** and **RFC 7662 — Token Introspection:** revocation/active state, distinct from encryption.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)** and **RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender constraints where appropriate.
- **OWASP API Security Top 10:** Broken Object Level Authorization and common API authorization flaws.

Not every Authorization Server, Resource Server, or JOSE library supports identical **nested JWE/JWS, algorithms, recipient encryption key registration, and token profiles**. Verify library versions, profile attributes, and failure paths in real environments; never extrapolate from a single JWE snippet that all tokens share identical semantics.

**Remember:** **JWE encryption protects the confidentiality of token contents; it does not grant permissions, does not prove issuer origin in all models, and does not stop bearer token replay.** The Resource Server must **decrypt and authenticate ciphertext**, **verify issuer provenance per token profile**, **check token type, issuer, audience, timestamps, scope, and revocation**, and then **evaluate authorization for the current user/client against the target resource and action**. A request that **decrypts successfully** must still be **rejected** if permissions fall short. That is the core security boundary of **"Do Not Encrypt Instead of Authorizing."**
