# Client Authentication for Introspection

A Resource Server (RS) receives an access token and wants to ask the Authorization Server (AS): **"Is this token currently accepted, which API is it for, and what scopes does it carry?"** When using **OAuth 2.0 Token Introspection (RFC 7662)**, the RS sends the token to the **introspection endpoint** and receives a result such as `active=true` or `active=false`. Before returning that information, however, the AS must answer another critical question: **"Who is asking? Is this resource server authorized to view that token's status and metadata?"**

That is the purpose of **client authentication for introspection**: protecting the **resource server → authorization server** communication path so that not just anyone holding a token string can query user identities, clients, scopes, audiences, or tenants. An access token may be an **opaque token** or a **JWT**; regardless of format, submitting a token for introspection **does not prove the sender is authorized to introspect**.

For example, the Orders API uses a dedicated credential `orders-introspection-rs` to authenticate when calling `https://auth.example.com/oauth2/introspect`. The AS verifies the RS's credentials and permissions before returning metadata for a token valid for the Orders API. If a token is active but intended only for the Payments API, the Orders API **must not turn `active=true` into access to Orders**.

The lesson **"Client Authentication for Introspection"** belongs to the **Introspection** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects the trust model and lifecycle of JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, scope/audience/issuer, storage, revocation, and preventing stolen or replayed tokens.

> **Principle:** There are **two independent checks**: (1) the AS **authenticates and authorizes the resource server** calling introspection; (2) the AS determines **whether the queried token is active and permitted for metadata disclosure in that context**. After receiving a trusted result, **the RS must still check audience, scope, token purpose, tenant, and resource permissions**.

## 1. Distinguishing Roles and Trust Paths

OAuth 2.0 has four logical roles:

| Role | Example | Relevance to Introspection |
| --- | --- | --- |
| **Resource owner** | User with access to orders | Usually does not call introspection directly |
| **OAuth client** | Frontend, backend, or worker receiving access tokens | Sends access token to RS; not implicitly authorized to introspect |
| **Authorization server (AS)** | `auth.example.com` | Issues tokens, maintains state/grants, provides introspection endpoint |
| **Resource server (RS)** | `orders-api` | Protects the API; calls AS with **its own credentials** when introspecting |

**A resource server can be registered as an OAuth client** in order to use an authentication method with the AS. Consequently, some documentation calls this credential *introspection client credentials*. That **does not turn the access token being inspected by the RS into the RS's client credential**.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client application
    participant RS as Orders API / Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders + Bearer access token T
    RS->>AS: POST /introspect token=T + RS credential
    AS->>AS: Authenticate RS (who is asking?)
    AS->>AS: Authorize RS to view token T?
    AS->>AS: Check T: status, expiry, grant, metadata
    AS-->>RS: active + disclosable metadata
    RS->>RS: Validate issuer, audience, scope, type, tenant
    RS-->>C: API result or 401/403/5xx
~~~

### 1.1. Distinguishing Three Types of Credentials

| Credential | Who Owns It? | What Is It Used For? | What Must It Never Be Used For? |
| --- | --- | --- | --- |
| **Access token T to inspect** | OAuth client sent to RS | Accessing resources; RS sends T to AS for checking | Is not itself a credential authenticating the **RS** to the AS |
| **RS introspection credential** | RS backend or trusted gateway | Authenticates the **caller** at the introspection endpoint | Does not grant access to read all business resources |
| **AS-issued access/refresh token** | OAuth client/workload per grant | Calling APIs or refreshing per profile | Does not implicitly allow querying arbitrary token states |

**A common architectural mistake:** an API receives `Authorization: Bearer T` and forwards the **same Bearer T** in the `Authorization` header of the introspection request when the AS requires the RS's own credentials. This both mixes caller identity with the token under inspection and risks leaking the token to the wrong component.

### 1.2. Resource Server Differs from the OAuth Client Calling the API

A frontend SPA is a **public client** and cannot hold a client secret safely. Never design an SPA to call introspection directly using the Orders API's secret; the secret must stay on the backend/trusted service. If the UI needs session status, the backend can return **data-minimized** UX information to the frontend rather than forwarding the entire introspection response.

### 1.3. Introspection Does Not Grant Application Authorization

The RS authenticating to the AS **only allows the AS to evaluate and return token information per policy**. The API is not yet authorized to process the request simply because introspection credentials are valid. Token metadata and resource authorization must still be checked separately.

## 2. What Does RFC 7662 Require of the Caller?

**RFC 7662 — OAuth 2.0 Token Introspection** specifies that the introspection endpoint **must require authentication of protected resources needing access to the endpoint**. The exact authentication mechanism is not restricted to a single method by the RFC; the AS and profiles may use HTTP Basic, other client authentication methods, or dedicated introspection credentials.

The AS must not only authenticate, but also **authorize which protected resource may introspect which tokens and receive which metadata**. Never allow an RS to inspect all tokens merely because it holds a valid client ID/secret.

### 2.1. What RFC 7662 Does Not Guarantee by Default

- It does not mandate the endpoint always be `/oauth2/introspect`; the URL is determined by the AS.
- It does not require client authentication to use the **same credential or method** as the token endpoint.
- It does not require every AS to support `private_key_jwt`, mTLS, or bearer credentials for introspection.
- It does not require every active response to include `iss`, `aud`, `sub`, `scope`, and `exp`; metadata depends on contract/authorization.
- It does not mean an authenticated caller is permitted to know about every token, refresh token, or personal data.
- It does not mean `active=true` grants full access across every resource server.

**Lock down the contract before implementing:** endpoint URI, RS authentication method, AS trust, credential lifecycle, token types allowed for introspection, required metadata, allowed audiences/scopes, timeout/cache, and behavior on AS failure.

### 2.2. Caller Authentication and Token Verification Are Two Problems

~~~mermaid
flowchart TD
    A["RS POST introspection\nRS credential + token=T"] --> B{"RS authenticated?"}
    B -->|No| C["401 / caller authentication error\nNOT status of T"]
    B -->|Yes| D{"RS authorized to introspect\nthis token type/audience?"}
    D -->|No| E["Do not disclose metadata:\nactive=false or error per AS policy"]
    D -->|Yes| F{"Token T exists,\nis valid and accepted?"}
    F -->|No| G["HTTP 200, active=false"]
    F -->|Yes| H["HTTP 200, active=true\npermitted metadata"]
    H --> I["RS checks aud/scope/type/tenant"]
    I --> J{"Business authorization?"}
    J -->|Yes| K["Allow API processing"]
    J -->|No| L["Reject API request"]
~~~

**Never interpret a 401 error when the RS calls introspection as `active=false` for T.** That is usually a **caller credential error**, requiring configuration/rotation fixes or AS authorization handling; silently flipping it to `active=true` to keep the system "uninterrupted" is a **dangerous fail-open**.

## 3. Shape of a Valid Introspection Request

RFC 7662 uses HTTP **POST** with `application/x-www-form-urlencoded`:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-introspection-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` is an optional hint for the AS to optimize lookup, **not proof that the token is actually an access token**. If missing or inaccurate, the AS applies RFC/profile behavior; the RS must not use the hint in place of token-type validation.

**Specifically remember:**

1. `Authorization: Basic ...` in the example is **the resource server's credential registered with the AS**.
2. Body field `token=...` is **the token presented by the API caller**, which the RS needs inspected.
3. Do not place the access token in the **URL query**, risking inclusion in reverse-proxy logs, browser history, analytics, or caches.
4. Do not send tokens in `GET /introspect?token=...`; never include raw tokens in queries, trace tags, or exception messages.
5. Use **HTTPS verifying the AS's certificate and hostname**, never enabling trust-all TLS.
6. The form request must properly URL-encode characters in the token; JWT tokens contain `.`, and opaque tokens may contain other characters.
7. Do not follow HTTP redirects to untrusted hosts when the request carries both token T and RS credentials.

### 3.1. Active Token Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read",
  "client_id": "reports-client",
  "token_type": "Bearer",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1800000900,
  "iat": 1800000000
}
~~~

This is an **illustrative** response; actual metadata depends on the AS, token profile, and RS disclosure rights. `active=true` does not waive audience/scope/tenant checks; `token_type=Bearer` describes how the token is used and **does not distinguish a refresh token from an access token**.

### 3.2. Unaccepted Token Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": false}
~~~

Per RFC 7662, this result may appear when the token:

- Does not exist on the AS or is invalid;
- Is expired, revoked, or its grant is no longer accepted;
- Is invalid under AS policy;
- **Is not permitted to be introspected by this caller** in the given context.

The AS should not return extra details about inactive tokens to unauthorized RSs, avoiding creating a **token oracle** exposing users, clients, and resources.

### 3.3. Wrong Caller Authentication

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth-introspection"
Cache-Control: no-store
~~~

This is an **example** caller authentication error. Details of `WWW-Authenticate` and body depend on the method/AS, but the main point is that **the introspection request was rejected because the caller failed to prove a valid identity**, not as proof that T is inactive.

## 4. Methods That Can Authenticate the Introspection Caller

ASs/profiles typically support:

| Method | What Does the RS Send? | Pros/Cons | Conditions |
| --- | --- | --- | --- |
| **HTTP Basic / shared secret** | `Authorization: Basic` with RS client ID/secret | Easy integration; long-lived secret easily leaks in logs | AS registered caller and allows Basic |
| **`client_secret_post`** | Secret in form body | Useful for compatibility, but body logs cause leaks | Only if AS allows; limit usage |
| **`private_key_jwt`** | JWT assertion signed by RS private key | Avoids sharing secret with AS; requires key lifecycle/replay policy | AS supports method for introspection |
| **`client_secret_jwt`** | JWT assertion signed by shared secret | Has audience/expiry; still shares base secret | AS supports method and signing policy |
| **mTLS** | RS presents client certificate in TLS handshake | Certificate PoP; complex PKI/proxy ops | Proper registration, trust chain/cert mapping, TLS topology |
| **Dedicated Bearer caller credential** | `Authorization: Bearer <RS-introspection-token>` | Can be short-lived with narrow scopes; requires lifecycle management | **Only** when AS defines support and authorizes this credential |
| **Other assertion/workload federation mechanism** | Profile-defined evidence | Fits modern workload identities | AS contract/metadata; never assume standard by default |

**No RFC 7662 table mandates every AS support all of the above methods.** Some ASs allow only Basic; others allow mTLS/private-key JWT or a separate bearer credential. AS support for `private_key_jwt` at the **token endpoint** does not guarantee the introspection endpoint supports it.

### 4.1. Authentication Is Mandatory, Method Is a Contract

The resource server must know **under which identity it is registered with the AS**, which **resources/audiences' tokens** it may query, and **which method** is used. When switching methods or rotating keys, update the registration at the AS accordingly.

### 4.2. Never Mix Two Authentication Methods in One Request

If the contract uses HTTP Basic, do not simultaneously put `client_secret` in the body or a JWT `client_assertion` "as a fallback." In OAuth client authentication, combining multiple methods creates ambiguity and violates RFC 6749 rules; the introspection client must follow the **endpoint contract** and reject ambiguous requests.

## 5. HTTP Basic: A Simple Integration Method

A common configuration:

~~~text
AS:                  https://auth.example.com
Introspection URL:   https://auth.example.com/oauth2/introspect
Registered RS ID:    orders-introspection-rs
Client secret:       <from-secret-manager>
Allowed resources:   https://api.example.com/orders
Allowed token type:  access_token
Authentication:      client_secret_basic
~~~

Illustrative cURL example **using placeholders only**:

~~~bash
curl --request POST \
  --url 'https://auth.example.com/oauth2/introspect' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --user 'orders-introspection-rs:<secret-from-secure-runtime>' \
  --data-urlencode 'token=<test-access-token>' \
  --data-urlencode 'token_type_hint=access_token'
~~~

**Never pass real secrets directly via shell history or process arguments.** This example only illustrates HTTP shape; production should use an HTTP client/secret manager or mechanisms avoiding argument exposure. Likewise, never run tests with production tokens or save outputs containing PII into CI artifacts.

### 5.1. OAuth HTTP Basic Requires Proper Encoding

Per RFC 6749 §2.3.1, the client ID and secret are encoded using **`application/x-www-form-urlencoded`** rules before building the Basic username/password:

~~~text
encodedId     = formEncode(client_id)
encodedSecret = formEncode(client_secret)

Authorization = "Basic " + BASE64(ASCII(encodedId + ":" + encodedSecret))
~~~

If the secret contains `:`, `+`, `%`, whitespace, or special characters, skipping form encoding can cause mismatches across libraries. **Base64 does not protect secrets**; anyone holding the header can decode it.

### 5.2. Introspection Credentials Differ from Token Endpoint Credentials

An authorization server can grant the **same client credential** permission to use both the token endpoint and the introspection endpoint, but **that is a registration/policy choice**, not a default requirement. Use **separate credentials per resource server** or trust domain to simplify revocation and least privilege.

Example:

~~~text
orders-api:
  introspection caller = orders-introspection-rs
  allowed token audience = orders-api

payments-api:
  introspection caller = payments-introspection-rs
  allowed token audience = payments-api
~~~

If the Orders API secret is compromised, the system should be able to **rotate or disable Orders' credential** without affecting other RSs and without letting that credential inspect Payments API tokens.

### 5.3. Do Not Confuse Basic with Bearer

Across two requests:

~~~http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <end-user-access-token>
~~~

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-id-and-secret>
Content-Type: application/x-www-form-urlencoded

token=<end-user-access-token>
~~~

Bearer is **the token the client sends to the RS**; Basic is **the RS authenticating to the AS**. Keep these two headers isolated in loggers, tracers, retries, secret storage, and HTTP client setups.

## 6. Client Secret in the Body: Compatible, Yet Needs Control

If the AS **explicitly** supports `client_secret_post` for introspection caller authentication:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

token=<test-access-token>
&token_type_hint=access_token
&client_id=orders-introspection-rs
&client_secret=<server-side-secret>
~~~

The form body above is line-wrapped for readability. In practice, it must be URL-encoded into a single syntactically valid request body. Placing the **client secret in the body** risks capture by reverse proxies, WAF/APM tools, request dumps, and error reports; avoid it if Basic or stronger methods work.

**Never let SPAs/mobile apps call the endpoint directly just because the body holds the secret**: secrets in public code can be extracted and reused to introspect other people's tokens.

### 6.1. Header and Body Logging Must Be Protected at Every Hop

The AS and RS should redact fields:

~~~text
Authorization
Proxy-Authorization
client_secret
client_assertion
token
refresh_token
id_token
access_token
~~~

Do not rely on a single application middleware if API Gateways, ingress controllers, service meshes, or load balancers still capture full requests/responses. Introspection responses can also contain sensitive `sub`, `username`, tenant, and scopes; retention/access control must also be restricted.

## 7. `private_key_jwt` and `client_secret_jwt` for Introspection

In systems supporting **JWT client authentication (RFC 7523/OIDC profiles)** at the introspection endpoint, the RS generates a short-lived **JWT assertion** to prove its registered credentials. The AS verifies the signature/MAC, claims, key binding, and policy before returning token metadata.

### 7.1. The Two JWT Methods Differ in Keys

| Property | `private_key_jwt` | `client_secret_jwt` |
| --- | --- | --- |
| Signing key | Asymmetric private key | Symmetric shared secret |
| Verifier | AS holds RS's trusted public key | AS holds RS's secret |
| Example algorithms | RS256/PS256/ES256 per AS allowlist | HS256 per AS allowlist |
| Benefit | AS does not store private key; supports key rotation/JWKS | Assertion carries audience/expiry; still uses shared secret |
| Main risk | Private key compromise, `kid`/JWKS confusion | Shared secret compromise and assertion replay |

`private_key_jwt` **does not mean the introspection response is a JWT**. Baseline RFC 7662 returns JSON; a separate extension may use JWT introspection responses per agreed profile. **Request authentication** and **response format** must be considered independently.

### 7.2. Example Client Assertion for Introspection

Illustrative JSON payload:

~~~json
{
  "iss": "orders-introspection-rs",
  "sub": "orders-introspection-rs",
  "aud": "https://auth.example.com/oauth2/introspect",
  "iat": 1800000000,
  "exp": 1800000060,
  "jti": "unique-rs-assertion-identity-001"
}
~~~

Illustrative JWS protected header:

~~~json
{
  "alg": "RS256",
  "kid": "orders-rs-key-2026-11",
  "typ": "JWT"
}
~~~

Explanation:

- `iss` and `sub` identify the **introspection client/RS** per registration/profile.
- `aud` identifies the **intended AS/introspection endpoint**; **accepted values depend on the AS contract**, so do not reuse the token endpoint audience if the AS requires a distinct introspection audience.
- `exp` bounds assertion lifetime, with `iat`/`nbf` when used by policy; never use day-long assertions as a substitute client secret.
- `jti` enables **replay detection** if the AS enforces one-time assertions; caching must be atomic with an appropriate TTL.
- `kid` only helps **select a key from the registered key set of that specific RS**, never acting as a directive to trust an unfamiliar URL/JWKS.

**Do not confuse** `iss=orders-introspection-rs` inside the **RS client assertion** with `iss=https://auth.example.com` inside **access token T**. They have completely different identities, audiences, and validation rules.

### 7.3. POST Using a JWT Assertion

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<test-access-token>
&token_type_hint=access_token
&client_id=orders-introspection-rs
&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<short-lived-signed-rs-assertion>
~~~

The body is wrapped for clarity; in practice it requires form URL encoding. This is an **illustrative profile applicable only if the AS supports JWT client authentication for introspection**. Do not add `Authorization: Basic` to this request when JWT assertion is the chosen method.

### 7.4. AS Validates the JWT Assertion Against the RS Identity

The AS needs to:

1. Identify the caller's registration and allowed methods.
2. Verify JWS `alg` against an **allowlist for that caller/method**, never an arbitrary `alg`.
3. Select the registered key/secret **for that exact RS**, checking `kid`, `use`, and key type where present.
4. Never fetch `jku`, `x5u`, or JWKS URLs from an unverified assertion and treat them as trusted; prevent SSRF/key injection.
5. Validate signature/MAC, `iss`, `sub`, `aud`, `exp`, and time policies.
6. Check `jti` replay if required by profile using **atomic insert-if-absent** across AS nodes.
7. Authorize the caller to introspect the given **token type, audience, and resource/tenant**.

**An assertion with a valid signature proves only client identity.** If it comes from the Orders RS yet queries a token dedicated to Payments, the AS must not automatically disclose the Payments token's metadata.

## 8. mTLS: Using Certificates to Authenticate the Caller

With **mutual TLS (mTLS)**, the Resource Server uses a **client certificate/private key** on its connection to the AS. The TLS handshake proves the caller possesses the private key; the AS must map the certificate identity/public key to the **exact registered introspection caller** and check introspection permissions.

~~~mermaid
sequenceDiagram
    autonumber
    participant RS as Orders RS (client cert + key)
    participant AS as Authorization server
    RS->>AS: TLS handshake + client certificate
    AS->>AS: Validate trust chain / registered cert identity
    AS-->>RS: mTLS channel established
    RS->>AS: POST /introspect token=T
    AS->>AS: Map certificate → orders-introspection-rs
    AS->>AS: Check caller's token visibility policy
    AS-->>RS: active + permitted metadata or reject
~~~

The mTLS methods in **RFC 8705** include:

| Type | How AS Identifies Client |
| --- | --- |
| **`tls_client_auth`** | Trust chain and subject DN/SAN per client registration |
| **`self_signed_tls_client_auth`** | Self-signed certificate/key registered with the AS |

**Prerequisite:** The AS must support applying this method to the **introspection endpoint**. Do not merely verify "TLS has a certificate" while skipping the mapping **certificate → registered resource server**.

### 8.1. Certificate Authentication Differs from Certificate-Bound Access Tokens

- **mTLS for RS authentication to the introspection endpoint:** the AS verifies **the querying resource server**.
- **mTLS-bound access token:** the RS verifies that the client presenting **token T** holds the certificate matching **T**'s `cnf` metadata.

An RS may use **mTLS to call introspection** while token T itself is a **Bearer access token** sent by a frontend. These are two different connections and two different identities. Never assume the RS's outbound certificate proves the end-user client owns T's key.

### 8.2. Authentication Through a Gateway/Service Mesh Needs a Clear Trust Model

~~~text
Orders RS --mTLS--> Gateway --TLS/mTLS--> AS

Which certificate does the AS see?
  - Original Orders RS cert?
  - Or the gateway's cert on the hop to the AS?
~~~

If mTLS terminates at a gateway, the AS usually sees only **the gateway's certificate on the final hop**. When client identity must be forwarded, a trusted mechanism is required: the gateway validates the RS cert, **strips caller-injected headers**, forwards identity over a protected channel, and prevents callers from bypassing the gateway. **Never accept an Internet-client-supplied `X-Client-Cert` as proof of mTLS.**

### 8.3. Certificate Rotation

Expired certificates or rotated keys can cause introspection to **fail across the board**, leaving the RS unable to validate new tokens. Monitor expiration, maintain dual-cert overlap per AS policy, test before cutover, and never disable certificate validation as a "quick fix."

## 9. Dedicated Bearer Credential to Authenticate the Caller, If Allowed by AS

Some ASs/implementations permit an RS to present a **dedicated access token for the introspection endpoint**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Bearer <rs-introspection-caller-token>
Content-Type: application/x-www-form-urlencoded

token=<end-user-access-token-to-check>
~~~

**The two tokens in the example serve two different purposes:**

- Header Bearer: **credential authenticating/authorizing the RS to call introspection** (per AS policy).
- Form `token`: **the access token T the RS asks to introspect**.

This is an **AS-dependent optional capability**, not a method RFC 7662 requires supporting. The caller token must have its issuer, audience, and scope/permissions verified by the AS; never place token T in the header to "self-authenticate with the very token under inspection."

### 9.1. Dedicated Policy Needed for Bearer Caller Credentials

If an RS uses a bearer caller token, ensure:

- The token is issued **specifically for the AS introspection API**, with an audience matching the AS endpoint/subsystem.
- Scopes/permissions only allow reading token state for appropriate resources.
- Short TTL, secure storage, rotation/revocation, and anti-theft protections.
- If the AS supports DPoP/mTLS binding for caller tokens, validate sender proofs per contract.
- Never allow an end-user's client token with normal business scopes to act as introspection authorization.

**RS Bearer authentication is not `active=true` for T.** The AS must verify the caller first before evaluating the queried token.

## 10. Discovery: Choosing the Right Introspection Endpoint and Methods

An authorization server may publish introspection metadata per **RFC 8414 — OAuth 2.0 Authorization Server Metadata**:

~~~json
{
  "issuer": "https://auth.example.com",
  "introspection_endpoint": "https://auth.example.com/oauth2/introspect",
  "introspection_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt",
    "tls_client_auth"
  ],
  "introspection_endpoint_auth_signing_alg_values_supported": [
    "RS256",
    "PS256"
  ]
}
~~~

This is **illustrative metadata** only. Fields may be omitted on a given AS; an AS advertising a method means only that **the method is supported at the endpoint level**, not that the current client is registered to use it.

### 10.1. Discovery Metadata Must Be Trusted Input

To avoid sending tokens or client credentials to a fake endpoint:

1. Maintain an **issuer trust registry/allowlist** from approved configuration.
2. Fetch metadata over **HTTPS**, verifying certificate/hostname and issuer identity per policy.
3. Use only **`introspection_endpoint` belonging to a trusted issuer** and matching the registered/permitted endpoint.
4. Never pull introspection URLs from `iss` inside an unverified JWT or browser query parameters.
5. Never follow arbitrary redirects from metadata/token endpoints that could leak bearers/secrets.
6. Consider blocking invalid internal/loopback access, DNS rebinding, and enforcing egress policies to mitigate **SSRF**.
7. Enforce timeouts/size limits on discovery and introspection; never let API calls block indefinitely.

### 10.2. Multi-Issuer Must Select the AS Before Sending the Token

An API may accept tokens from multiple trusted issuers. With opaque tokens, the RS **cannot necessarily read the issuer from the token**. It must have a trusted routing mechanism: endpoint partitioning, client registration, AS-defined token prefixes, or issuer selection from verified request context.

**Never fan out the same raw token to every AS arbitrarily**: tokens may leak to non-issuing providers, latency increases, and a token oracle emerges. If multiple issuers are required, design controlled lookup/routing and send the token only to the appropriate AS.

## 11. Authorizing the Introspection Caller by Resource and Token Type

**Successful caller authentication does not mean the caller may inspect every token.** The AS must enforce **separate access control** on the endpoint, for example:

~~~text
Introspection caller: orders-introspection-rs
Registered audience: https://api.example.com/orders
Allowed token purpose: access_token
Allowed metadata:
  active, iss, aud, exp, sub, scope, client_id

Not permitted:
  - introspect end-user refresh tokens
  - view metadata of tokens meant only for Payments API
  - retrieve email/phone/roles unnecessarily
~~~

**Illustrative policy template**, not mandatory RFC 7662 fields.

### 11.1. Applying the Principle of Least Privilege

Each RS should have:

- Its own introspection caller **identity** (client registration/credential).
- Allowed **audiences/resources** it may query.
- Allowed **token purposes/types** it may introspect.
- Only the **claims/metadata** actually needed for authorization.
- **Rates/quotas** tailored to real traffic.
- **Auditing/rotation** and isolated disabling upon compromise.

Never share a single `introspection-admin-secret` copied across all microservices. If leaked, an attacker turns the introspection endpoint into a system-wide metadata source.

### 11.2. AS Metadata Disclosure Rules

Example: Orders RS queries a token meant only for Payments:

~~~text
Caller: orders-introspection-rs  [authenticated]
Token:  aud=https://api.example.com/payments  [active elsewhere]

AS policy: caller is not permitted to introspect Payments tokens.
Response: restrict/withhold metadata; active=false
          or appropriate policy error per AS contract.
~~~

Under RFC 7662, **`active=false` can also reflect that the caller is not allowed to introspect the token**. The RS should not attempt to distinguish "token revoked" from "token meant for another resource" via the response to prevent leakage.

### 11.3. Refresh Tokens Are a Different Credential from Access Tokens

Refresh tokens are normally sent to the **token endpoint** to obtain new access tokens and **must never be used as Bearer credentials to call business APIs**. A refresh token may be viewed as active by the AS in the token endpoint's context, yet an RS must not accept it as an access token.

`token_type_hint=access_token` is only a hint, not proof of token type. If the AS supports introspection for multiple token types, the RS/API must have **trusted token purpose validation**: which resource endpoints, profiles, and clients/audiences a token is accepted for. Never rely solely on `token_type=Bearer` to separate access tokens from refresh tokens.

### 11.4. Audience and Scope at the RS Remain Separate Checks

After a trusted `active=true` response, the RS must still:

1. Verify `iss` and AS source per contract.
2. Verify `aud` contains the right API/resource; if the AS omits `aud` when the profile requires it, **fail closed or fix the contract with the AS** rather than inferring from the client request.
3. Check granted `scope` (not whatever scope the client once requested).
4. Distinguish **user-delegated vs. app-only principals**.
5. Check tenant, membership, object ownership, and business rules.
6. Check DPoP/mTLS sender binding if token T requires it.

**`active=true` is not a license to read every resource.** RS authentication at the introspection endpoint protects token-state queries; it does not replace business API authorization.

## 12. Java 17: Safe Introspection via HTTP Basic

The following example shows how the **Orders API** sends a token for inspection to the introspection endpoint and authenticates itself using the **RS's client ID/secret**. It uses Java `HttpClient`, UTF-8 form encoding, a fixed HTTPS endpoint, and disables redirect following.

To keep focus on **client authentication**, the code uses **Jackson `ObjectMapper`** to parse JSON. Jackson is an external dependency outside the JDK and must be declared in the application's build configuration. This is an **illustrative example**, not a complete OAuth SDK.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public final class OrdersIntrospectionClient {
    private static final URI INTROSPECTION_URI = URI.create(
        "https://auth.example.com/oauth2/introspect");

    private final HttpClient http;
    private final ObjectMapper mapper = new ObjectMapper();
    private final String basicAuthorization;

    public OrdersIntrospectionClient(
            String introspectionClientId,
            String introspectionClientSecret) {
        if (introspectionClientId == null
                || introspectionClientId.isBlank()
                || introspectionClientSecret == null
                || introspectionClientSecret.isBlank()) {
            throw new IllegalArgumentException(
                "Missing resource-server introspection credential");
        }

        String pair = form(introspectionClientId)
            + ":" + form(introspectionClientSecret);
        this.basicAuthorization = "Basic " +
            Base64.getEncoder().encodeToString(
                pair.getBytes(StandardCharsets.US_ASCII));

        this.http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    }

    public JsonNode introspect(String rawAccessToken)
            throws IOException, InterruptedException {
        if (rawAccessToken == null || rawAccessToken.isBlank()) {
            throw new IllegalArgumentException("Missing access token");
        }

        String formBody = "token=" + form(rawAccessToken)
            + "&token_type_hint=" + form("access_token");

        HttpRequest request = HttpRequest.newBuilder(INTROSPECTION_URI)
            .timeout(Duration.ofSeconds(8))
            .header("Authorization", basicAuthorization)
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                formBody, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

        if (response.statusCode() == 401
                || response.statusCode() == 403) {
            // Caller RS credential/policy problem;
            // DO NOT infer the state of rawAccessToken.
            throw new IllegalStateException(
                "Introspection caller authentication/authorization failed");
        }
        if (response.statusCode() != 200) {
            // 5xx, redirect, or other errors: DO NOT fail open.
            throw new IllegalStateException(
                "Introspection unavailable or rejected");
        }

        // Production must bound response body size before parsing.
        JsonNode root = mapper.readTree(response.body());
        JsonNode active = root == null ? null : root.get("active");
        if (active == null || !active.isBoolean()) {
            throw new IllegalStateException(
                "Malformed introspection response");
        }

        // Return parsed metadata only for internal security decisions.
        // Caller proceeds to check issuer, audience, scope, time, tenant.
        return root;
    }

    private static String form(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
~~~

### 12.1. Calling from the Backend Security Layer

~~~java
// ClientId/ClientSecret must come from a secret manager/protected config.
OrdersIntrospectionClient introspection =
    new OrdersIntrospectionClient(
        introspectionClientId,
        introspectionClientSecret);

JsonNode result = introspection.introspect(accessTokenFromRequest);

if (!result.get("active").booleanValue()) {
    throw new SecurityException("Access token not accepted");
}

// CONTINUE CHECKING: contract-bound iss/aud/scope/exp/token purpose,
// then tenant and object-level authorization.
// DO NOT treat active=true as allowRequest().
~~~

Variables `introspectionClientId`, `introspectionClientSecret`, and `accessTokenFromRequest` are **supplied by the calling layer**, not predefined global variables. The second snippet illustrates usage only, not a standalone Java class.

### 12.2. Limitations to Address in Production

1. **Secret storage:** never put real credentials into source, Git, images, test fixtures, or logs. Use an appropriate secret manager/workload identity.
2. **TLS:** let the JDK verify the AS CA/hostname; control the trust store and TLS settings, never use trust-all.
3. **Response size/schema:** limit body bytes, HTTP Content-Type, JSON depth/schema, and parse time to mitigate DoS.
4. **Connection pool:** use an application-lifecycle-managed HTTP client; never spin up a new connection pool per API request.
5. **Timeout/circuit breaker:** avoid unbounded retries; distinguish network/AS outages from inactive tokens.
6. **Token privacy:** never print `rawAccessToken`, request bodies, Basic headers, full responses, or user claims into exceptions/logs.
7. **Audience/scope/time:** mandatory checks **after** receiving `active=true`, per metadata contract.
8. **Cache:** if caching is desired, enforce TTL/revocation policies and protect the cache; never cache indefinitely.
9. **Authentication method:** this code supports only Basic; if the issuer requires JWT assertions/mTLS, substitute the matching HTTP authentication client.
10. **Error mapping:** `IllegalStateException` is illustrative; real applications need exception types separating **`401` token invalid** from **`503` dependency unavailable**.

### 12.3. Never Let Clients Choose the Introspection Address

Wrong:

~~~java
// Anti-pattern: URL supplied by the request caller.
URI uri = URI.create(request.getParameter("introspection_url"));
http.send(HttpRequest.newBuilder(uri) /* ... */.build(), handler);
~~~

Better: the endpoint is **allowlisted and bound to an issuer**, never taken from attacker-controlled requests/JWT headers. If opaque tokens do not reveal the issuer, use a **pre-designed** routing/trust registry rather than probing raw tokens across the Internet.

## 13. Spring Security Resource Server: Configuring Basic Introspection

With **Spring Boot 3 / Spring Security 6**, basic configuration for opaque token introspection typically looks like:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-introspection-rs
          client-secret: ${ORDERS_INTROSPECTION_SECRET}
~~~

`client-id`/`client-secret` here are **the Orders Resource Server's credentials for calling the AS**, not the `client_id` of the Reports App browser that requested the token. Placeholder `${ORDERS_INTROSPECTION_SECRET}` in YAML must resolve from a protected environment/secret manager; **never commit real secrets**.

### 13.1. Protecting API Routes

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersOpaqueResourceSecurity {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
~~~

Spring Security normally converts scopes returned by AS introspection into `SCOPE_` authorities. **Do not confuse** `hasRole("orders.read")` (which typically looks for `ROLE_orders.read`) with `hasAuthority("SCOPE_orders.read")`. Mapping depends on the version and shape of returned metadata.

**The configuration above is not enough to declare production safe**: you still must check issuer/audience/token purpose, tenant/ownership, timeouts, caching, CSRF/CORS per architecture, and how the RS authenticates to the AS. Spring cannot know tenant policy from the scope name `orders.read`.

### 13.2. Configuring mTLS or `private_key_jwt` in Spring

The Basic properties above **do not automatically enable mTLS or private-key JWT**. If the AS requires a different method, the resource server needs an appropriate **HTTP introspection client** and signer/TLS configuration, typically integrated through Spring Security's `OpaqueTokenIntrospector` mechanism.

Architectural steps:

~~~text
Incoming Bearer T
    -> Spring OAuth2 Resource Server filter
    -> custom/configured OpaqueTokenIntrospector
        -> mTLS / JWT-assertion client authentication
        -> trusted AS introspection endpoint
        -> strict schema and state validation
    -> validated Authentication/principal/authorities
    -> scope, audience, tenant, object-level authorization
~~~

**Never install an HTTP client that "disables certificate validation" just to make mTLS work.** You need proper trust stores, protected client key material, certificate mapping at the AS, and proxy topology controls. APIs/class constructors may vary by Spring version; verify against your actual version during implementation.

### 13.3. Never Test with Mock `jwt()` and Assume Introspection Was Tested

In Spring Security integration tests, mocking Authentication with `jwt()` or a mock principal skips outbound HTTP introspection, Basic/mTLS/JWT caller authentication, and AS policies. Also test:

- The Spring Security filter chain receiving a Bearer token;
- A real `OpaqueTokenIntrospector` or a test server simulating introspection;
- Valid and invalid outbound RS credentials;
- `active=true/false` and `401/403/timeout/5xx` from the AS;
- Scope/audience/tenant authorization at the API.

## 14. Distinguishing Introspection Caller Authentication from Token Validation

### 14.1. Offline JWTs May Not Require Introspection

An RS can verify a JWT access token **offline** via JWS signature, issuer trust, algorithm allowlist, JWKS, and claims. For valid JWTs whose TTL is acceptable to the architecture, **not every request needs to call the AS**.

However, if the RS wants to check **current grant or revocation state**, it can introspect JWTs **if the AS supports that token type**. In that case:

- JWT verification and introspection perform **different** checks;
- If policy requires both, conflicting results must **fail closed**;
- Do not skip audience/scope/token type validation simply because the AS returns active;
- Never use JWT header `jku` or unverified `iss` to decide the AS URL.

### 14.2. Opaque Tokens Usually Depend on AS Lookup/Introspection

Opaque tokens do not allow the RS to read claims directly by parsing the string. AS introspection returns state/metadata per contract; hence **RS client authentication at the endpoint** becomes a critical dependency for both availability and security.

A Basic secret rotation mistake can block all opaque token requests through the RS. **Never resolve this by disabling introspection when a request carries a token.** Instead, design secret rotation overlap, multi-instance deployment, backup credential policies, and safe timeouts/caching.

### 14.3. Access Tokens Differ from ID Tokens and Refresh Tokens

| Token | Intended Use | Should RS Accept It to Call APIs? |
| --- | --- | --- |
| **Access token** | Resource access permission per audience/scope | **Yes**, if valid profile and validation |
| **ID token** | OIDC client verifies user authentication result | **No**, never use in place of access token |
| **Refresh token** | OAuth client exchanges token at token endpoint | **No**, never use as Bearer access token |
| **JWT client assertion** | RS/client authenticates to corresponding AS endpoint | **No**, not a credential for calling business APIs |

An AS may return `active=true` for a refresh token when the caller is authorized and the profile permits introspecting it. The RS must never treat every `active=true` as **its own access token**.

## 15. Mandatory Metadata Under the Resource Server Contract

RFC 7662 defines `active` and numerous optional metadata fields. Systems must **agree on a minimum schema** for each API type and never fill missing fields with client-supplied data.

| Metadata | Why Does RS Need It? | Behavior If Missing/Invalid |
| --- | --- | --- |
| **`active` boolean** | Is it accepted by AS in this context? | Do not proceed if missing/not boolean |
| **`iss`** | Binds trusted issuer when profile requires | Deny if required by contract and missing/wrong |
| **`aud`** | Is the token meant for this specific RS? | Deny if RS requires explicit audience |
| **`scope`** | Does it hold the needed functional permission? | Missing permission → deny |
| **`exp`, `nbf`** | Expiration and start-of-validity timestamps | Apply time policies; never cache past expiry |
| **`sub`** | User/service principal identifier | Interpret per grant/profile; do not assume user |
| **`client_id`** | OAuth client issued the token | Do not infer business permissions directly |
| **`token_type`** | Bearer/token usage style per profile | Does not replace token-purpose validation |
| **Custom `tenant_id`** | Binds grant's organization | Verify against DB/resource; not standard across all ASs |
| **`cnf`** | Public-key/certificate confirmation if sender-constrained | Verify DPoP/mTLS proof if token requires it |

### 15.1. `active=true` Is Not Enough

Example:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://api.example.com/payments",
  "scope": "payments.read",
  "sub": "user-42"
}
~~~

The Orders API must reject; this token is **active for Payments**, not Orders. The fact that Orders RS credentials were authenticated by the AS does not substitute for audience binding.

### 15.2. Multi-Audience Tokens

Some profiles allow a token to carry multiple audiences. The AS and RS must enforce a contract on **multi-resource scopes** so a generic scope like `read` cannot be confused between Orders and Payments. The RS must not simply see Orders in `aud` and accept scopes not properly scoped to its resource under a cross-resource permission contract.

### 15.3. Tenant and Object-Level Authorization

A token with `tenant_id=acme`, `scope=orders.read` must not be usable to read Globex's orders:

~~~sql
SELECT *
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
~~~

`:verified_tenant_id` must come from a **verified grant/metadata source**, while the DB verifies the record belongs to that tenant. **Never treat a caller-supplied `X-Tenant-Id` header as authority.**

### 15.4. Is the Principal a User or a Workload?

A token from `client_credentials` may carry `sub` as a service principal or a dedicated client claim, depending on AS/token profile. If the Orders API has a "read my orders" endpoint, it must distinguish **user-delegated** from **app-only**. RS client authentication during introspection **does not turn an app-only token into a user token**.

## 16. Response Integrity and Preventing Privilege Tampering in Transit

Baseline RFC 7662 introspection responses are JSON over HTTPS. The resource server must trust responses only from the **right TLS-authenticated AS**, within the corresponding transaction, never from:

- JSON bodies supplied by the API client;
- Self-declared `X-User-Id` or `X-OAuth-Scope` HTTP headers;
- Shared caches writable by other RSs;
- Results from unrelated issuers;
- An un-allowlisted URL/host;
- Request-unbound callbacks/redirects.

### 16.1. JWT Introspection Responses Are a Separate Extension

**RFC 9701 — JWT Response for OAuth Token Introspection** can be implemented if supported by both AS and RS. In that profile, the RS must additionally verify the signature, issuer, audience, and claims of the **response JWT** per contract. This **does not replace** RS client authentication when sending the introspection request.

**Three distinct things that may all be JWTs:**

1. **JWT access token T** being queried.
2. **JWT client assertion** used by the RS to authenticate to the AS.
3. **JWT introspection response** if using an AS-supported extension.

Never reuse a single JWT validator across all three: each has **different issuers, audiences, token types, keys, and purposes**.

### 16.2. Certificate Pinning and Trust Stores

HTTPS requires verifying the AS chain and hostname. Certificate/key pinning should only be used with a **clear pin rotation/update process**, never as an ad-hoc replacement for CA validation. mTLS client authentication requires an additional key store for the RS certificate and AS certificate mapping.

**Never accept any arbitrary self-signed server cert just because the client uses `self_signed_tls_client_auth`.** TLS server identity and OAuth client certificate authentication are two different problems.

## 17. Gateway and Microservices Architecture

A system has an API gateway checking tokens in front of multiple microservices:

~~~mermaid
flowchart TD
    C["OAuth client application"] --> G["API Gateway / Resource Server"]
    G --> AS["AS introspection endpoint\nRS caller auth"]
    G --> ORD["Orders service"]
    G --> PAY["Payments service"]
    ORD --> DB1[("Orders DB")]
    PAY --> DB2[("Payments DB")]
~~~

The design must answer:

- Is the gateway the **only RS** calling introspection, or do individual services also introspect?
- For **which audiences** is the gateway's credential permitted to inspect tokens?
- How do backends trust **identity/claims** forwarded by the gateway without accepting spoofed Internet headers?
- If the gateway holds privileged introspection credentials, what is the blast radius if its secret leaks?
- Do services still enforce **object-level authorization**, rather than blindly trusting gateway-reported scopes?
- If the gateway is bypassed over the internal network, do backends still enforce authentication/authorization?

### 17.1. Never Forward Full Introspection Metadata via Untrusted Headers

Wrong:

~~~http
GET /internal/orders HTTP/1.1
Host: orders-internal.example
X-User-Id: admin
X-Scope: orders.write
X-Tenant-Id: globex
~~~

If backends accept these headers directly from any caller, an attacker can bypass the gateway. Enforce **network isolation**, strip/overwrite headers at the gateway, mutual authentication between gateway and service, signed identity assertions if designed, and appropriate internal authorization.

### 17.2. Each Microservice Introspecting Independently Has Trade-Offs

Pros: service-specific policies, reduced blind trust in the gateway. Cons: more outbound introspection calls, more credentials, and AS dependency. A central gateway can reduce load, yet **never reduces each service's responsibility to check business resources**.

### 17.3. Never Share One Basic Secret Across the Whole System

Each service should have an independent client registration/credential and permissions where architecture allows. Sharing one secret across the gateway, Orders, Payments, and Reporting creates a broad failure domain and makes per-service revocation on compromise difficult.

## 18. Unavailable AS: Never Fail Open

When the AS times out, returns 5xx, or the RS credential expires, the RS may **lack sufficient evidence to confirm token T is valid**.

~~~java
// WRONG - never use in production:
try {
    return introspectionClient.introspect(rawToken);
} catch (Exception error) {
    return allowWithAllScopes(); // FAIL OPEN
}
~~~

Never default the token to active or grant admin permissions because the AS is unavailable.

### 18.1. Error Types That Must Be Distinguished

| Outbound Introspection Result | Meaning | RS Handling |
| --- | --- | --- |
| HTTP 200, `active=true` | AS treats token as active in context | Continue checking metadata + resource permissions |
| HTTP 200, `active=false` | AS does not accept/disclose token | Reject token, typically API `401` |
| HTTP 401 (caller auth fail) | RS credential/method wrong/expired | Reject request; alert ops, do not assume token inactive |
| HTTP 403 (caller unauthorized) | RS lacks permission to call endpoint/token | Reject request; check permissions/AS policy |
| HTTP 429 (rate limit) | AS throttling traffic | Backoff/circuit-breaker, do not flood |
| HTTP 5xx | AS encountered an error | Fail closed, optionally return API `503` |
| Timeout/network failure | No token status decision | Fail closed, timeout and availability policy |
| HTTP 302/307 to another host | Endpoint changed/suspicious redirect | Never resend credentials/token to untrusted host |
| JSON lacking boolean `active` | Response violates contract | Fail closed; alert integration issue |

**Choosing RS-side API HTTP status:** `401 invalid_token` fits genuinely rejected tokens; when the **AS dependency fails to determine a result**, `503 Service Unavailable` may be used rather than telling the user their token is invalid. Exact HTTP mappings depend on the API contract; never disclose RS secrets/AS internals.

### 18.2. Timeouts, Retries, and Circuit Breakers

- Set connect/request timeouts and overall budgets fitting API latency.
- Retry network/5xx errors only within bounds; avoid retrying 401 invalid-credential responses.
- Exponential backoff/jitter and circuit breakers to prevent cascading traffic spikes against the AS.
- Protect thread pools/connection pools, bounding concurrency and queues.
- If a valid active cache exists, use it only under an **approved policy**; never extend TTLs when the AS is down.
- For sensitive actions, force fresh AS calls instead of using stale caches.

### 18.3. Do Not Turn the Entire API into a Token Oracle on AS Errors

The AS may withhold whether a token exists. The RS must not use internal error details to reveal to API callers which user owns a token, when it was revoked, or which RS client is checking it. Client-facing errors must stay minimal.

## 19. Caching Introspection Results Without Breaking Revocation

With opaque tokens, calling the AS on **every API request** can incur heavy latency and load. An RS can cache certain introspection results for a controlled duration, but **positive caching (`active=true`) creates a window accepting stale state** after token/grant revocation.

### 19.1. Revocation Timing Example

~~~text
10:00:00  Orders RS introspects T -> active=true, exp=10:15
10:00:01  RS caches for 60 seconds
10:00:20  User/admin revokes T's grant
10:00:40  RS still holds cached active=true
10:01:01  Cache TTL expires, RS introspects -> active=false
~~~

**RS client authentication does not automatically refresh stale caches.** Even when the AS knows a token is revoked, the RS may continue accepting it until TTL expires unless the architecture includes invalidation/push events.

### 19.2. Bounded TTL Formula

When the AS returns `exp` and the contract permits caching:

\[
\mathrm{TTL}_{cache}
= \min(\mathrm{TTL}_{policy},
       \max(0,\mathrm{exp}-\mathrm{now}))
\]

If `exp` is absent or invalid, **never cache indefinitely**. Choose a short policy-bound TTL or disable caching; check clock skew and token purpose. For sensitive operations, use fresh introspection or an additional state check.

| Cache Mode | Benefit | Risk |
| --- | --- | --- |
| No cache | Latest AS state per request | Latency, AS availability |
| Very short positive cache | Reduces load while limiting stale state | Revoked tokens remain accepted within TTL |
| Long positive cache | Optimizes latency | Revocation and membership changes propagate slowly |
| Short negative cache | Curbs random token spam | May hold inactive briefly when state changes |
| Push invalidation + TTL | Faster revocation | Event loss/ordering and fallback must be designed |

### 19.3. Cache Keys Must Not Rely on Exposed Raw Tokens

A key can use a protected fingerprint:

~~~text
cache_key = HMAC_SHA256(K_cache, raw_access_token)
namespace = trusted_issuer + introspection_caller + resource_policy
~~~

`K_cache` is a **dedicated cache key**, not a client secret, access-token signing key, or refresh token. The cache key namespace must separate issuer/RS caller/resource policy when the AS discloses **different metadata per caller**. An `active=true` result for Payments RS **must never be reused as validated for Orders RS**.

### 19.4. Never Cache General Business Authorization Conclusions

Caching introspection metadata and caching the decision "allowed to read order 42" are **two distinct problems**. A user can lose tenant rights or an order can change ownership while the token remains active. The resource server should check object-level policies against trusted data whenever required.

### 19.5. Never Extend Cache TTL on AS Failure

Wrong:

~~~text
if introspection_AS_is_down:
    use_any_previous_active_result_forever
~~~

This turns a stale cache into a revocation and expiry bypass. **Use only caches still unexpired per policy**, never extending indefinitely to preserve uptime.

## 20. Protecting RS Credentials and Introspection Data

### 20.1. Common Exposure Vectors

| Data | Where Does It Leak? | Impact |
| --- | --- | --- |
| Basic client secret | Source/Git, shell args, env dumps, ingress logs | Attacker can call introspection as the RS |
| JWT RS assertion | Proxy/HTTP logs, tracing, exception dumps | Unexpired copies can be replayed |
| JWT private key | Disk/keystore, CI artifacts, workload compromise | Attacker can sign new assertions |
| mTLS private key | Exported cert/key, container volume, bad file perms | Attacker can impersonate caller |
| Bearer caller token | APM/HTTP header capture | Attacker can query introspection until token expires |
| Raw token T | Form body logs, debug, cache keys, failed requests | Bearer token can be replayed at the API |
| Introspection response | Logs, shared cache, analytics, browser | Leaks subject, client, scope, tenant, PII |

**Never log full requests/responses and rely on "redacting in the UI"**; once data enters centralized logs, many people and systems can access it.

### 20.2. Credential Lifecycle

Recommended workflow:

1. Create a distinct identity/registration for each RS or trust domain as needed.
2. Select an appropriate method: Basic, JWT assertion, mTLS, or caller token per AS support.
3. Generate credentials/keys inside a protected secret manager, KMS/HSM, or PKI.
4. Grant the RS least privilege to introspect **only the right audiences/token types** and metadata.
5. Configure timeouts, redaction policies, allowlisted network egress, and auditing.
6. Rotate periodically with **controlled overlap** when the AS supports multiple active credentials/keys.
7. Decommission/revoke old credentials after rollout; inspect logs and secret replicas.
8. Upon compromise, disable the RS credential and assess which metadata/tokens were queried.

### 20.3. Rotating a Basic Secret

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant AS as Authorization Server
    participant RS as Orders RS
    O->>AS: Register new secret (overlap when supported)
    O->>RS: Update secret manager / deploy
    RS->>AS: Introspect with new secret
    AS-->>RS: active response or appropriate token state
    O->>O: Monitor 401s, error rate, latency
    O->>AS: Disable old secret after verification
~~~

If the AS **supports only one active secret**, rollout may need cutover/canary/maintenance mechanisms; never assume overlap is always available. When a credential expires, the RS **must never fall back to skipping introspection**.

### 20.4. Key Rotation with `private_key_jwt`

- Register the new public key/JWKS under the **exact client identity**.
- Restrict signing `alg`, key usage, key ID, and trust source.
- Switch the RS to the new private key after the AS sees the public key.
- Monitor signature/`invalid_client` errors and replay detection without logging assertions.
- Revoke the old key once valid traffic has drained.
- Maintain a **key compromise** and credential recovery plan.

### 20.5. mTLS Certificate Rotation

PKI must manage certificate renewal and verify CN/SAN/subject DN or pinned self-signed certificate mappings depending on the method. The **AS server certificate** and **RS client certificate** serve different purposes; rotating one side must never cause the application to disable certificate validation on the other.

## 21. Privacy, Data Minimization, and Token Oracles

The introspection endpoint can be highly sensitive: it links a **token value** to subjects, clients, scopes, expiry, audiences, and tenants. If anyone holding random tokens can query it, it becomes a **token oracle** for guessing valid tokens or harvesting user metadata.

### 21.1. The AS Must Protect Both Authentication and Disclosure

| Layer | Rule |
| --- | --- |
| Caller authentication | Only authenticated RSs may call |
| Caller authorization | Only RSs permitted may view their token types/audiences |
| Metadata minimization | Return just the claims the RS needs; omit unrelated email/phone/roles |
| Inactive response | Do not describe detailed causes to unauthorized parties |
| Rate limiting | Curb brute-force, token guessing, floods |
| Transport security | HTTPS, TLS validation, credential redaction |
| Audit | Track caller/result/latency, never raw tokens |
| Cache protection | Short TTLs, caller/issuer partitioning, PII protection |

### 21.2. Restricting Metadata per Caller

For example, an RS needs only:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "orders-api",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1800000900
}
~~~

Even if the AS stores email, date of birth, address, phone number, or account history, **the RS does not need to receive everything**. Maintain a per-API metadata schema/claims release policy; avoid passing a full OIDC profile merely to check `orders.read`.

### 21.3. Safe Auditing

Log fields such as:

~~~text
event=introspection_call
issuer_alias=internal-as
rs_caller_alias=orders-introspection-rs
method=client_secret_basic
result=active_true
duration_ms=<measurement>
cache_hit=false
correlation_id=<non-secret-id>
~~~

Do not log:

~~~text
authorization_header=<Basic-or-Bearer-credential>
raw_token=<access-token-value>
client_assertion=<jwt-assertion>
full_introspection_response=<subject-and-PII>
~~~

If token linkage is needed in audits, use a separately keyed HMAC fingerprint with access control/retention, never public metric labels.

## 22. Practical Scenarios

**Scenario A — RS calls introspection with token T itself in the Bearer header.**

The Orders API sends `Authorization: Bearer T` with body `token=T`. The AS requires RS Basic credentials and returns `401`.

**Analysis:** token T is the subject under inspection, not proof that Orders RS is authorized to introspect. Fix the RS's outbound authentication; do not alter T's status or bypass authentication.

**Scenario B — Orders RS secret is leaked.**

An attacker obtains valid Basic credentials and tries introspecting many Payments API tokens.

**Analysis:** The AS must enforce **per-caller audience/token-type policies** and rate limits, returning no subjects/PII of Payments tokens. Rotate/revoke the Orders secret and audit for token enumeration.

**Scenario C — `active=false` for a valid Payments token.**

Orders RS receives `false` even though the token may be active at the Payments API.

**Analysis:** This outcome matches the policy that **tokens not intended/permitted for disclosure to Orders** are hidden. Never assume the AS is broken or the token was globally revoked.

**Scenario D — JWT RS assertion has wrong `aud`.**

The assertion is signed properly with the token endpoint's `aud`, yet the AS requires the introspection endpoint as audience.

**Analysis:** The AS rejects the caller because audience violates the contract. Do not drop audience validation for "compatibility"; align metadata/registration.

**Scenario E — mTLS via gateway, yet AS only sees the gateway cert.**

Orders RS establishes mTLS to the gateway; the AS trusts an `X-Client-Cert` header from callers.

**Analysis:** Vulnerable to impersonation if the header can be spoofed. Require trusted identity propagation, header stripping, bypass prevention, and accurate certificate mapping.

**Scenario F — Secret rotation causes all APIs to return 401.**

Orders RS still uses the old Basic secret; the AS returns `401` on introspection. The backend returns `401 invalid_token` to every user.

**Analysis:** The root cause is a **caller authentication outage**, not that all access tokens are invalid. Fix secret deployment/rotation, distinguish dependency errors, fail closed, and return an appropriate service response.

**Scenario G — AS downtime, developer enables fail-open.**

All unknown tokens are accepted to preserve uptime.

**Analysis:** Creates a security bypass; must fail closed, using timeouts/backoff/circuit breakers and caches only within approved TTLs.

**Scenario H — RS uses another caller's cache.**

Payments RS introspects a token and caches `active=true`; Orders RS shares the raw-token cache to skip AS checks.

**Analysis:** Breaks per-caller disclosure/audience policy. Partition caches by issuer, caller, resource, and policy; each RS must still check audience/authorization itself.

**Scenario I — SPA wants to call introspection directly.**

Frontend wants to embed the client secret in JS to check login status inside the browser.

**Analysis:** Public clients cannot keep secrets; never give RS credentials to an SPA. Move checks to the backend/BFF and return minimal UX state.

**Scenario J — Refresh token accepted as Bearer by RS.**

The AS may return active status for a refresh token to a permitted caller, yet the Orders API accepts it as an access token.

**Analysis:** Missing token-purpose validation. The RS must accept only valid access tokens for the right resource, never relying solely on `active` or `token_type_hint`.

**Scenario K — AS returns a JWT introspection response.**

The RS only Base64url-decodes the JWT payload without verifying the response's signature/issuer/audience.

**Analysis:** If using RFC 9701, the response JWT requires full profile validation. Outbound client authentication remains a separate layer.

**Scenario L — Token revoked while RS uses cached `active=true`.**

Cached for 30 minutes even though the access token had 5 minutes left and fast revocation was required.

**Analysis:** Wrong TTL and stale metadata may even outlast expiry; use `min(policyTTL, exp-now)`, invalidation/short TTLs, and security SLAs.

## 23. Mandatory Test Suite

| Test Case | Expectation |
| --- | --- |
| Valid RS Basic credential, active token with right audience | AS returns active + permitted metadata; RS checks policy |
| Wrong RS Basic credential | AS rejects caller, discloses no token metadata |
| Revoked RS credential | Cannot continue introspecting |
| Caller omits credential when endpoint requires it | AS rejects request |
| Client ID sent without proof | Insufficient to authenticate confidential RS |
| HTTP Basic with special chars in ID/secret | Form-encoded per RFC 6749 |
| Both Basic and `client_secret_post` in one request | Reject if violating contract/multiple methods |
| RS registered for Basic sends JWT assertion | Reject if method is not allowed |
| JWT client assertion valid signature, valid claims | AS authenticates RS per registration |
| JWT client assertion wrong `iss`/`sub` | Reject |
| JWT assertion `aud` targeting wrong endpoint | Reject |
| JWT assertion past `exp` or before `nbf` per policy | Reject |
| JWT assertion `alg=none` | Reject |
| HS256↔RS256 algorithm/key confusion | Reject |
| Overlapping `kid` between Orders/Payments RS | Never use key from wrong registration |
| JWT assertion containing attacker `jku` | Never fetch arbitrary URL/trust key |
| Replay of same JWT assertion/`jti` | Detect/reject per replay policy |
| Multiple AS nodes receiving assertion with same `jti` | Consistent replay cache/atomicity |
| Valid mTLS certificate matching registered RS | AS authenticates and authorizes properly |
| mTLS certificate wrong SAN/subject/client mapping | Reject |
| Expired mTLS certificate/wrong trust chain | Reject |
| Caller injects `X-Client-Cert` | Cannot impersonate RS |
| Basic RS secret shipped to browser SPA | Security test fails |
| Caller uses dedicated Bearer credential per policy | Accepted if supported by AS |
| Caller uses Bearer token T as its own auth illegally | Reject; never treat token T as RS credential |
| Active token for Payments queried by Orders RS | No Payments metadata leaked / denied for Orders API |
| AS returns `active=false` | RS rejects token, typically API 401 |
| AS returns 401 on RS caller auth failure | RS does not treat as `active=false` for T or fail open |
| AS returns 403 due to missing RS disclosure permission | No token metadata returned |
| AS timeout/5xx | RS fails closed; applies dependency error handling |
| AS returns HTTP 302 to unknown host | Do not forward token/secret |
| AS returns JSON missing `active` or wrong type | RS fails closed |
| AS returns `active=true` yet missing required `aud` | RS rejects |
| AS returns `active=true` yet missing scope | RS rejects operation lacking scope |
| Refresh token introspected `active=true` | Business RS does not accept as access token |
| OIDC ID token sent to API | RS rejects token type/audience |
| Access token past `exp` | RS rejects, even with old cache |
| Token revoked after positive cache | Test stale TTL/invalidation per policy |
| Payments RS cache read by Orders RS | Reject cross-caller cache |
| Multi-issuer RS receives opaque token | Trusted routing, no arbitrary fan-out |
| Introspection response has out-of-contract PII | AS minimizes metadata; privacy test |
| Client secret/raw token appears in logs/APM/cache keys | Security test fails |
| DPoP/mTLS-bound access token missing sender proof | RS rejects |
| Resource record belongs to another tenant | RS rejects object-level access |
| Key/secret rotation with proper overlap | Zero uncontracted downtime; old key revoked |
| RS client compromise | AS can revoke caller, audit, and restrict disclosure |
| RFC 9701 JWT response selected yet invalid signature | RS rejects |

### 23.1. Testing Layers

**Unit tests:** Basic encoding, JWT assertion claims, metadata schema, audience/scope validation, cache TTL, error classification.

**AS integration tests:** caller authentication via Basic/JWT/mTLS, per-RS permissions, permitted token types, and response metadata minimization.

**Spring/Java integration tests:** real outbound HTTP client, Spring Security filter chain, malformed responses, 401/403/timeout/5xx.

**Network/proxy tests:** trusted TLS chains, certificate mapping, no redirect credential forwarding, SSRF/egress policies, log redaction.

**Concurrency/operations tests:** JWT assertion replay across AS nodes, secret rotation, AS outages, cache invalidation.

**Business authorization tests:** valid `aud`, missing scope, app-only vs. user principal, wrong tenant, wrong object ownership, and sender constraints.

**Never put production tokens/client secrets into test fixtures or screenshots.** Mocking a Spring `Authentication` while skipping outbound introspection does not verify the **RS → AS** security layer covered in this lesson.

## 24. Production Checklist: Authenticating Introspection Callers

1. **Four clear roles:** client/API caller, resource server, authorization server, resource owner; never mix credentials.
2. **Trusted AS endpoint:** `introspection_endpoint` allowlisted/discovered from trusted issuer, HTTPS/TLS validation, and SSRF protection.
3. **Separate caller identity:** each RS/trust domain has dedicated registration and introspection credentials.
4. **Choose permitted method:** Basic, JWT assertion, mTLS, or bearer caller credential **only when supported by the AS**.
5. **Never use token T as caller credential:** `token=T` stays in the form; separate authentication goes in header/mTLS/assertion per contract.
6. **Client authentication is insufficient:** AS also checks which **token types, audiences/resources**, and metadata the RS may introspect.
7. **Least-privilege disclosure:** do not return unneeded subject/PII/scopes; `active=false` may mask tokens the caller is unauthorized to see.
8. **Safe JWT assertions:** client-bound algorithm/key allowlist, `iss/sub/aud/exp`, `jti` replay checks per policy, anti-key-injection.
9. **Proper mTLS trust boundaries:** cert chain/identity registration, proxy termination never trusts spoofed headers.
10. **Secret/key management:** secret manager, KMS/HSM/PKI, rotation, overlap/cutover, and emergency revocation.
11. **Redaction at every hop:** Basic headers, client assertions, token T, and introspection responses/PII never logged.
12. **Proper RFC 7662 request:** POST form encoding, `token`, optional `token_type_hint`, and response schema.
13. **Distinguish errors:** HTTP 200/`active=false` differs from HTTP 401/403 caller errors and AS timeouts/5xx.
14. **Fail closed:** never allow requests when AS authentication or introspection is unavailable; safe timeouts/retries/circuit breakers.
15. **Policy-bound cache:** TTL never exceeds `exp`, partitioned by issuer/RS caller/resource; never use stale responses indefinitely.
16. **RS self-verification:** issuer, audience, scope, expiry, token purpose, principal type, tenant, object-level policy.
17. **Sender binding if present:** DPoP/mTLS on token T verified at RS, never confused with RS → AS mTLS.
18. **Multiple issuers:** route tokens to the right trusted AS; avoid leaking tokens via fan-out.
19. **JWT introspection responses:** if using the extension, verify signature/issuer/audience/type per profile.
20. **Integration/security tests:** wrong secret, wrong method, replay, TLS spoofing, wrong audience, malformed JSON, outage, cache, and revocation.

## 25. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): request/response, `active`, caller authentication requirements, authorization, and security considerations.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, client authentication, and HTTP Basic/form encoding.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `introspection_endpoint`, authentication methods, and discovery.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT client assertions, `iss/sub/aud/exp`, and signature validation.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `private_key_jwt` and `client_secret_jwt` in OIDC client authentication.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): certificate client authentication and certificate-bound access tokens.
- [RFC 9701 — JWT Response for OAuth Token Introspection](https://www.rfc-editor.org/rfc/rfc9701): signed JWT introspection responses when supported by profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat model, token theft/replay, and security best practices.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation differs from checking `active` and from RS credential rotation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer API requests and 401/403 error semantics.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token issuer/audience/claims validation.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens and replay proofs.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding.
- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Spring introspection integration and resource-server configuration.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): access tokens do not replace object authorization.

**Remember:** **Client authentication for introspection answers "which resource server is asking the authorization server?"**, independently of "is the queried access token valid?". RFC 7662 requires protecting the introspection endpoint; Basic, JWT assertion, mTLS, or other caller credentials are valid only per the AS's registration/profile. **Never use token T as the RS authentication credential, never mistake a 401 caller error for `active=false`, never disclose metadata to an RS with the wrong audience, and never fail open on AS errors.** After receiving a trusted response, the RS must still verify **issuer, audience, time, scope, token purpose, tenant, resource permissions, and sender binding if applicable**.
