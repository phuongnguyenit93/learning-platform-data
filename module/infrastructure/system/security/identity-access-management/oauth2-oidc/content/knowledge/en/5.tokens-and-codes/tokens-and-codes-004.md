# ID Tokens and Authentication Evidence for Clients

In OpenID Connect (OIDC), an **ID token** is a token issued by an OpenID Provider (OP) to deliver to the client evidence of a user authentication event. The client uses the ID token to determine which issuer performed the authentication, who the authenticated subject is, and details related to that authentication event. An ID token is typically a signed JWT, though the client may only trust it after thoroughly verifying its signature, issuer, audience, expiration, and login request bindings.

An ID token is not an access token. It is issued for the OIDC client and carries that client as its audience; an access token is used to access APIs or protected resources. Distinguishing the purposes of these two tokens is critical to avoid confusing login evidence with API-calling permissions. OAuth 2.0 focuses on authorization, while OIDC adds an authentication layer and the ID token format so clients receive authentication results under a unified protocol.

## 1. What Does an ID Token Prove?

When a user logs in via OIDC, the client redirects the user to the OP with an authentication request. The OP executes its authentication workflow according to its policies, which may include passwords, passkeys, multi-factor authentication, or federated login. Upon completion, the OP issues an ID token to the client. This token is a signed assertion by the OP regarding the subject and the authentication event, scoped to the specified audience.

An ID token typically helps the client determine:

- **Who authenticated:** the `sub` claim identifies the subject within the issuer's scope.
- **Who issued the evidence:** the `iss` claim identifies the OP that issued the token.
- **Which client the evidence is for:** the `aud` claim identifies the audience, typically containing the application's `client_id`.
- **During what time window the token is valid:** time claims such as `iat`, `exp`, and when requested, `auth_time`.
- **Whether the token belongs to the exact pending login request:** the `nonce` claim matches the nonce sent by the client in the Authentication Request.
- **Additional context about the session or authentication level:** may include `acr`, `amr`, `sid`, or other claims depending on the OP and policies.

An ID token is authentication evidence sent by the OP to the client; it is not a complete record of the user entering a password or performing authentication steps. A client should not infer that a specific authentication method was used if the token lacks a clearly defined claim and the OP does not guarantee the meaning of that claim.

The user identifier should be formed from the **`iss` + `sub`** pair. `sub` is a stable subject identifier within the issuer's scope, not necessarily unique across all OPs. Do not use email, display name, or phone number as a global account key because those attributes can change, collide, or remain unverified.

## 2. Structure and Key Claims

ID tokens are typically represented as digitally signed JWTs using JWS Compact Serialization. A signed JWT has three dot-separated parts: header, payload, and signature. In some configurations, an ID token is also encrypted with JWE after signing; JWE Compact Serialization has five parts. The header typically specifies the signing algorithm (`alg`) and key ID (`kid`); the payload contains claims; the signature lets the recipient verify whether the token was signed by the corresponding key. With an unencrypted JWS, header and payload contents are readable after Base64URL decoding, so a signature does not equate to encryption or confidentiality of the data.

Illustrative payload example:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": "orders-web-client",
  "exp": 1796400000,
  "iat": 1796396400,
  "auth_time": 1796396100,
  "nonce": "n-0S6_WzA2Mj",
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "otp"]
}
```

The values above are placeholder data. Core and optional claims carry distinct meanings:

| Claim | Meaning | How the Client Uses It |
|---|---|---|
| `iss` | Issuer that issued the ID token. | Match exactly against the configured trusted issuer or discovery metadata. |
| `sub` | Subject identifier within the issuer's scope. | Combine with `iss` to identify the account; do not treat as a global identifier. |
| `aud` | Audience permitted to receive and use the token. | Must contain the `client_id` of the verifying client. |
| `exp` | Expiration timestamp. | Reject expired tokens, accounting for minor clock skew per policy. |
| `iat` | Timestamp when the token was issued. | Check reasonableness, e.g., not too far in the future. |
| `auth_time` | Timestamp when the OP authenticated the user. | Verify freshness when `max_age` was requested or required by policy. |
| `nonce` | Value binding the ID token to the Authentication Request. | If the client sent a nonce, it must verify an exact match. |
| `azp` | Authorized party, typically the client to which the token was issued. | Check when present; especially important when `aud` has multiple values. |
| `acr` | Authentication level or context per OP convention. | Use only when the client understands and trusts the value's meaning per agreement with the OP. |
| `amr` | Authentication methods performed, per OP convention. | Do not infer meaning on your own if the OP does not define the value's semantics and assurance. |
| `sid` | Session identifier at the OP in some implementations. | Can be used to correlate logout events or session management if supported. |
| `at_hash`, `c_hash` | Hash values binding an access token or authorization code to the ID token in some flows. | Verify per requirements of the OIDC flow in use when the claim applies. |

OIDC Core requires core claims such as `iss`, `sub`, `aud`, `exp`, and `iat` in an ID token. Other claims may be optional or required only under specific conditions. Clients must apply the rules of the OIDC flow in use and not demand that every optional claim appear in every ID token.

## 3. ID Tokens Issued in the Authorization Code Flow

For web apps, SPAs, or mobile apps, the Authorization Code Flow is a common interactive flow. The client redirects the user to the OP, receives an authorization code at the redirect URI, and exchanges the code at the token endpoint. When the request includes the `openid` scope, the token response typically includes an ID token. Public clients use PKCE; confidential clients authenticate at the token endpoint using their registered method and should also use PKCE to strengthen authorization code protection.

An authentication request may contain parameters such as:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web-client&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

The client stores `state`, `nonce`, and `code_verifier` bound to the pending transaction. After receiving the callback, the client checks `state`, handles errors if the user declined, and exchanges the code with the verifier. Abbreviated token response example:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 3600,
  "id_token": "eyJ...SIGNED_ID_TOKEN..."
}
```

The client must verify the ID token before creating a login session or using claims to make decisions. Do not create a session merely because the token endpoint returned HTTP success or because the JWT payload looks plausible. A successful code exchange confirms one step in the protocol; checking the ID token confirms issuer, audience, lifetime, and authentication bindings for the client.

`state`, PKCE, and `nonce` play distinct roles:

- `state` binds the redirect response to the client-initiated request and helps defend against request forgery in the redirect flow.
- PKCE binds the authorization code to the `code_verifier` held by the client, reducing the risk of a stolen code being exchanged elsewhere.
- `nonce` binds the ID token to the specific authentication request, helping detect replayed tokens or swapped responses.

Do not use a single value as a substitute for all mechanisms. Each value must be randomly generated, stored bound to the exact transaction, and verified at its corresponding step.

## 4. ID Token Verification Workflow

A client may trust an ID token only after verifying both its signature and claims per OIDC. A vetted OIDC/JWT library may be used, provided trusted issuer, audience, and algorithm settings are explicitly configured. A general workflow includes these steps:

1. **Select trusted issuer:** the issuer must be pre-configured or fetched from discovery via a trusted source. Never choose an issuer based solely on unchecked values from the token.
2. **Fetch metadata and public keys:** read `jwks_uri` from the issuer's metadata. Use the public key matching `kid` and permitted algorithms. Cache JWKS in a controlled manner to support key rotation.
3. **Check algorithm and signature:** accept only algorithms on a policy- and metadata-aligned allowlist. Reject `alg: none`, unexpected algorithms, invalid signatures, or keys not belonging to the trusted issuer.
4. **Check issuer:** the `iss` claim must match the configured issuer exactly, including scheme, host, path, and specification comparison rules.
5. **Check audience:** `aud` must contain the application's `client_id`. If there are multiple audiences, the client SHOULD check that `azp` is present; if `azp` is present, the client SHOULD verify its value matches the `client_id` being verified per OIDC Core. This check prevents tokens from being misused across clients.
6. **Check expiration:** `exp` must still be valid. Verify `iat` reasonableness and apply small, bounded clock skew; do not arbitrarily extend token validity.
7. **Check nonce:** if the Authentication Request sent `nonce`, the value in the ID token must match the value stored for that transaction exactly. After use, clear transaction state so old responses cannot be accepted again.
8. **Check additional authentication conditions:** if `max_age` was requested, check `auth_time` to ensure the authentication is sufficiently recent. If policy requires a specific authentication level, check `acr` per agreed OP conventions.
9. **Check binding hashes when applicable:** in flows returning a code or access token alongside the ID token at the authorization endpoint, verify `c_hash` or `at_hash` per the corresponding flow specification.
10. **Use claims only after all checks pass:** identify the account by `iss` and `sub`; create a local session per application policy.

Not every ID token contains `nonce`, `auth_time`, `acr`, `at_hash`, or `c_hash`. The client must check claims required under the conditions of the active flow and sent request. If the token fails requested conditions, reject the login or require re-authentication instead of silently ignoring errors.

### Handling Keys and Algorithms

Metadata typically publishes `jwks_uri`, where the OP provides its JSON Web Key Set (JWKS). The JWT header may contain `kid` to select the right key. When the OP rotates keys, the client needs to refresh JWKS per caching policy. If `kid` is not found, the client may refresh JWKS once from the trusted issuer and re-verify; never follow an arbitrary key URL supplied by the JWT.

Do not take `alg` from the token as the sole trust policy. The client must maintain an algorithm allowlist and bind algorithms to appropriate key types. Reject unsupported algorithms, invalid signatures, expired keys, or malformed tokens. Verification libraries must properly handle JWT standards, Base64URL, timestamps, and signature errors; rolling custom verification logic frequently introduces risk.

## 5. ID Tokens Differ from Access Tokens and Client Authentication

These three concepts often appear in the same flow, yet they prove different things:

| Component | Question Answered | Recipient / Where Used | Purpose |
|---|---|---|---|
| ID token | Which subject did the OP authenticate for this client and with what authentication details? | OIDC client with matching audience. | Evidence of user authentication and authentication session details. |
| Access token | Which resources is the client permitted to access and with what scope of permissions? | Target Resource server/API. | API access authorization. |
| Client authentication | Which application is calling the token endpoint and can it prove its client credential? | Authorization server/token endpoint. | Authenticating a confidential client via its registered method. |

ID tokens do not authenticate confidential clients at the token endpoint. Client secret, `private_key_jwt`, or mutual TLS are separate client authentication methods. A public client cannot use a secret embedded in the app to prove confidentiality; it uses PKCE in the Authorization Code Flow and is identified by `client_id` alongside protocol checks.

Nor should an ID token be sent to an API in place of an access token. Resource servers must validate access tokens via mechanisms designed for APIs, including signature or introspection, issuer, audience, expiration, and scopes. An ID token may hold user claims, yet its audience is the client; an API must not accept a token for the wrong purpose merely because it has a valid signature.

A validly signed ID token also does not mean every piece of information in its payload is confidential. Any party holding the token can read its claims if it is only signed and not encrypted. Do not put unnecessary sensitive data into claims; do not use ID tokens to store personal information beyond authentication needs.

## 6. From ID Token to an Application Login Session

After successfully verifying an ID token, the client typically creates a local login session. The application session is state managed by the application; it is not identical to the ID token, access token, or SSO session at the OP.

For websites with a backend, the backend can generate a random session identifier and send it to the browser via a cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` flags. Tokens are retained server-side if needed to call APIs. For SPAs or mobile apps, storage choices must consider XSS, on-device malware, backups, logs, and memory access. Do not store long-lived tokens where untrusted code can read them; consider a BFF to keep tokens server-side when architecture allows.

Applications should construct the account identifier from `iss` and `sub`, then map it to an internal account per policy. Claims such as `name`, `email`, or `picture` are suitable for display or profile synchronization when permitted, but should not be used as unique identifiers. If `email_verified` is absent or `false`, the application must not assume the email has been verified by the OP.

Logout must handle both the application session and OP session as needed. Deleting a local cookie ends the RP session, but does not necessarily end the SSO session at the OP or revoke issued tokens. When needed, applications perform RP-Initiated Logout and separate revocation per policy. Similarly, an expired ID token does not automatically clear the application session unless the app defines a session lifecycle policy; applications must set session lifetimes, enforce re-authentication checks, and handle logout events appropriately.

## 7. Authentication Level Claims and Inference Limits

Some systems use ID tokens to convey additional information about how the OP authenticated the user. These claims are helpful when the client needs to decide whether to require re-authentication or verify an assurance level, but are meaningful only when clearly defined by the OP.

- `auth_time` indicates when the OP authenticated the user. If the client sent `max_age`, it must verify the authentication is recent enough within the requested window.
- `acr` indicates Authentication Context Class Reference, typically describing an authentication level or context. Values and meanings depend on the OP or bilateral agreement.
- `amr` lists authentication methods used per OP convention, such as password or OTP. One should not infer an assurance level merely from a value name without knowing how the OP applies it.
- `sid` can identify the session at the OP and aid logout coordination if the OP implements corresponding mechanisms.

For example, a payment app may require the OP to re-authenticate within a specific timeframe before a sensitive action. The client sends `max_age` and then checks `auth_time`. If authentication is too old, the app prompts the user to re-authenticate. If a specific assurance level is required, both parties must agree on `acr` values and their meanings; never assume a higher `acr` automatically implies a particular MFA method.

An ID token is a snapshot of claims at issuance time. It does not necessarily reflect immediate profile changes, account status, permissions, or whether the user was subsequently locked by an administrator. Decisions requiring current state must use APIs or appropriate status-checking mechanisms.

## 8. Common Security Mistakes and Defenses

- **Decoding JWTs without verifying signatures:** attackers can tamper with payloads. Use a signature verification library and keys from a trusted issuer.
- **Not checking `iss`:** tokens from another OP could be accepted. Match issuer exactly against trusted configuration.
- **Skipping `aud`:** ID tokens issued for another client could be misused. Always check that audience contains the right client ID and handle `azp` when needed.
- **Accepting `alg: none` or arbitrary algorithms:** can disable verification or cause algorithm confusion. Enforce an algorithm allowlist and reject unexpected configurations.
- **Not checking `nonce`:** old ID tokens or tokens from another transaction could be replayed. Store nonce per transaction and match during verification.
- **Using email as the account identifier:** emails can change or remain unverified. Use the `iss` and `sub` pair as the federated identifier.
- **Sending ID tokens to APIs:** the token's audience and purpose belong to the client. APIs must require access tokens with the right audience.
- **Trusting unclear `acr`/`amr` claims:** the client could misjudge authentication strength. Only use values with clear definitions and explicit OP agreement.
- **Exposing tokens in logs, URLs, or telemetry:** tokens could be reused. Mask sensitive data, transmit over TLS, and restrict token storage locations.
- **Using ID tokens as long-lived sessions:** tokens have specific lifetimes and authentication purposes. Create application sessions with separate lifetimes, revocation, and re-authentication mechanisms.

## 9. ID Token Verification Checklist

Before establishing a login session, the client should confirm:

1. The ID token was received in a valid OIDC flow with the `openid` scope and tied to a client-initiated transaction.
2. The issuer comes from trusted configuration or discovery; `iss` in the token matches exactly.
3. The signature is valid using a public key from the issuer's `jwks_uri`; the algorithm is on the allowlist and the key matches `kid`.
4. `aud` contains the exact client ID; `azp` is verified per OIDC rules when multiple audiences exist or the claim appears.
5. `exp` has not passed, `iat` is reasonable, and server clocks are synchronized with a small allowed skew.
6. `nonce` matches the pending request if the client sent one; the transaction is not reused.
7. `auth_time`, `acr`, `amr`, `at_hash`, or `c_hash` are checked when required by the request or flow in use.
8. Account identification uses `iss` + `sub`; profile claims are handled per scope, consent, and privacy policy.
9. The application session is created with secure cookies or storage; ID tokens are not used in place of access tokens when calling APIs.
10. Logout, session expiration, re-authentication, and token revocation have dedicated, architecture-appropriate workflows.

When an ID token is properly verified, the client can trust that the OP issued an authentication assertion specifically for that client under the checked conditions. From that evidence, the application establishes its session and maps the user; API access remains governed by access tokens and the resource server's authorization decisions.
