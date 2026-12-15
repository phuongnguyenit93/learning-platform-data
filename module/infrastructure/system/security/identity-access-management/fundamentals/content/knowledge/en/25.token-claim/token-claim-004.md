# Token Issuer

An API receives a token with a `role` claim equal to `admin`. Before using that claim, the API needs to know who issued the token, whether that issuer is trusted in this context, and whether the token was actually protected by that issuer. If these questions are skipped, anyone could craft a valid-looking JSON payload and declare themselves an administrator.

The token issuer is the party that issues the token. In an IAM system, accurately identifying the issuer establishes the trust boundary between identity systems, applications, and APIs. Seeing a reputable organization's name inside a token does not establish trust; the recipient must validate the token against controlled configuration.

## 1. In What Context Is an Issuer Responsible for Issuing Tokens?

An issuer issues tokens according to a system's policy: authenticating subjects or clients, evaluating token issuance requests, selecting claims, and restricting usage scope. Specific responsibilities depend on the protocol, token type, and grant used.

In an illustrative system:

```text
User or workload
        → requests token issuance via an allowed flow
Authorization Server / issuing system
        → issues token to client
Client
        → sends access token to API
API
        → validates token and applies access policy
```

Not every token represents a human who just entered a password. For instance, an invoice-processing service may receive an access token to call a storage service under the workload's own permissions. The issuer must still be an issuing system trusted by the API; the subject and permissions in the token may represent the service rather than an employee.

A single IAM product may simultaneously play the roles of IdP, Authorization Server, and OpenID Provider. Even so, the roles must be distinguished:

| Role | Focus |
|---|---|
| Identity Provider (IdP) | Provides identity information and authentication results in identity federation mechanisms |
| OAuth Authorization Server | Issues access tokens according to permitted authorizations |
| OpenID Provider (OP) | Provides the OpenID Connect authentication layer, including ID Tokens |
| Resource Server / API | Receives and validates access tokens to protect resources |
| Client | Requests tokens and uses tokens for their intended purpose |

An API does not implicitly become an issuer just because it receives tokens. Likewise, a network gateway forwarding requests does not become the issuer of the forwarded tokens.

## 2. The `iss` Claim in JWT

JWT uses the `iss` claim to identify the issuer. Under the base JWT specification, the value is a case-sensitive string of type `StringOrURI`; this claim is optional across JWT applications in general. Protocols or profiles using JWT impose stricter requirements. See [RFC 7519, Section 4.1.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.1).

Example partial access token payload, with other claims omitted:

```json
{
  "iss": "https://login.example.org/workforce",
  "sub": "employee-417",
  "aud": "urn:example:api:invoice",
  "scope": "invoice.read"
}
```

In this example:

- `iss` identifies the issuing system in the workforce identity domain.
- `sub` identifies the subject the claims refer to.
- `aud` identifies the API intended to use the token.
- `scope` represents the access scope per the contract between the API and the authorization system.

The payload above is illustrative data only, not a complete token usable for sign-in or calling APIs. There is no basis to trust the claims merely by decoding the JSON.

Do not conflate `iss` with the following values:

| Value | Why it differs from issuer |
|---|---|
| `client_id` | Identifies the client, not the issuer's identity |
| `sub` | Identifies the subject, which may be a user or workload |
| `aud` | Identifies the party intended to consume the token |
| `kid` in JOSE header | Key selection hint, not a trustworthy claim about issuer |
| Domain name in email | Data about the user; does not identify who issued the token |
| Token endpoint URL | Request-handling endpoint; not automatically equal to issuer identifier |

### Rules Depend on Token Type

For standard OpenID Connect ID Tokens, `iss` is a required claim represented by an HTTPS URL as specified by the protocol. The recipient must match it strictly against the configured issuer for the OpenID Provider. One cannot rely on the optionality of base JWTs to skip this check. See [OpenID Connect Core, Sections 2 and 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

For JWT access tokens under RFC 9068, the resource server must likewise strictly match the expected issuer against `iss`, while checking signature, audience, expiration, and profile requirements. See [RFC 9068, Section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

Therefore, before configuring a validator, identify which token type is being handled. The same issuer can emit multiple token types; a valid ID Token is not automatically a valid access token for an API.

## 3. Why a Matching Issuer String Is Still Not Enough

Someone can craft the following payload themselves:

```json
{
  "iss": "https://login.example.org/workforce",
  "sub": "employee-417",
  "role": "admin"
}
```

Writing the right `iss` string does not prove the sender controls the issuing system. Both a trust relationship with the issuer and a token validation mechanism bound to that issuer are required.

With an asymmetrically signed JWT, this can be pictured as:

```text
Approved issuer
        → verification key set bound to that issuer
        → allowed algorithm policy
        → token signature verified with appropriate key
        → iss claim matched against expected issuer
```

A valid signature using a key supplied by the sender is also insufficient. The recipient must know the key belongs to the issuer it has decided to trust. JWT Best Current Practices requires checking the binding between the issuer and the cryptographic keys used for JWTs. See [RFC 8725, Section 3.8](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.8).

In API design, three situations can be distinguished:

| Situation | Decision |
|---|---|
| `iss` matches but signature fails verification | Reject |
| Signature verifies with a key, but issuer is not accepted by the API | Reject |
| Issuer and signature are valid, but token is for another API | Reject at the current API |

Trusting an issuer also does not mean accepting every claim as an internal privilege. If a partner is allowed to assert their own users, that does not grant the partner authority to issue enterprise infrastructure administrator roles.

## 4. Configuring the Relationship Among Issuer, Keys, and Policy

A trust configuration should contain enough information to answer: which issuers are accepted, where verification keys come from, which token types are processed, which audience is expected, and how claims are interpreted.

The example configuration model below is invented by this lesson for illustration, not property names of a specific framework:

```json
{
  "trustedIssuers": {
    "https://login.example.org/workforce": {
      "jwksUri": "https://keys.example.org/workforce/jwks.json",
      "allowedAlgorithms": ["RS256"],
      "tokenProfile": "invoice-access-token",
      "expectedAudience": "urn:example:api:invoice",
      "identityNamespace": "workforce"
    }
  }
}
```

`RS256` is simply the example's choice. Real systems must use cryptographic algorithms and parameters suited to the profile, library, and deployment policy; never take any `alg` value in a token as an automatic command to accept that algorithm.

The issuer identifier does not need to match the JWKS URL. In the example, the key publication location is at `keys.example.org`, while the issuer is at `login.example.org`. What matters is that this relationship is configured or established via trusted metadata, not dictated by incoming requests.

Metadata or discovery helps distribute configuration, but does not replace deciding which issuers are allowed. The fact that a URL returns well-formed metadata does not grant it authority to issue tokens accepted by your API.

### Key Rotation Does Not Mean Changing the Issuer

An issuer can rotate signing keys over time while keeping the same issuer identity. Operational design may include:

1. Publishing the new verification key before using the new key to sign.
2. Allowing a transition period suited to active tokens and revocation policy.
3. Refreshing key caches in a controlled manner when needed.
4. Retiring the old key per plan and operational evidence.

Do not skip issuer validation or accept unverified tokens simply because a new `kid` has not appeared yet. Likewise, renaming an issuer is a change in trust identity, not simply rotating a signing key.

If multiple APIs share an HMAC secret to verify tokens, any party holding that secret can also create MACs. When designing issuer boundaries, account for actual key-holding capability rather than assuming all parties verifying with a shared secret are read-only.

## 5. Handling Multiple Issuers Without Expanding Trust Automatically

A SaaS system may accept an employee issuer and a partner issuer. Separate permission scopes must be configured for each source, for example:

| Issuer | Intended subjects | Illustrative usage limits |
|---|---|---|
| `https://login.example.org/workforce` | Employees | Granted HR/workforce functions |
| `https://partners.example.net/tenant-a` | Partner A users | Data belonging to partner A |

It may be necessary to read an unverified `iss` to select a validator from a known set of issuers. This is strictly a routing step, not an identity verification step.

An illustrative processing model is:

```text
Receive token with size and format limits
        → read issuer to look up config, do not trust claims yet
        → search only within the approved issuer list
        → not found: reject
        → use validator bound to the selected issuer
        → verify cryptography and all profile constraints
        → match issuer on the verified result
        → apply tenant, account, and permission policies
```

Do not turn this flow into: "accept any issuer, fetch keys from that issuer, and if the signature passes, allow access." An attacker could control both the issuer and keys of their own system and issue high-privilege tokens for themselves.

Fetching URLs from untrusted data also creates server-side request risks to unintended destinations. Do not blindly follow `jku`, `x5u`, or key paths supplied by tokens. Access sources and key selection must be controlled; this issue is noted in [RFC 8725, Section 3.10](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.10).

In multi-tenant configurations, a list of trusted issuers may be necessary but not sufficient. Routes or resources belonging to tenant A must have policies bound to tenant A; a valid token from tenant B's issuer must not automatically access tenant A.

## 6. Issuer Scopes the Subject Identity

Suppose two issuing systems both use `sub` equal to `user-42`:

```text
(https://login.example.org/workforce, user-42)
(https://partners.example.net/tenant-a, user-42)
```

These two pairs do not implicitly represent the same person. If an application looks up internal accounts using only `user-42`, a partner user could be mistakenly linked to an employee account.

In OpenID Connect identities, the pair `iss` and `sub` serves as the stable user identifier within the issuer context. Do not use email or display name instead of this identifier pair when linking accounts. See [OpenID Connect Core, Section 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

An internal storage model may use:

```text
ExternalIdentity
  issuer_identifier
  subject_identifier
  internal_account_id

Unique constraint: (issuer_identifier, subject_identifier)
```

Linking two external identities to the same account must be an operation with its own verification and audit policies. Do not merge accounts merely because two tokens share the same email.

For workloads, subject scopes and corresponding permissions must also be clearly defined. A name like `billing-worker` in a test environment should not automatically be treated as a production workload permitted to process real invoices.

## 7. Exact Issuer Matching and Environment Control

In profiles requiring exact matching, compare the entire issuer identifier. Do not match only domain names, do not use prefixes to accept arbitrary paths, and do not rewrite strings in ways that erase configuration differences.

For example, the API is configured to trust:

```text
https://login.example.org/workforce
```

The following values must not be accepted merely because they look similar:

```text
https://login.example.org/workforce/
https://login.example.org/partners
https://login.example.org/workforce-test
https://login.example.org.attacker.example/workforce
```

A service supporting those issuers must have separate configurations and policies. Do not apply `startsWith("https://login.example.org")` or simply check whether the string contains the company domain.

When deployed behind a reverse proxy, the published issuer can be misconfigured as an internal HTTP address while clients and APIs expect a public HTTPS URL. The fix is to correct the canonical URL configuration and appropriate proxy trust mechanism, then align metadata with recipients. Do not weaken issuer checks to paper over that mismatch.

Changing an issuer during an IAM migration also affects identity mappings, because the issuer–subject pair can change. A migration plan must address validator configurations, account links, active tokens, and permissions across old and new sources.

## 8. Opaque Tokens Still Have an Issuer

Not every access token is a decodable JWT. With opaque tokens, an API should not guess the issuer by splitting the token string or assuming a token always has three dot-separated parts.

A common mechanism is introspection: the resource server queries the configured Authorization Server for token status and info. The response has an `active` field and may include `iss`; `iss` is not required in every introspection response. See [RFC 7662, Section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2).

The trust relationship then encompasses the verified introspection endpoint, connection protection, introspection authorization, and how the API applies returned information. The API must still check resource access permissions per the deployment contract; `active: true` does not imply all permissions.

In a multi-issuer system using opaque tokens, routing must be designed up front, such as separate configurations per resource or tenant. Avoid sending a bearer token sequentially to every unspecified endpoint, which can leak the token to unrelated parties.

## 9. Common Issues and Diagnosis

When a token is rejected due to issuer, inspect the effective configuration rather than only looking at the IAM vendor name in a UI.

| Symptom | Possibilities to check |
|---|---|
| Signature valid but issuer mismatch | Mixed-up realm, tenant, environment, or canonical URL? |
| Token issued from same product but rejected by API | Two configurations may be two independent issuers |
| `kid` not found after rotation | Key cache, JWKS source, issuer scope, and rotation schedule |
| Issuer matches but API still rejects | Audience, token profile, expiration, or other access conditions |
| User linked to wrong account | Using `sub` alone or auto-linking by email? |
| Partner has out-of-scope roles | Mapping claims to internal roles without scoping by issuer? |

A diagnostic sequence may include:

1. Confirm the token type and issuance flow in use.
2. Confirm the expected issuer for the exact API registration or tenant.
3. Compare issuer across configuration, metadata, and token; unverified token data is for diagnostics only.
4. Check the key source and validator signature verification result.
5. Check remaining conditions before concluding the token is accepted.
6. After fixing configuration, test both valid cases and out-of-scope issuer cases.

Logs should include error codes, registration, correlation ID, and necessary config info per policy. Avoid writing raw bearer tokens, secret keys, or all personal claims to logs. Tokens appearing in logs can become exposed access credentials.

## 10. Self-Check Using API Decisions

Suppose the invoice API trusts only the workforce issuer, requires audience `urn:example:api:invoice`, and requires tokens matching the configured access token profile:

| Scenario | Expected outcome |
|---|---|
| Payload states correct issuer but forged signature | Reject |
| Valid token issued by an unapproved partner issuer | Reject |
| Valid token from workforce issuer but intended for reporting API | Reject |
| ID Token from correct issuer sent instead of access token | Reject per API token-type policy |
| Token satisfies issuer, signature, audience, and time, but lacks invoice read permission | Deny invoice read operation |
| `sub` matches another account but issuer differs | Do not automatically treat as same identity |
| New key fails to load and token cannot be verified | Do not accept token merely to keep access working |

When evaluating a new issuer, be able to answer: which subjects that party is authorized to assert, which claims map to which permissions, on which resources tokens may be used, and who is authorized to change trust configuration. This integrates issuer checks into permission lifecycle management and least privilege, rather than treating `iss` as merely a required string in a JWT.
