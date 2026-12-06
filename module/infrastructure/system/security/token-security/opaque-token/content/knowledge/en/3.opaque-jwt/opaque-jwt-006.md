# Privacy Differences

## 1. Why is privacy an important differentiator?

In OAuth 2.0, an **access token** is the information a client presents to a Resource Server (RS) to call a protected API. There are two common representations:

- **Opaque access token:** The RS cannot read claims directly from the token string itself; in the common *reference token* implementation, the string is only a random identifier used to look up state at the Authorization Server (AS).
- **Signed JWT access token:** The RS can read claims in the payload and verify the signature, issuer, audience, expiration, and other rules without necessarily querying the AS on every request.

These two choices create **different levels of metadata exposure**. Someone holding a signed, **unencrypted** JWT can usually read the payload containing `sub`, `scope`, `aud`, or custom claims. Someone holding an opaque reference token usually **cannot look at the token string to read that information**. Even so, **both can be Bearer tokens**: stealing the token string can still allow an attacker to call the API while the token remains valid.

For example: a sales application has a token granting `orders.read` for the Orders API. If the JWT also contains email, name, customer tier, or employee ID, parties holding the token can read additional data unnecessary for calling the API. If the AS only issues a random opaque token, that information does not appear directly in the string; the RS receives only the necessary metadata when performing controlled introspection.

**Initial conclusion to distinguish:** opaque helps **limit disclosing claims via the token string itself**, but does not automatically guarantee anonymity, does not prevent Bearer token leakage, and does not eliminate privacy risks at the AS, RS, gateway, cache, or logging systems.

## 2. Distinguishing three concepts: opaque, signed JWT, and encrypted JWT

The terms *opaque*, *signed*, and *encrypted* do not describe the same property.

| Form | Can someone with only the token string read claims? | Typical verification by recipient | Privacy notes |
| --- | --- | --- | --- |
| **Opaque reference token** | Usually no, because the string contains no interpretable claims | RS queries AS via introspection or a trusted checking mechanism | Metadata can leak via introspection responses, caches, or AS-side data stores |
| **Signed JWT (JWS)** | **Yes**, if the token contains a plain JSON payload, Base64url-encoded and unencrypted | RS checks signature and claims per policy | Signature protects **integrity**, not **content confidentiality** |
| **Encrypted JWT (JWE)** | Parties without the decryption key cannot read the payload | Recipient decrypts, then checks structure and appropriate security guarantees | Parties with the key still see claims; headers and metadata outside ciphertext may disclose information |

A JWT can be signed, encrypted, or nested in appropriate structures. Therefore the statement “JWT always exposes the entire payload” is only true in the context of **a signed JWT with an unencrypted payload**, not every type of JWT.

In OAuth 2.0, opaque is also not synonymous with *encrypted token*. A random string serving as a reference to an AS record has no payload for the client to decrypt. Conversely, a JWE may look like an unreadable string to a party without the key, yet remains a structured token with cryptographic handling different from a reference token.

### Why is Base64url not security encryption?

A compact JWS JWT usually has three parts:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

The first two parts are **representation encoding** to put bytes into safe characters, not encryption to keep secrets. No signing key is needed to Base64url-decode and view the JSON in the payload. The key or public key is used to **verify the signature**; a valid signature only indicates that the token was signed by a trusted key and the content has not been altered under the accepted algorithm.

Illustrative payload **example, not a real token**:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "customer-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "email": "alice@example.invalid",
  "customer_tier": "premium",
  "exp": 1893456000
}
~~~

If this JSON sits in the payload of a signed but unencrypted JWT, anyone holding the token can read the email and customer tier, even without being able to modify the token to forge a valid signature. **Being able to read the payload also does not prove the content is trustworthy:** before relying on claims, the RS must still verify the signature, issuer, audience, expiration, and token policy.

In many APIs, the RS only needs an opaque subject identifier, audience, and scope. `email` or `customer_tier` may be redundant data, increasing privacy cost and difficulty in controlling copies.

## 3. Who can learn what from a token?

Privacy depends on **who sees the token and related data**, not just the format. The following table assumes an **opaque reference token** or a **signed, unencrypted JWS JWT**; both tokens are transmitted over HTTPS.

| Participant | When using opaque reference token | When using JWS JWT |
| --- | --- | --- |
| **Authorization Server** | Knows status, subject, client, scope, audience, and metadata in the issuance store | Knows the claims it placed in the JWT, and may have additional grant/state records |
| **Client receiving access token** | Holds the token string but usually cannot decode claims from the string itself | Can read claims in the payload even though the client must not trust them to self-authorize |
| **Legitimate Resource Server** | Learns metadata the AS returns via introspection or an authorized checking mechanism | Reads claims after cryptographic and policy checks |
| **Gateway, proxy, APM, or logs allowed to see headers** | May see the raw token if misconfigured; hard to read claims directly from the string | May see the raw token **and** decode the payload if retaining the string |
| **Party receiving a leaked token copy** | Usually cannot read metadata directly, yet can still use the token as a credential | Can read unencrypted claims and can use the token as a credential |
| **AS observing introspection** | Can know which RS checks which token and when, per call | Does not necessarily know each time an RS uses the token if RS verifies JWT offline |

The AS **does not inherently see the URL, method, or full user behavior** from an ordinary introspection request alone: RFC 7662 primarily sends the token and a token type hint. However, the AS can observe *which token is queried by which RS at what time*, thereby inferring some usage patterns if checks happen frequently.

The distinction between client, gateway, and RS is also crucial:

- **Client** must hold the access token to present to the API; it should not rely on AS-specific JWT claims as a user-data interface.
- **Gateway/proxy** can see the `Authorization` header if it participates in TLS termination or request processing. Misconfigured log masking leaks tokens into traces, dashboards, support tickets, or backups.
- **RS** is allowed to see information needed to make access decisions, but does not necessarily need the subject's email, phone number, or entire role list.

With properly configured TLS, an eavesdropper **cannot read request contents on the wire** merely because the token is a JWT. Risk here centers on components that **already have access to the token or store copies of it**, as well as cases where TLS or the application is compromised.

## 4. Which access flows cause metadata to appear?

~~~mermaid
flowchart LR
    C[Client giữ access token]
    RS[Orders API]
    AS[Authorization Server]
    D[(Token Store)]

    C -->|Bearer opaque token| RS
    RS -->|Introspection: token, xác thực RS| AS
    AS --> D
    AS -->|active, aud, scope, sub...| RS
    RS -->|Quyết định quyền trên đơn hàng| RS
~~~

With an **opaque reference token**, the RS only learns state after querying the AS or looking it up via a trusted mechanism. Metadata can be **filtered per Resource Server**: the Orders API only receives data needed for the Orders API itself; other services should not retrieve account information outside their authorization scope.

With a **JWS JWT**, the AS packages claims into the payload before issuance:

~~~mermaid
flowchart LR
    AS[Authorization Server]
    C[Client giữ JWT]
    RS[Orders API]
    K[Khóa xác minh đáng tin cậy]

    AS -->|JWT chứa claim đã ký| C
    C -->|Bearer JWT| RS
    K -->|Public key / thông tin khóa| RS
    RS -->|Xác minh chữ ký, claim, policy| RS
~~~

In this JWT flow, the RS can verify offline once it has trusted verification keys. In return, **claims placed in the token travel with the token to every component holding the string**, even components that do not need to know the entire content.

**Note:** JWTs can still be introspected if the AS and RS are designed that way; opaque tokens can also be checked via custom mechanisms other than RFC 7662. These are two common models to make data-disclosure boundaries clear, not mandatory limits on every system.

## 5. Typical privacy risks when choosing JWS JWT

### 5.1. Claims containing direct identifying information

Claims such as `email`, real name, phone number, address, date of birth, customer ID number, or payment info can become data duplicated alongside the token. If clients, gateways, service meshes, or logging systems retain the token, that data can also be accessed by anyone authorized to read those copies.

**Do not put personal data into a JWT just to avoid a DB query.** If an API needs a user profile, it can look up that data through an appropriate service with separate access controls, rather than sending the full profile inside the access token to every intermediary component.

### 5.2. Sensitive claims even without a person's name

Even without containing an email, a JWT payload can reveal context:

~~~json
{
  "sub": "user-42",
  "scope": "payroll.read medical-records.read",
  "tenant_id": "tenant-777",
  "department": "finance",
  "aud": "https://api.example.com/hr"
}
~~~

The example only illustrates inferability: scope names can reveal systems or data categories the subject is authorized to access. `tenant_id`, `department`, or `aud` can help infer which organizational group the user belongs to. Use minimal scope names that have clear meaning for access control and avoid putting unnecessary internal classifications into the token.

### 5.3. Cross-system activity correlation

If the same stable `sub` value appears in JWTs sent to multiple APIs, parties holding that data **can correlate activity of the same subject**. `jti`, device ID, tenant ID, or custom claims can also become correlation markers.

Ways to reduce risk include using appropriate audiences, limiting token sharing across APIs, considering **pairwise/pseudonymous identifiers per audience or per Resource Server** when supported by AS/RS, and including only claims with a clear purpose.

Opaque reference tokens can also be correlated: if **the same token string** passes through multiple services and gets logged, those services can still recognize it as the same token. Opaque only hides claims from string readers; it **does not erase the correlation trail of a stable identifier**.

### 5.4. Issued information is hard to retract from copies

If a JWT has a claim that was modified at the source, the payload of the **already-issued** token retains the old value until expiration or replacement. Editing user profile data does not automatically alter JWTs stored in clients, logs, or caches.

With an opaque reference token, the AS can update metadata in the central store and apply changes to **new introspections**; RSs using caching still have an update delay. Nevertheless, information already disclosed in **introspection responses and RS logs** does not disappear just because the AS updates its record.

## 6. Privacy risks that still exist with opaque tokens

Switching from JWT to opaque only changes **where data is stored and disclosed**. The following risks still must be managed.

### 6.1. Introspection returning too much metadata

An RS might receive a response like:

~~~json
{
  "active": true,
  "sub": "customer-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "email": "alice@example.invalid",
  "phone_number": "+00-000-0000",
  "exp": 1893456000
}
~~~

If the Orders API only needs `sub`, `scope`, and `aud` to check access, returning email and phone number as well is **unnecessary information disclosure**, even though the original opaque string did not contain those fields. Those extra metadata fields in the example are **implementation extensions**, not required fields of RFC 7662.

The AS should **authenticate and authorize the introspection caller**, limiting returned info to the RS's purpose; for inactive tokens or an RS not permitted to learn status, the minimal response is usually:

~~~json
{"active": false}
~~~

`active` is the core Boolean of RFC 7662. Do not use HTTP 200 status from introspection as proof that the token is valid: HTTP 200 can also contain `active: false`.

### 6.2. Authorization Server observes verification activity

If the RS calls introspection on every incoming request, the AS can log **when and which RS verifies a token**. This is useful for anomaly detection and revocation, yet simultaneously creates an operational data store capable of revealing access patterns.

One must specify **monitoring purpose, log access rights, retention periods, data minimization**, and avoid collecting unnecessary request parameters. Introspection caching can reduce how often the AS observes calls, trading off against freshness of revocation decisions.

### 6.3. Centralized Token Store holds sensitive data

With reference tokens, the AS typically stores metadata about subject, client, scope, audience, expiration, and status. This creates a centralized dataset that must be protected:

- Restrict people and services allowed to read token metadata; separate operational, issuance, and introspection privileges.
- Encrypt at rest/in transit, manage keys, and control backups.
- Consider storing a **digest or HMAC of the token** as the index instead of storing raw directly usable bearer tokens.
- Apply purpose-based data deletion/retention policies and audit access controls.

HMAC keys used to look up tokens also require key management. Hashing tokens alone does not solve risks if data or keys leak via another path.

### 6.4. Opaque strings remain sensitive authentication credentials

If an attacker obtains an opaque Bearer token, they **do not need to decode** the string to try calling the API. This is why opaque **does not replace** HTTPS, secure storage, scope/audience/lifetime limits, token-theft defenses, or sender-constrained tokens where appropriate.

Do not write raw opaque strings to logs merely because the string is “unreadable”. If using a token fingerprint to correlate events, design it so it does not leak the token and does not inadvertently create a cross-environment linking identifier; a purpose-scoped HMAC with a separate key and limited retention may be used.

## 7. Bearer token security and privacy: two different questions

A token can disclose few claims yet still be a dangerous credential if lost. Conversely, a JWT with a valid signature and tight scope can still contain a lot of personal info beyond what the RS needs.

| Question | Dimension | Check examples |
| --- | --- | --- |
| Can anyone use a stolen token to call an API? | **Access security** | HTTPS, short lifetime, audience/sender binding, revocation |
| What data can someone holding the token read from the string itself? | **Token content confidentiality** | Opaque reference holds no claims; JWS JWT has readable payload; JWE encrypts payload |
| Can requests be linked to the same subject? | **Activity linkability** | Stable token, `sub`, `jti`, logs, and introspection data |
| Is more data disclosed than necessary? | **Data minimization** | JWT claims and introspection metadata filtered per RS |
| Can token acceptance be stopped quickly? | **Validity and revocation** | AS state, introspection cache, token TTL, blocklist if any |

Browser XSS example: if malicious code runs in the same context and can access the access token, the attacker can steal and use **both opaque and JWT Bearer tokens**. JWS JWTs may additionally expose unencrypted claims in the leaked token; opaque does not make the credential harmless.

Therefore, privacy protection from **token format** must accompany measures at the **client, network, RS, AS, and operational systems**.

## 8. How do scope, audience, and expiration affect privacy?

These three attributes are usually seen as authorization controls, yet they also shape how broadly data spreads and the consequences when a token leaks.

### Scope: contain only necessary permissions

The AS should issue **minimal scopes** according to the client, grant, and approved request. If the RS needs `orders.read`, do not automatically grant `orders.write`. Scope names can reveal granted functionality inside a JWS JWT; therefore avoid using scopes to carry profile attributes, such as personal data group names that do not serve permission decisions.

With opaque tokens, scopes do not necessarily appear in the string yet can still appear in the **introspection response**. The RS must receive and check the right scopes, which does not mean the RS needs all permissions of the subject in other services.

### Audience: restrict the token's recipient

Audience specifies the **Resource Server the token is aimed at**. A token issued for the Orders API should not be accepted by the Payments API merely because both APIs trust the same AS.

Example:

~~~text
scope = "orders.read"
aud   = "https://api.example.com/orders"
~~~

For opaque, the AS can restrict introspection results to the authenticated RS. For JWS JWT, the RS checks `aud` in verified claims. Both approaches need **proper audience policies** to prevent forwarding tokens to another API, where the token might be viewed or stored outside its original purpose.

Audience is not an encryption mechanism: if a party already holds a JWS JWT, that party can still **read the claims**, even though it is not allowed to use the token at its API.

### Expiration: reduce the window of exposure

Short-lived tokens shrink the window for using leaked tokens and how long JWT metadata circulates. However, **expiration does not erase payload copies already written to logs**.

With opaque, the AS can revoke early and the RS can update results on a fresh introspection; if the RS cached `active: true`, the token can still be accepted within the valid cache TTL. Cache TTL must be bounded by token expiration and revocation-latency targets.

## 9. Design patterns to reduce data disclosure for each option

### 9.1. Opaque reference token with restricted introspection

Suppose the AS issues:

~~~text
access_token = "Qw8r...opaque-random-handle"
token_type   = "Bearer"
expires_in   = 900
~~~

When the Orders API receives the token, it uses a **server-to-server connection over HTTPS** with RS credentials to introspect:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-of-registered-resource-server>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

The AS checks the token, grant, and permissions of the querying RS, then returns only appropriate metadata:

~~~json
{
  "active": true,
  "sub": "order-user-42",
  "client_id": "shop-web",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

This is an illustrative response: besides `active`, the remaining fields are optional per RFC 7662 and returned by the AS per its contract with the RS. `exp` is a Unix timestamp in seconds. The RS must verify the issuer/trusted source, audience, scope, expiration when present, and **permissions on the specific order**; `active: true` is insufficient to skip business authorization.

An introspection cache can contain private metadata. The cache must be protected by access controls, a short TTL, not exceeding `exp`, and not sharing results across different RS contexts. Do not cache timeouts or HTTP 5xx errors as `active: false`; when unable to verify and no valid cache exists, deny access (*fail closed*).

### 9.2. JWT access token with minimal claims

If choosing JWS JWT for offline RS verification, the AS should trim the payload:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "order-user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

In this example, `sub` is a pseudonymous identifier understood by the Orders API, rather than an email or phone number. The goal is **not to add extra claims** when they are unnecessary for access decisions. Even as a pseudonymous ID, `sub` still carries linkability if it stays constant and appears across multiple services or logs.

The RS verifies the signature using trusted keys, allows only configured algorithms, checks `iss`, `aud`, `exp`, scope, and required claims per contract. Do not use code that merely **Base64url-decodes** and trusts the payload; decoding does not verify origin.

If the payload must contain sensitive data and decryption at the RS is needed, consider **JWE**, while managing decryption keys, restricting which RSs can decrypt, and protecting plaintext after decryption. In many cases, **removing sensitive claims from the token** remains simpler and easier to control.

### 9.3. Do not log tokens

Pseudocode example of two ways to log events:

~~~text
SAI:
  log("Authorization: Bearer " + access_token)
  log("decoded_jwt=" + all_claims)
  log("introspection_response=" + full_response)

PHÙ HỢP HƠN:
  log({
    event: "access_denied",
    request_id: "req-123",
    resource_server: "orders-api",
    reason_code: "INSUFFICIENT_SCOPE",
    timestamp: now
  })
~~~

During incident investigation, event identifiers or securely designed token fingerprints may be needed, yet collect only fields serving a specific purpose. Avoid storing raw tokens, client secrets, authorization codes, refresh tokens, or full personal payloads in traces and tickets.

## 10. Comparison scenario: multiple APIs sharing one Authorization Server

A system has `shop-web`, Orders API, Payments API, and an AS. The client requests viewing orders and paying via different APIs. The privacy goal is that **each API knows only the data needed for its task**.

### Option A: JWS JWT containing many claims

The AS issues a JWT for the Orders API but inserts `email`, `phone_number`, `billing_address`, `customer_tier`, and scopes of both Orders/Payments. The client and gateways holding the token can read the metadata; if the token is logged, that info persists in logs, backups, and observability systems. If the Payments API accidentally accepts the wrong audience, token abuse can also spread to another system.

### Option B: opaque reference token and minimal introspection

The AS issues a random token targeted at the Orders API. When needed, the Orders API introspects and receives status, a subject ID for Orders, audience, and scope `orders.read`. The Payments API must not accept a token with a different audience; the AS can refuse disclosing metadata to an inappropriate RS.

Option B reduces **packaging and spreading claims** in the token string, yet the AS must protect the Token Store and introspection, manage query logs, and the RS must protect returned results.

### Option C: JWS JWT with minimal claims and separate audiences

The AS issues a separate JWT for each API, each JWT containing only the appropriate subject ID, required audience and scope, and a short lifetime. RSs verify signatures offline and protect requests/logs. This option still exposes **a small set of claims** to parties holding the token, while avoiding per-call introspection dependency.

No option wins unconditionally. If the top priority is **reducing data readable from the token at clients and intermediaries**, opaque reference tokens have a clear advantage. If the system needs low-latency distributed verification, JWS JWT can fit when **minimizing claims as much as possible**; if payload confidentiality is needed, evaluate JWE alongside key and decryption costs.

## 11. Privacy review questions before going to production

| Review question | Passing criteria |
| --- | --- |
| Does the token carry unnecessary email, phone number, address, or personal data? | Remove redundant claims or replace with an appropriate pseudonymous ID |
| Which parties can hold, view, or store copies of the token? | Explicit recipient list; mask tokens at gateways, proxies, APM, and logs |
| Can users be correlated across multiple APIs via `sub`/`jti`/token? | Reduce token sharing; consider per-audience IDs; restrict log access and retention |
| Does the RS check that the token has the right audience and scope? | Orders API tokens must not work at Payments API |
| Does the AS authenticate/authorize introspection callers? | Only permitted RSs receive results; returned metadata is minimal |
| How long can the introspection cache store sensitive data? | Finite TTL, not exceeding token lifetime, cache access restricted |
| Does the AS retain introspection query data longer than necessary? | Have purpose policy, retention limit, viewer controls, and data purging |
| How long can a leaked token be used? | Lifetime, revocation, Bearer token protection, or suitable sender constraining |
| If choosing JWS JWT, are signature and claims verified? | Only trust claims after verifying algorithm, key, issuer, audience, and expiration |
| If AS/introspection is disrupted, what does the RS do? | Do not fail open; use valid cache per policy or deny access |

### Misconceptions to avoid

1. **“A signed JWT is an encrypted JWT.”** False: a signature protects integrity; ordinary JWS payloads remain readable.
2. **“Opaque tokens contain no PII so they definitely protect privacy.”** Insufficient: introspection, Token Store, logs, caches, and linkability still need protection.
3. **“If a token cannot be read, a leaked token is harmless.”** False: a stolen Bearer token can still be used to call APIs.
4. **“JWE solves all privacy problems.”** Insufficient: the decrypting party still sees data; plaintext can be logged, copied, or misused.
5. **“`active: true` means the user can access all data.”** False: the RS must still check audience, scope, and business permissions on each resource.
6. **“JWT is always less private than opaque in every architecture.”** Too absolute: actual privacy depends on claims, audience, token holders, introspection protection, log policy, and linkability.

## 12. Design choice summary

When designing a **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** system, ask **who needs to know what information** before picking a format:

- With **opaque reference tokens**, clients and intermediaries typically see only a hard-to-guess string; the AS holds metadata and supplies what is needed to the RS via controlled introspection. In return, the AS, lookup data, introspection calling rights, caches, and activity trails must be protected.
- With **signed JWT access tokens**, the RS can verify internally, yet unencrypted payloads travel with the token. Minimize claims, use dedicated audiences, suitable lifetimes, and avoid putting personal/sensitive data into tokens.
- With **encrypted JWTs**, the payload is hidden from parties lacking the decryption key, though key management, authorized decryptors, and plaintext lifecycle policies are still needed.

**Good privacy is not just “whether the token is readable or not”.** It is also minimizing issued data, restricting recipients, preventing unnecessary correlation, controlling copies, and protecting the token as a credential. Whether choosing opaque or JWT, the RS must still verify validity and enforce authorization matching scope, audience, expiration, revocation, and system state.

## Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles of AS, RS, client, and access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): using and protecting Bearer tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure, claims, and representation.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures and data integrity.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): payload encryption for key-holding recipients.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token status and introspection privacy.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile in OAuth 2.0.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
