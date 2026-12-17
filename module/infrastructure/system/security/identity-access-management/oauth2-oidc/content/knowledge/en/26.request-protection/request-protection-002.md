# JWT-Secured Authorization Request and Request Objects

JWT-Secured Authorization Request (JAR), standardized in RFC 9101, enables a client to encapsulate OAuth 2.0/OIDC authorization request parameters into a signed JWT Request Object. Instead of placing all critical parameters separately in the browser URL, the client can send the JWT via the `request` parameter or reference the JWT via `request_uri`. The authorization server (AS) verifies the issuer, signature, expiration, and parameters before processing the request.

JAR protects the integrity and origin of an authorization request, particularly for parameters that affect the login flow such as `redirect_uri`, `scope`, `response_type`, `state`, `nonce`, `code_challenge`, and `claims`. However, JAR does not replace PKCE, state, nonce, client authentication, or consent. A JWT only provides confidentiality when encrypted; signing a JWT does not hide its contents from observers of the URL or request.

## 1. Problems with Standard Authorization Requests

In the Authorization Code Flow, the browser is typically directed to the authorization endpoint with parameters such as:

```text
response_type=code
client_id=web-client
redirect_uri=https://app.example.com/callback
scope=openid profile orders.read
state=RANDOM_STATE
nonce=RANDOM_NONCE
code_challenge=PKCE_CHALLENGE
code_challenge_method=S256
```

These parameters are usually passed via query string or form. They can appear in browser history, proxy logs, monitoring systems, screenshots, or intermediaries. Long URLs also cause difficulties when a request contains many claims, resources, or authentication policies.

If authorization parameters are altered, mixed from multiple sources, or interpreted inconsistently, the client can face risks such as incorrect redirects, requesting unintended scopes, bypassing PKCE binding, or applying the wrong authentication level. JAR packages the parameters into a signed Request Object so the AS validates the content as a single unified object.

## 2. What Is a Request Object?

A Request Object is a JWT containing the authorization request parameters. It is created by the client and processed by the AS according to JAR rules. A Request Object typically contains the following OAuth/OIDC parameters:

| Parameter | Meaning |
|---|---|
| `response_type` | Requested response type, e.g., `code`. |
| `client_id` | Client identifier in the authorization request; the AS matches it against the registered client. |
| `redirect_uri` | URI receiving the authorization response; must match client registration. |
| `scope` | Requested permission scopes, e.g., `openid profile orders.read`. |
| `state` | Value used by the client to correlate the callback with the initiated transaction. |
| `nonce` | OIDC value binding the ID token to the Authentication Request. |
| `code_challenge`, `code_challenge_method` | PKCE information binding the authorization code to the initial transaction. |
| `prompt`, `max_age` | Requested interaction behavior or authentication freshness. |
| `claims` | Requests for specific claims in the ID token or UserInfo. |
| `resource` | Requested resource/audience if the AS supports Resource Indicators. |

A Request Object is not an access token, ID token, or client assertion. It only describes the authorization request. The AS must not issue a token simply because it received a validly signed JWT; the AS still must check the client, redirect URI, consent, scope, policy, and all conditions of the authorization flow.

Abbreviated payload example:

```json
{
  "iss": "web-client",
  "aud": "https://id.example.com",
  "iat": 1796396400,
  "exp": 1796396700,
  "jti": "req-unique-7b31",
  "response_type": "code",
  "client_id": "web-client",
  "redirect_uri": "https://app.example.com/callback",
  "scope": "openid profile orders.read",
  "state": "RANDOM_STATE",
  "nonce": "RANDOM_NONCE",
  "code_challenge": "PKCE_CHALLENGE",
  "code_challenge_method": "S256"
}
```

These values are illustrative only. In JAR, `iss` must identify the client that created the Request Object and be matched against `client_id`; `aud` must identify the receiving AS per contract. The AS must check expiration and required JWT claims per RFC 9101/the applicable profile. `jti` can support detecting request object reuse when required by deployment policy.

## 3. Signing Request Objects and Verifying Signatures

JAR uses JWS-signed JWTs so the AS can verify that the request content has not been tampered with and was created by the client holding the corresponding key. The client registers a public key or verification method with the AS; the private key is protected on the client side.

General procedure:

1. The client constructs the required authorization request parameters.
2. The client builds the JWT Request Object, setting issuer and audience per the JAR contract.
3. The client signs the JWT using the registered key and algorithm.
4. The client sends the Request Object via `request` or references it via `request_uri`.
5. The AS identifies the client from trusted configuration, retrieves the corresponding verification key, and verifies the signature.
6. The AS validates issuer, audience, time, algorithm, client registration, and request parameters.
7. The AS continues the normal authorization flow: authenticating the user if needed, consent, policy, and issuing the authorization response.

The AS must enforce an algorithm allowlist and check compatible key types. Never accept `alg=none`, never allow an unverified token to freely choose the algorithm, and never fetch keys from arbitrary URLs in the JOSE header. `kid` is only a hint to select a key from the already-registered/trusted key set.

### JAR Does Not Automatically Authenticate a Confidential Client in All Cases

A Request Object signature proves possession of the corresponding signing key. The level of trust depends on how client registration and key management are performed. For a public client running on a user device, a private key embedded in the app can be extracted; a signature from such an embedded key must not be treated as proof that the client can keep secrets like a confidential client.

JAR also does not replace client authentication at the token endpoint. When exchanging the authorization code, a confidential client must still authenticate using its registered method; a public client still uses the public client model and PKCE.

## 4. Sending a Request Object via the `request` Parameter

With pass-by-value, the client places the entire signed JWT in the `request` parameter at the authorization endpoint. The request URL can contain `client_id` alongside `request`:

```text
GET /authorize?
  client_id=web-client&
  request=SIGNED_REQUEST_OBJECT_JWT
```

Abbreviated HTTP example:

```http
GET /authorize?client_id=web-client&request=eyJhbGciOiJSUzI1NiJ9... HTTP/1.1
Host: id.example.com
```

The AS verifies the Request Object and extracts authorization parameters from the JWT content. If a parameter appears both outside and inside the Request Object, the AS must apply JAR precedence rules rather than arbitrarily merging the two values; the parameters protected inside the Request Object are the integrity-protected source. Clients should not send conflicting values or rely on differing provider behaviors.

Pass-by-value is simple and does not require the AS to fetch the request from the client's server, but the JWT still travels in the front channel. If the Request Object is not encrypted, the payload is readable by anyone observing the URL. The URL can also become too long when the request contains many claims or data.

## 5. Sending a Request Object via `request_uri`

With pass-by-reference, the client hosts the Request Object at a URI and sends the `request_uri` parameter pointing to that resource:

```text
GET /authorize?
  client_id=web-client&
  request_uri=https%3A%2F%2Fapp.example.com%2Frequests%2Fobj-7b31.jwt
```

The AS fetches the URI, receives the JWT, and verifies it just like the pass-by-value case. This reduces authorization URL size, but adds a network fetch step from the AS to a URI provided or registered by the client.

The client must ensure the Request Object is available at the URI for as long as needed and does not change after creating the transaction. The URI should be short-lived, must not contain secrets or sensitive tokens in the path/query, and must not be reused outside policy bounds. The AS needs to limit response size, timeout, redirect count, and fetch conditions.

### SSRF Risk When the AS Fetches `request_uri`

If the AS fetches an arbitrary URI supplied by an external request, an attacker can attempt to make the AS access internal resources or sensitive metadata endpoints. This is Server-Side Request Forgery (SSRF).

Defensive measures:

- Only accept `request_uri` values matching URIs or URI patterns registered for the client, per AS policy.
- Require HTTPS and verify TLS; disallow schemes such as `file:`, `ftp:`, or unapproved internal schemes.
- Block loopback, link-local, private network addresses, and cloud metadata endpoints unless intentionally allowlisted.
- Validate DNS resolution and protect against DNS rebinding; do not check only the initial hostname string.
- Limit redirects, or disallow redirects; if allowed, validate each destination against the same policy.
- Set timeouts, content size limits, and fetch count limits.
- Do not send AS cookies, Authorization headers, or internal credentials to external hosts.
- Do not log URLs containing transaction IDs or sensitive data in public logs.

The AS must not treat `request_uri` as trusted merely because the URL looks like the client's domain. Signature verification of the Request Object remains mandatory after fetching the content.

## 6. JAR and Pushed Authorization Requests (PAR)

JAR and PAR both help protect authorization requests, but they solve different parts of the problem:

- **JAR (RFC 9101):** encapsulates authorization parameters inside a signed, optionally encrypted JWT Request Object, sent via `request` or `request_uri`.
- **PAR (RFC 9126):** the client sends the authorization request directly to the AS's PAR endpoint over a back channel; the AS returns a short-lived `request_uri` for the browser to use at the authorization endpoint.

In PAR, the request is delivered to the AS before the browser redirect. The AS stores the request and returns a reference URI issued by the AS itself. The browser then only needs to carry `client_id` and `request_uri` to the authorization endpoint. This reduces parameter exposure in URLs, reduces front-channel tampering risks, and avoids overly long URLs.

JAR and PAR can be combined: the client sends a signed Request Object inside a PAR request; the AS verifies and stores the request; then the AS returns a PAR `request_uri`. Do not confuse a pass-by-reference JAR `request_uri` with a `request_uri` issued by a PAR endpoint:

| Characteristic | JAR `request_uri` | PAR `request_uri` |
|---|---|---|
| URI source | Client provides/registers a URI hosting the Request Object. | Authorization server returns it after receiving a PAR request. |
| Who fetches the content? | The AS fetches the Request Object at the client's URI. | The AS already received the request via the back channel; the browser sends the reference URI back to the AS. |
| Primary risk | SSRF and external URI fetching if the AS does not restrict it. | Protecting the PAR endpoint, client authentication, lifetime, and single-use of the reference URI. |
| Relationship to JWT | Content at the URI is a Request Object JWT. | The request is stored at the AS; it may contain a JAR object, though this is not required merely because PAR is used. |

PAR does not replace PKCE, state, or nonce. The client must still bind the authorization code, callback, and ID token according to the flow.

## 7. Signing and Encrypting Request Objects

JWS signing protects integrity and origin using a registered key; it does not hide the payload content. If the request contains data that must be kept confidential from the front channel or observers, the system can use JWE to encrypt the Request Object for the AS.

| Mechanism | Protects | Does Not Protect |
|---|---|---|
| JWS signature | Detects tampering and verifies signature using a trusted key. | Does not hide payload; anyone with the JWT can still read the content if only signed. |
| JWE encryption | Hides content from parties without the decryption key. | Does not prove who created the content without a suitable authenticating signature. |
| JWS combined with JWE | Can protect both origin and confidentiality in the proper JOSE order. | Does not replace client verification, redirect URI, PKCE, or consent. |

When both signing and encrypting, apply the agreed JOSE order and profile: normally sign the content first and then encrypt the result for the AS. The AS decrypts, then verifies the client's signature. Signing/encryption algorithms must be allowlisted; the AS encryption key and client signing key have separate lifecycles.

Do not place passwords, access tokens, refresh tokens, or unnecessary data inside a Request Object. Even when encrypted, still minimize data and protect logs, backups, endpoints, and keys.

## 8. Parameters That Need Protection and Validation

JAR is especially useful for protecting parameters that affect security and the authorization experience:

| Parameter | Check at AS/RP | Risk if Modified or Mishandled |
|---|---|---|
| `redirect_uri` | Match against URI registered for the client; no arbitrary wildcards. | Authorization response sent to an attacker's endpoint. |
| `scope` | Verify client is allowed to request it and apply consent/policy. | Requesting permissions beyond need or policy. |
| `response_type` | Accept only registered/supported flows. | Downgrading or switching to an unintended flow. |
| `state` | Random value bound to transaction and checked at callback. | CSRF or callback not bound to the original request. |
| `nonce` | Verify in ID token when required by the OIDC flow. | Replay or binding an ID token into the wrong session. |
| `code_challenge` | Use PKCE `S256`, verifier kept at client. | Authorization code stolen and exchanged by another client. |
| `prompt`, `max_age` | Enforce interaction and authentication freshness policies properly. | Bypassing re-authentication or interaction requirements. |
| `claims` | Request only necessary claims and check provider capabilities. | Over-collection of data or expectations for ungranted claims. |
| `resource` | Check allowed resource/audience. | Token issued for an unintended resource. |

The AS must validate `client_id` in the authorization request and bind it to `iss` of the Request Object per JAR. `aud` must target the receiving AS. Time claims such as `exp` and `iat` must be checked per profile and policy; Request Objects should be short-lived to reduce replay risk.

## 9. JAR Does Not Replace Other Protections

JAR protects the content of the authorization request, while each other mechanism addresses a distinct risk:

| Mechanism | Purpose | Relationship to JAR |
|---|---|---|
| PKCE | Binds the authorization code to the client instance that generated the verifier. | Still required for public clients and recommended in Authorization Code Flow. |
| `state` | Links callback to the RP-initiated transaction and mitigates CSRF. | Must still be generated, stored, and verified. |
| OIDC `nonce` | Binds the ID token to the Authentication Request. | Must still be verified in the ID token when used. |
| Client authentication | Identifies confidential clients at endpoints requiring authentication. | A JAR signature does not replace authentication at the token endpoint. |
| Consent and authorization policy | Determines whether the user/client is granted permissions. | Request Object only carries the request; the AS still decides whether to grant or deny. |
| Redirect URI validation | Restricts where the authorization response is sent. | Even if the URI is inside a signed JWT, the AS must still match it against registration. |
| PAR | Sends the request to the AS over the back channel and returns a short-lived reference URI. | Can be combined with JAR to increase front-channel protection. |

If a client signs a Request Object containing an invalid `redirect_uri` or overly broad scopes, a valid signature does not make that request valid. The AS must still check client registration, consent, policy, and resources. Likewise, JAR does not stop an attacker from stealing an authorization code if the client skips PKCE.

## 10. Common Mistakes and Deployment Checklist

Common mistakes:

- Treating a Request Object as an access token or ID token.
- Thinking Base64URL or a JWS signature makes the payload confidential.
- Trusting `iss`, `aud`, `kid`, or `alg` without cross-checking client registration and issuer metadata.
- Failing to check signature, expiration, or audience of the Request Object.
- Accepting an arbitrary `request_uri`, creating SSRF from the AS into internal networks.
- Not limiting redirects, timeouts, or size when the AS fetches the request object.
- Allowing parameters outside the JWT to override or conflict with protected parameters inside the Request Object.
- Confusing a client-supplied JAR `request_uri` with an AS-issued PAR `request_uri`.
- Assuming JAR replaces PKCE, state, nonce, client authentication, or consent.
- Embedding a shared private key in a public client and then treating the client as confidential.

Pre-deployment checklist:

1. Request Objects are signed with registered keys; the AS accepts only allowlisted algorithms.
2. The AS checks that `iss` matches the client ID, `aud` targets the AS, and expiration and claims conform to JAR/profile.
3. External `client_id` and client info in the Request Object are bound together; requests from different clients cannot be mixed.
4. Critical parameters such as `redirect_uri`, `scope`, `state`, `nonce`, and PKCE are protected in the Request Object and checked against policy.
5. If passed via `request`, URL length, logging, and payload confidentiality are evaluated.
6. If passed via `request_uri`, the URI is registered/allowlisted, HTTPS, and protected against SSRF, DNS rebinding, and redirect abuse.
7. Request Objects have short lifetimes and appropriate replay protection; requests are not reused outside the intended transaction.
8. If confidentiality is needed, use JWE per profile; do not confuse signing with encryption.
9. PAR and JAR are properly distinguished; if combined, validate both the pushed request and the short-lived reference URI.
10. Authorization Code Flow still uses PKCE `S256`; callback still checks `state`; OIDC clients still check `nonce`.
11. The AS continues to check consent, scope, redirect URI, resource, and policy before issuing codes/tokens.
12. Tests cover invalid signatures, wrong issuer/audience, expired tokens, internal `request_uri`, redirects, replay, and conflicting parameters.

JAR turns the authorization request into a verifiable JWT object, helping the AS know exactly which client created the request and what content was signed. Passing via `request` avoids a fetch from the client; passing via `request_uri` shrinks the URL but requires strict fetch controls. PAR can complement this by moving the request over the back channel. When JAR is implemented alongside PKCE, state, nonce, redirect URI validation, and consent, it strengthens authorization flow integrity without dropping other necessary defenses.
