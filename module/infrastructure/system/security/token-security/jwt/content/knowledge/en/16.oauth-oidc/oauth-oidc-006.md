# Claims and Specific Validation Rules for ID Tokens

## 1. An ID Token Is an Authentication Assertion per OpenID Connect

In OpenID Connect (OIDC), an **ID token** is a JWT issued by an OpenID Provider (OP) to convey assertions about an authentication transaction to an OIDC client (Relying Party - RP). It enables the client to know which issuer issued the result, which subject was identified, which client the token is intended for, and which authentication conditions were recorded.

An ID token looks like other JWTs, but its interpretation and validation are governed by **OpenID Connect Core 1.0**. A client must not apply a generic JWT check and assume the token is valid. The client must verify the right issuer, audience, signature, timing, and specific OIDC request constraints.

An ID token answers the question: **"What authentication assertion did the OpenID Provider issue for this client?"** It is not an access token and does not grant permission to call APIs. Resource servers require an access token with a dedicated audience and profile.

Core points:

- An OIDC ID token must be signed with JWS; it may additionally be encrypted with JWE per configuration and agreement.
- The payload has several mandatory claims, several optional claims, and several claims that are mandatory only when the authentication request specifies corresponding conditions.
- The client must bind the ID token to the right issuer, client ID, and original authentication request.
- Values such as `nonce`, `auth_time`, `acr`, and `amr` have dedicated OIDC semantics.
- Successful signature verification is insufficient if the audience or nonce does not match.

This article falls within the general **Security - JSON Web Token (JWT)** scope, focusing on ID token claims and validation rules per OIDC, independent of any programming language or framework.

## 2. Position of the ID Token in the OIDC Flow

The client requests authentication by sending an authorization request with the `openid` scope. The OP authenticates the user according to policy and returns the result per the flow used. In the Authorization Code Flow, the client exchanges the authorization code at the token endpoint and receives the ID token in the token response.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OIDC Client / RP
    participant OP as OpenID Provider
    C->>OP: Authorization request (scope=openid, state, nonce, ...)
    OP->>U: Perform authentication per policy
    U->>OP: Complete authentication
    OP-->>C: Authorization response (code, state)
    C->>OP: Token request (code, ...)
    OP-->>C: ID token (+ access token, refresh token if issued)
    C->>C: Validate ID token per OIDC Core
    C->>C: Create/update application session
```

The ID token is delivered to the client as the result of the OIDC transaction. The access token, if present, is used for resource servers; the refresh token, if present, is sent to the OP to request new tokens. The three credential types have distinct audiences and purposes.

## 3. Core Claims of an ID Token

### 3.1. Five Mandatory Claims

Per OIDC Core, an ID token must contain the following claims:

| Claim | Mandatory | Meaning and Interpretation |
| --- | --- | --- |
| `iss` | Yes | Issuer Identifier of the OP issuing the ID token |
| `sub` | Yes | Subject identifier scoped to the issuer |
| `aud` | Yes | Audience list; must include the verifying client's `client_id` |
| `exp` | Yes | Expiration time of the ID token |
| `iat` | Yes | Issued-at time of the ID token |

Illustrative payload example:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user-2481",
  "aud": "shopping-client",
  "exp": 1893456900,
  "iat": 1893456000
}
```

This is only an illustrative Claims Set, not yet a signed JWT. `exp` and `iat` are `NumericDate` values representing seconds since the Unix epoch. The client must verify these claims per OIDC Core before trusting the contents.

### 3.2. `iss`: Issuer Must Match Exactly

`iss` identifies the OP that issued the ID token. The client must match this value against the Issuer Identifier configured on the client or obtained from trusted OIDC metadata.

Example:

- Configured issuer: `https://identity.example.org`
- Issuer in token: `https://identity.example.org`
- Result: matches if the entire value is exact per OIDC comparison rules.

Do not speculatively normalize URLs, strip trailing slashes, swap hostnames, or accept lookalike issuers. Attackers can exploit loose comparison to make a client accept tokens from a different source.

The issuer inside the token is input to be checked; the `iss` claim itself does not establish trust in the issuer.

### 3.3. `sub`: Subject Identifier

`sub` identifies the authenticated subject within the issuer's scope. Per OIDC, this value is case-sensitive, locally unique to the issuer, never reassigned to another subject, and must be used within the issuer's scope.

The client should use the pair:

```text
(iss, sub)
```

to stably identify a subject. Avoid using `sub` alone across multiple issuers because two different OPs can issue the same `sub` string for different subjects.

Do not assume `sub` is a username, email, or phone number. OIDC supports subject identifier types such as:

- **Public subject identifier:** the same subject value is used across clients within an issuer's scope.
- **Pairwise subject identifier:** the OP generates different values per sector/client group per policy, reducing the ability to correlate user activity across clients.

The client should not infer real identity from the structure of `sub`; it is an opaque identifier under the OIDC contract.

### 3.4. `aud`: Audience Must Contain the Client ID

`aud` identifies the clients for which the ID token was issued. The verifying client must find its own `client_id` in the audience.

Example:

```json
{
  "aud": ["shopping-client", "trusted-companion-client"],
  "azp": "shopping-client"
}
```

If `aud` contains multiple values, the client should check that the `azp` claim is present. If `azp` appears, the client should verify that its value matches its own `client_id` per OIDC Core. Do not accept an ID token merely because the issuer and signature are valid if the audience is not intended for the client.

### 3.5. `exp` and `iat`: Expiration and Issuance Time

- `exp` is the expiration time. The client must reject the ID token at or after the expiration time, optionally applying a small leeway to handle clock skew.
- `iat` is the issuance time. The client can use it to reject tokens issued too long before the current time, thereby limiting how long nonces must be stored and reducing acceptance of stale responses.

The client and OP must synchronize time. Avoid using a large leeway to mask clock errors.

## 4. Conditional or Optional Claims

Not every ID token contains all of the claims below. Some claims become mandatory when the client sends corresponding parameters in the authentication request; some claims are returned only when the OP has suitable information or policy.

### 4.1. `nonce`: Binding the ID Token to the Authentication Request

`nonce` is a value generated by the client and sent in the authentication request. If the request includes `nonce`, the returned ID token must contain a `nonce` claim matching that exact value.

Example request:

```text
nonce = "n-7f31-unique-for-this-auth-request"
```

Response ID token:

```json
{
  "nonce": "n-7f31-unique-for-this-auth-request"
}
```

The client must:

1. Generate an unpredictable nonce tied to a specific authentication request.
2. Store the nonce in pending transaction state bound to the appropriate browser/client session.
3. Upon receiving the ID token, verify that the `nonce` claim exactly matches the stored value.
4. Mark the transaction as used and discard the nonce upon completion.
5. Reject tokens missing `nonce` or having a mismatched `nonce` when the request sent a nonce.

Nonce binds the ID token to the current request and mitigates the risk of tokens being replayed in another context. It does not replace signature, issuer, audience, or `state`.

### 4.2. `auth_time`: Time When the User Actually Authenticated

`auth_time` indicates when the OP authenticated the user. This claim is important when the client requests fresh authentication or limits the age of the authentication event.

If the authentication request includes the `max_age` parameter, the ID token must contain `auth_time`. The client needs to check whether the authentication time satisfies the `max_age` limit:

```text
current_time - auth_time <= max_age + allowed_clock_skew
```

If the authentication event is too old, the client can prompt the user to re-authenticate per policy. Do not confuse `auth_time` with `iat`:

- `auth_time`: when the user was authenticated by the OP.
- `iat`: when the current ID token was issued.

An OP may issue a fresh ID token for an older authentication session; therefore, these two timestamps can differ.

### 4.3. `acr`: Authentication Context Class Reference

`acr` represents the authentication context class defined by the OP or profile. The client can request a specific authentication level via the OIDC request and evaluate the returned value per policy.

There is no universal list of `acr` values that every OP must use identically. Both sides must agree on the meaning of each value. A client should not infer that an arbitrary `acr` string automatically equals MFA or a specific assurance level.

### 4.4. `amr`: Authentication Methods References

`amr` is an array of authentication methods used, if provided by the OP. Illustrative example:

```json
{
  "amr": ["pwd", "otp"]
}
```

Exact values depend on the OP and applied conventions. A client should only use `amr` for security decisions when there is a clear contract regarding meaning, assurance level, and issuing source.

### 4.5. `azp`: Authorized Party

`azp` identifies the party authorized to use the ID token. This claim is especially relevant when an ID token has multiple audiences.

Rules to remember:

- If `aud` contains multiple values, the client should verify that `azp` is present.
- If `azp` appears, the client should verify that it equals its own `client_id`.
- The client must still validate `aud`; `azp` does not replace audience validation.

### 4.6. `at_hash` and `c_hash`

These two claims help bind the ID token to token/code values returned in certain OIDC flows:

- `at_hash`: hash of the access token.
- `c_hash`: hash of the authorization code.

They appear under specific flow conditions, particularly when the access token or authorization code is returned directly in the authorization response in Implicit/Hybrid Flows. If the claim is required by the flow or appears in the ID token, the client must verify it using the formula and algorithm specified by OIDC Core.

Do not mechanically enforce `at_hash`/`c_hash` as mandatory claims for every Authorization Code Flow. Follow the exact OIDC Core requirements for the specific flow and response.

### 4.7. Summary Table of Requirement Levels

| Claim | Requirement Level per OIDC | When to Check |
| --- | --- | --- |
| `iss` | Mandatory | Always |
| `sub` | Mandatory | Always; scoped to the issuer |
| `aud` | Mandatory | Always; must contain client ID |
| `exp` | Mandatory | Always; must still be valid |
| `iat` | Mandatory | Always; token age limit may apply |
| `nonce` | Mandatory if request sent nonce | Exact match against pending transaction |
| `auth_time` | Mandatory if request has `max_age` | Check age of authentication event |
| `azp` | Not mandatory in all cases | If present must verify; should be present with multiple audiences |
| `acr` | Per authentication request/policy | Compare against requested context/level |
| `amr` | Optional | Use only when OP provides it and both parties agree on meaning |
| `at_hash`, `c_hash` | Depends on flow/response | Verify when required or present per OIDC rules |

## 5. User Profile Claims and Privacy

OIDC can return claims about profile, email, address, or phone number depending on scopes and requests. Examples:

| Group | Example Claims | Meaning |
| --- | --- | --- |
| Profile | `name`, `given_name`, `family_name`, `picture`, `locale` | Profile display information |
| Email | `email`, `email_verified` | Email address and verification status |
| Phone | `phone_number`, `phone_number_verified` | Phone number and verification status |
| Update time | `updated_at` | Time when the information was updated |

These claims do not all have to appear in the ID token. The OP can provide them via the UserInfo Endpoint or per claims/profile requests.

### 5.1. Email Is Not a Stable Identifier Replacing `sub`

Email addresses can change, be reassigned, or have varying verification standards across OPs. If the client needs to know whether an email address has been verified by the OP, it must check `email_verified` per the OIDC contract. Do not use email as the unique primary identifier instead of the `(iss, sub)` pair.

Similarly, `phone_number` does not prove by itself that a phone number is verified; check `phone_number_verified` when present and understand the OP's policy.

### 5.2. Avoid Putting Excessive Data in the ID Token

The ID token is often held by the client and may appear in various observability/diagnostic components. With compact JWS, the payload is Base64url-encoded and therefore readable; signing does not hide claims.

Therefore:

- Request and use only necessary claims.
- Do not place passwords, secrets, payment details, or unnecessary sensitive data into ID tokens.
- Do not log raw ID tokens.
- If additional profile data is needed, consider the UserInfo Endpoint with an appropriately scoped access token.
- If content confidentiality is needed, use encryption per the appropriate OIDC configuration; encryption does not replace signature and claim verification.

## 6. ID Token Validation Rules per OIDC Core

The client must verify the ID token before using any claim to establish identity or a login session.

### 6.1. General Validation Procedure

```mermaid
flowchart TD
    A["Receive ID token"] --> B["If JWE: decrypt per configuration"]
    B --> C["Verify JWS signature"]
    C --> D["Match iss exactly"]
    D --> E["Verify aud contains client_id"]
    E --> F["Check azp when applicable"]
    F --> G["Check exp and iat"]
    G --> H["Check nonce if sent in request"]
    H --> I["Check auth_time if max_age was set"]
    I --> J["Check at_hash / c_hash / acr if applicable"]
    J --> K["Accept ID token and process claims"]
    K --> L["Create/update client session per policy"]
```

The diagram shows the conceptual order. In implementations, libraries may perform certain steps in a different order, but the client must ensure every mandatory check passes before using the claims.

### 6.2. Step 1 — Obtain OP Configuration from a Trusted Source

The client needs the issuer and key information from trusted configuration or verified OpenID Provider Configuration. OIDC metadata typically provides:

- `issuer`: Issuer Identifier.
- `jwks_uri`: JWKS address containing public keys.
- `id_token_signing_alg_values_supported`: supported ID token signing algorithms.
- Other OIDC endpoints and capabilities.

Do not take an arbitrary issuer or JWKS URL from the token to establish trust. The client must determine the OP from trusted configuration/discovery before verifying.

### 6.3. Step 2 — Handle Encryption If the ID Token Uses JWE

OIDC requires ID tokens to be signed; tokens may also be encrypted. If an ID token is encrypted, the client must decrypt it using the agreed/registered algorithm and key. If nested, the client must process the outer layer and inner signature layer properly per configuration.

Successful decryption does not replace signature verification. The client must still verify origin and integrity per OIDC requirements.

### 6.4. Step 3 — Verify the JWS Signature

The client selects the public key from the trusted issuer's JWKS, uses the configured algorithm, and verifies the signature.

- Header `kid` is only a hint for selecting a key within the trusted JWKS set.
- Header `alg` must not dictate the allowlist.
- Reject unsigned tokens or unsupported algorithms.
- If no matching key is found, refresh JWKS per policy; if verification still fails, reject the token.

OIDC ID tokens must be signed. Do not apply rules accepting `alg: none` for ID tokens.

### 6.5. Step 4 — Validate Issuer and Audience

- `iss` must match the configured issuer exactly.
- `aud` must contain the client's `client_id`.
- If there are multiple audiences, the client should check that `azp` is present.
- If `azp` is present, the client should verify that the value matches the client ID.

Do not substitute `sub` or `client_id` for audience validation. Tokens issued for other clients must be rejected.

### 6.6. Step 5 — Validate Timing

The client must verify the current time is before `exp`. A small leeway may be permitted for clock skew. The client should also enforce a reasonable limit on `iat` to avoid accepting ID tokens issued too far in the past.

If the request included `max_age`, the client must verify `auth_time` is present and the authentication event is within the requested age limit.

### 6.7. Step 6 — Validate Nonce and Transaction Binding

If the client sent `nonce` in the authentication request:

- The ID token must contain `nonce`.
- The value must exactly match the nonce stored for the transaction.
- The nonce must be used only for the corresponding transaction and not reused after completion.

The client must also verify `state` in the authorization response if `state` was sent. **`state` is a protocol parameter in the authorization request/response, not a mandatory claim inside the ID token.** It binds the response to the initial request and protects the redirect flow; nonce binds the ID token to the authentication request.

The two values address different risks and do not replace each other.

### 6.8. Step 7 — Validate Flow-Dependent Claims

The client checks `at_hash`, `c_hash`, `auth_time`, `acr`, or other claims when required by OIDC Core and the active flow. Avoid:

- Enforcing `at_hash` in every flow even when the flow does not require it.
- Skipping `at_hash`/`c_hash` when the profile requires checking them.
- Treating `acr` or `amr` as universal assurance levels without a contract.

### 6.9. Step 8 — Use Claims Only After All Checks Pass

Once the ID token is valid, the client can use `(iss, sub)` to identify the subject, retrieve claims per scope, and enforce session policy. The client still needs to manage session lifetime, logout, reauthentication, and local access controls per its architecture.

ID token expiration does not necessarily mean the OP session has ended; conversely, a valid token does not guarantee the user still has an active session. Session management is a separate layer.

## 7. `state` and `nonce`: Two Values Never to Confuse

| Criterion | `state` | `nonce` |
| --- | --- | --- |
| Where does it live? | Authorization request and authorization response | Authentication request and ID token claim |
| Primary purpose | Binds redirect response to initial request; mitigates CSRF/correlation attacks | Binds ID token to authentication request; mitigates replay/substitution |
| Who generates it? | Client | Client |
| Where is it checked? | Upon receiving the authorization response | When validating the ID token |
| Is it a JWT claim? | No | Can be a claim in the ID token when request sends nonce |
| Are they interchangeable? | No | No |

Example:

```text
Authorization request:
  state = "s-4a91"
  nonce = "n-7f31"

Authorization response:
  code = "..."
  state = "s-4a91"

ID token:
  nonce = "n-7f31"
```

The client must match both at the appropriate stages. Do not verify only the ID token signature while skipping `nonce` or `state`.

## 8. UserInfo Endpoint and Relationship to the ID Token

OIDC can provide additional user claims via the UserInfo Endpoint. The client calls this endpoint using an appropriate access token. The UserInfo response is typically JSON containing claims about the subject.

An important rule: the `sub` claim in the UserInfo response must exactly match the `sub` in the verified ID token. If the two values do not match, the client **must not use the UserInfo response** because it could belong to a different subject.

```mermaid
sequenceDiagram
    participant C as OIDC Client
    participant OP as OpenID Provider
    C->>OP: Token request
    OP-->>C: ID token + access token
    C->>C: Validate ID token, store sub
    C->>OP: UserInfo request + access token
    OP-->>C: UserInfo claims + sub
    C->>C: Match UserInfo sub against ID token sub
    alt sub matches
        C->>C: Accept UserInfo claims
    else sub does not match
        C->>C: Discard UserInfo response
    end
```

The UserInfo Endpoint does not replace ID token validation. The access token is used to call UserInfo; the ID token remains the authentication proof verified per OIDC.

## 9. Common ID Token Validation Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Decoding payload only and trusting `sub` | Claims may be forged or token unverified | Verify signature, issuer, audience, and timing |
| Not matching `iss` exactly | Accepts tokens from another issuer | Compare against the trusted Issuer Identifier |
| Not validating `aud` | Accepts ID tokens issued for another client | Require audience to contain the client ID |
| Skipping `azp` with multiple audiences | Fails to identify the authorized client properly | Validate `azp` per OIDC |
| Skipping `nonce` | Increases token replay/substitution risk | Match nonce if sent in request |
| Confusing `iat` with `auth_time` | Misjudges age of authentication event | Use `auth_time` when `max_age` requires it |
| Trusting `email` as a stable identifier | Links wrong accounts when email changes/is reassigned | Use `(iss, sub)` as identifier |
| Using ID token to call APIs | Confuses authentication with authorization; wrong audience | Use an access token for the right resource |
| Skipping `state` | Fails to bind authorization response to request | Store and match state |
| Not checking UserInfo `sub` | Merges another subject's claims into current session | Require matching `sub` before using UserInfo |
| Logging ID tokens | Leaks claims and credentials | Omit or mask tokens in logs |

## 10. Distinguishing ID Tokens from Access Tokens

| Criterion | OIDC ID Token | OAuth Access Token |
| --- | --- | --- |
| Purpose | Asserts authentication result and subject | Resource access permission |
| Recipient | OIDC client | Resource server/API |
| Audience | Client ID | Resource/API |
| Format | JWT per OIDC | Opaque or JWT per profile |
| Typical claims | `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`, `auth_time` | `iss`, `sub`, `aud`, `exp`, `client_id`, `scope` depending on profile |
| Verifier | Client | Resource server |
| Decision | Accept authentication result, update client session | Allow or deny resource access |

An ID token may contain identity and authentication-method claims, yet it does not grant API permissions. An access token may represent a subject, yet it does not replace an ID token in the OIDC authentication contract.

## 11. Complete ID Token Validation Example

Suppose the client is configured with:

```text
issuer   = https://identity.example.org
client_id = shopping-client
nonce     = n-7f31
max_age   = 300
```

The OP returns an ID token with Claims Set:

```json
{
  "iss": "https://identity.example.org",
  "sub": "pairwise-subject-91",
  "aud": "shopping-client",
  "exp": 1893456900,
  "iat": 1893456000,
  "auth_time": 1893455900,
  "nonce": "n-7f31",
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "otp"]
}
```

The client verifies:

1. Issuer matches `https://identity.example.org` exactly.
2. Signature is valid using the OP's public key.
3. Audience contains `shopping-client`.
4. `exp` has not passed and `iat` is within reasonable bounds.
5. `nonce` matches `n-7f31`.
6. Because the request included `max_age=300`, `auth_time` is present and the authentication age does not exceed 300 seconds (plus allowed leeway).
7. If the client requires a specific authentication level, `acr` must satisfy the agreed policy; `amr` is interpreted only per OP conventions.

If any mandatory condition fails, the client rejects the ID token and does not establish a login session based on it.

### Variants That Must Be Rejected

| Variant | Reason |
| --- | --- |
| `iss` is `https://identity-example.org` | Issuer differs from configured value |
| `aud` contains only `another-client` | Token is not intended for this client |
| `nonce` is `n-older-request` | Token is not bound to the pending transaction |
| `exp` has passed | ID token expired |
| Invalid signature | Cannot verify origin/integrity |
| Missing `auth_time` when request had `max_age` | Fails OIDC requirement |
| UserInfo `sub` differs from ID token `sub` | Must not use UserInfo response |

## 12. ID Token Validation Checklist

### Configuration and Trust Sources

- [ ] Issuer is configured or discovered from a trusted OIDC source.
- [ ] JWKS is fetched from the metadata of the right issuer over a secure channel.
- [ ] Signing algorithms are restricted per configuration.
- [ ] Policies exist for caching/refreshing JWKS and handling missing `kid`.

### Signature and Mandatory Claims

- [ ] ID token is processed per registered JWS/JWE settings.
- [ ] Signature is verified; unsigned tokens are rejected.
- [ ] `iss` matches exactly.
- [ ] `sub` is present and scoped to the issuer.
- [ ] `aud` contains the client ID.
- [ ] `exp` is still valid.
- [ ] `iat` is checked per policy.
- [ ] `azp` is checked when present and when multiple audiences exist.

### Authentication Request Constraints

- [ ] `nonce` is matched if the request sent a nonce.
- [ ] `auth_time` is checked if the request included `max_age`.
- [ ] `acr`/`amr` are interpreted per contract if used.
- [ ] `at_hash`/`c_hash` are checked when required by the flow.
- [ ] `state` is checked in the authorization response if sent.

### Additional Claims and Sessions

- [ ] Profile/email/phone claims are used only according to verification status.
- [ ] UserInfo response `sub` is verified to match the ID token.
- [ ] ID token is not used as an access token.
- [ ] Raw tokens are not logged.
- [ ] Application session has dedicated timeout, logout, and reauthentication policies.

## 13. Conclusion

An ID token is a JWT with specialized semantics in OpenID Connect. The mandatory claims `iss`, `sub`, `aud`, `exp`, and `iat` form the foundation for the client to verify the issuing source, subject, intended recipient, and lifetime. Claims such as `nonce`, `auth_time`, `acr`, `amr`, `azp`, `at_hash`, and `c_hash` add bindings or context depending on the request and flow.

The client must verify signature, issuer, audience, timing, and corresponding OIDC conditions before using any claims. `state` binds the authorization response to the request; `nonce` binds the ID token to the authentication request. UserInfo claims require a `sub` matching the ID token. Stable identity should be tracked using the `(iss, sub)` pair, not email alone.

**An ID token confirms the authentication result to the client; an access token is the credential for the resource server to enforce access authorization.** Properly separating roles and performing complete validation prevents replay, token substitution, and confusion between authentication and authorization.

## Standards and Further Reading

- [OpenID Connect Core 1.0 — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken): ID token structure, claims, and validation rules.
- [OpenID Connect Core 1.0 — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation): client-side ID token validation steps.
- [OpenID Connect Core 1.0 — UserInfo Endpoint](https://openid.net/specs/openid-connect-core-1_0.html#UserInfo): user claims and subject binding.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer metadata, JWKS URI, and OP configuration.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format and `NumericDate`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signing and integrity verification.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation practices and preventing token confusion.
