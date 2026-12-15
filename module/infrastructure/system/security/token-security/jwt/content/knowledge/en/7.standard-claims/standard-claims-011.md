# Distinguishing Standard JWT Claims from Protocol-Specific Claims

## 1. JWT Is a Claim Container Format—It Does Not Define All Claim Meanings

A JSON Web Token (JWT) is a format for representing claims as JSON and protecting them via mechanisms such as a JWS signature/MAC or JWE encryption. JWT provides the structure for carrying information; **the exact semantics of each claim also depend on the JWT specification, the protocol or profile in use, and the contract between issuer and recipient**.

For example, two tokens might both contain:

```json
{
  "sub": "user-42",
  "role": "admin"
}
```

Yet if one system defines `role` as organization-wide admin rights while another defines it as admin rights for a single project, having the same claim name does not mean the two values carry the same privilege scope. The recipient must never infer meaning solely from a claim's name.

When reading a JWT, identify three layers of information:

1. **JWT-defined claims:** general meaning in the JWT standard, such as `iss`, `sub`, `aud`, `exp`.
2. **Protocol/profile-defined claims:** meaning governed by a specification built on JWT, such as `auth_time` in OpenID Connect or `client_id` in the JWT access token profile.
3. **Application/integration-specific claims:** meaning agreed upon by integrating parties, such as `tenant_id`, `roles`, `department`.

All three layers can coexist in a single payload. What matters is knowing which specification defines the meaning and verification rules for each claim.

## 2. Claim Name Categories in RFC 7519

[RFC 7519, Section 4](https://www.rfc-editor.org/rfc/rfc7519#section-4) divides claim names into three classes: registered claim names, public claim names, and private claim names.

### Registered Claim Names

These are claim names defined in the JWT specification or registered in the corresponding claim registry. The core names defined by RFC 7519 are:

| Claim | General meaning |
| --- | --- |
| `iss` | Issuer – principal that issued the JWT |
| `sub` | Subject – principal the JWT refers to |
| `aud` | Audience – intended recipients |
| `exp` | Expiration Time – time when the token expires |
| `nbf` | Not Before – time when the token becomes valid |
| `iat` | Issued At – time when the token was issued |
| `jti` | JWT ID – unique identifier for the specific JWT |

These claims have standardized general meanings so diverse systems can interpret them uniformly. However, **registered does not mean mandatory**. At the generic JWT level, RFC 7519 treats these claims as optional; a profile or application may require one or more of them to be present.

For instance, a minimal JWT might omit `iat` or `jti` if the profile it follows does not require them. Conversely, a specific access token profile may mandate them.

### Public Claim Names

Public claim names are used publicly and must be chosen to minimize collision risk. RFC 7519 recommends **collision-resistant** names, such as names tied to an organization-controlled namespace or a URI owned by the organization.

Illustrative example:

```json
{
  "https://claims.example.com/tenant_id": "tenant-17",
  "https://claims.example.com/risk_level": "high"
}
```

The URI-shaped name here avoids colliding with claims defined by other organizations. It does not mean the recipient is permitted to fetch that URI or trust the claim simply because the string resembles a URL.

### Private Claim Names

Private claim names are agreed upon between producer and consumer to exchange private data. They have no built-in collision-resistant namespace like public claim names.

Example:

```json
{
  "tenant_id": "tenant-17",
  "roles": ["reviewer", "approver"],
  "department": "finance"
}
```

Names like `tenant_id`, `roles`, and `department` have meaning only under the producer/consumer contract. If multiple organizations or protocols use the same name for different semantics, collisions or misinterpretation can occur.

| Name class | Who defines the meaning? | Primary goal | Example |
| --- | --- | --- | --- |
| Registered | JWT spec or registered specification | Standardized semantics | `iss`, `sub`, `aud`, `exp` |
| Public | Organization/public spec with collision-resistant namespace | Avoid name collisions across parties | `https://claims.example.com/tenant_id` |
| Private | Integrating parties by agreement | Exchange private data | `tenant_id`, `roles` |

## 3. Distinguishing "Registered Claim" from "Protocol-Defined Claim"

These two concepts are not always mutually exclusive.

- **Registered claim** refers to the claim name's standardized/registered status and definition in the JWT ecosystem.
- **Protocol-defined claim** refers to where the claim's semantics and usage rules are specified for a particular protocol.

A claim can be defined by a protocol and simultaneously listed in the IANA JWT Claims Registry. Appearing in the registry does not mean every type of JWT must carry that claim or enforce the same business rule.

For example, OpenID Connect defines `auth_time` for ID Tokens. A system processing only JWT access tokens under a different profile must not treat `auth_time` as a universal mandatory condition for all JWTs. Conversely, an OpenID Connect client must follow OpenID Connect's interpretation of `auth_time` when that claim is requested.

Therefore, when encountering an unfamiliar claim, ask:

1. Is the claim name defined by core JWT?
2. Is the claim name registered in the IANA JWT Claims Registry, and which specification does the registry reference?
3. Does the current protocol/profile define this claim?
4. Is the claim mandatory, optional, or conditionally mandatory?
5. By what rules must the recipient validate its value?

Never classify a claim merely by eyeballing its name or guessing that it "looks standard."

## 4. Standard JWT Claims Are Not Synonymous with Mandatory Claims

RFC 7519 defines the semantics of registered claims without requiring every JWT to carry all of them. Whether a claim is mandatory is decided by the profile, protocol, or deployment contract.

Examples:

| Context | Claim rules |
| --- | --- |
| Generic JWT per RFC 7519 | `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti` are all optional at the generic format level |
| JWT access token per RFC 9068 | Profile mandates a specific claim set, including `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, `jti` |
| OpenID Connect ID Token | Mandatory `iss`, `sub`, `aud`, `exp`, `iat`; several other claims are conditionally required by the protocol |
| Application-internal JWT | Requirements depend on system contract and policy |

A validator must not apply one fixed claim checklist to every JWT. It must first know which token type, which profile, and which receiving resource the token belongs to.

## 5. Example: Claims in OAuth 2.0 JWT Access Tokens

[RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) defines a profile for representing OAuth 2.0 access tokens as JWTs. This profile uses core JWT claims and adds rules for the access token context.

Mandatory claims in the profile include:

| Claim | Role in the access token profile |
| --- | --- |
| `iss` | Authorization server that issued the token |
| `exp` | Expiration time of the access token |
| `aud` | Intended resource server or resource |
| `sub` | Subject of the access token |
| `client_id` | Client that requested the token |
| `iat` | Time when the token was issued |
| `jti` | Access token identifier |

Illustrative example:

```json
{
  "iss": "https://as.example.com/",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web-client",
  "iat": 1893452400,
  "exp": 1893456000,
  "jti": "at-9f82d1",
  "scope": "orders.read orders.write"
}
```

In this example:

- `iss`, `sub`, `aud`, `iat`, `exp`, `jti` are core JWT registered claims.
- `client_id` is specified by the access token profile to identify the OAuth client.
- `scope` represents permission scopes as agreed by the profile and authorization server; it is not one of the seven core registered claims of RFC 7519.

The profile also specifies identifying the token type via the JOSE header `typ`, typically using `at+jwt` or the corresponding media type per RFC 9068. `typ` sits in the header, not in payload claims.

### Why Checking Only the Signature Is Not Enough

A JWT with a valid signature might still not be an access token intended for the current API. The resource server must verify the right issuer, audience, token type, lifetime, and mandatory claims per RFC 9068. An OpenID Connect ID Token or another internal JWT must not be accepted as an access token merely because it was signed by a trusted system.

## 6. Example: Claims in OpenID Connect ID Tokens

OpenID Connect (OIDC) is an authentication protocol built on OAuth 2.0. An ID Token is a JWT containing claims about the authentication event and the authenticated subject.

Per [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html#IDToken), mandatory ID Token claims include:

| Claim | Meaning in an ID Token |
| --- | --- |
| `iss` | OpenID Provider issuing the ID Token |
| `sub` | Subject Identifier of the user |
| `aud` | Client ID of the intended recipient; may have multiple audiences per OIDC rules |
| `exp` | Expiration time of the ID Token |
| `iat` | Time when the ID Token was issued |

Other claims may be required conditionally:

| Claim | Meaning | When to pay attention |
| --- | --- | --- |
| `auth_time` | Time when the user actually authenticated | Required when the request uses `max_age`; client verifies authentication freshness |
| `nonce` | Value binding the ID Token to the Authentication Request | If the request sent `nonce`, the ID Token must return the matching value for client verification |
| `acr` | Authentication Context Class Reference | Expresses authentication context/assurance level per OIDC/OP convention |
| `amr` | Authentication Methods References | Describes authentication methods used |
| `azp` | Authorized party | Used in OIDC-specified scenarios, especially with multiple audiences |
| `at_hash` | Hash of the associated access token | Verified in applicable OIDC flows |

Illustrative example:

```json
{
  "iss": "https://id.example.com/",
  "sub": "user-42",
  "aud": "client-123",
  "exp": 1893456000,
  "iat": 1893452400,
  "auth_time": 1893452100,
  "nonce": "n-0S6_WzA2Mj",
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "otp"]
}
```

`auth_time` is not the same as `iat`: an ID Token can be issued after user authentication occurred. If the client requests recent authentication via `max_age`, checking `iat` alone is insufficient to prove the user just authenticated.

OIDC claims are not universal requirements for all JWTs. A resource server handling only access tokens must not require `nonce` or `auth_time` by ID Token rules by default.

## 7. Example: Claims in DPoP Proof JWTs

Demonstrating Proof of Possession (DPoP), defined in [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449), uses a proof JWT to demonstrate that the client holds the private key corresponding to the public key declared in the proof.

A DPoP proof is a distinct kind of JWT with its own rules. Key claims include:

| Claim | Role in a DPoP proof |
| --- | --- |
| `jti` | Unique identifier of the proof; supports detecting replayed proofs |
| `htm` | HTTP method of the request to which the proof is bound |
| `htu` | HTTP URI of the request to which the proof is bound per DPoP rules |
| `iat` | Time when the proof was created |
| `ath` | Access token hash, required when the proof accompanies an access token to a resource server |
| `nonce` | Challenge supplied by the authorization server or resource server when applicable |

Compact example:

```json
{
  "jti": "dpop-proof-7a91",
  "htm": "POST",
  "htu": "https://api.example.com/orders",
  "iat": 1893452400,
  "ath": "base64url-access-token-hash",
  "nonce": "server-provided-nonce"
}
```

DPoP also specifies the proof's JOSE header, including `typ: dpop+jwt`, supported asymmetric algorithms, and appropriate public-key information. Those are header parameters, not payload claims.

Key point: `jti` in a DPoP proof identifies that specific proof, whereas `jti` in an access token identifies the access token. An access token may be reused across multiple requests, whereas proofs must be generated and verified per-request under their own rules. Do not apply a proof's one-time-use policy to an access token simply because both carry a `jti` claim.

## 8. Standard Claims, Extension Claims, and Application-Specific Claims

Not every claim outside the core seven is an ad-hoc custom claim. They can be distinguished by defining authority:

| Example | Defining authority | Scope of use |
| --- | --- | --- |
| `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti` | RFC 7519 | Generic JWT |
| `client_id`, `scope` in JWT access tokens | RFC 9068 / OAuth profiles | Profile-compliant JWT access tokens |
| `auth_time`, `nonce`, `acr`, `amr`, `azp` | OpenID Connect Core | OIDC ID Tokens and corresponding OIDC auth flows |
| `htm`, `htu`, `ath` in proofs | RFC 9449 | DPoP proof JWTs |
| `cnf` | RFC 7800 and profiles using confirmation claims | Binding tokens to keys or confirmation data |
| `roles`, `groups`, `tenant_id`, `department` | Application contract or custom profile | Interpreted only by agreeing parties |

An extension claim can be standardized in an RFC or protocol without becoming a universal requirement for every JWT. For instance, `auth_time` has clear semantics in OIDC; a non-OIDC system must not ascribe the same semantics to it without a corresponding contract.

### Example: The `roles` Claim

Payload:

```json
{
  "sub": "user-42",
  "roles": ["admin", "auditor"]
}
```

The name `roles` does not on its own specify:

- Whether `admin` administers the whole system or only a single tenant.
- Whether roles are inherited or directly assigned.
- Whether roles apply across all APIs or only a single resource.
- How the recipient must combine roles with `aud`, `scope`, or policies.

Parties must define schema, data types, scoping, update rules, and handling when claims are missing or invalid. If a claim carries security impact, verify it comes from a trusted issuer and is bound to the right token type and audience.

## 9. Distinguishing Payload Claims from JOSE Header Parameters

JOSE-protected JWTs have a separate header and a payload carrying claims. Several fields look like token metadata yet reside in the header rather than the payload.

JWS header example:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "key-2026-01"
}
```

These are JOSE header parameters:

| Header parameter | Purpose |
| --- | --- |
| `alg` | Cryptographic protection algorithm declared in the header; the verifier must still enforce its own algorithm allowlist |
| `typ` | Content/token type in the JOSE/profile context, such as `at+jwt` or `dpop+jwt` |
| `kid` | Key-identifier hint for selecting a key from the trusted key set |

They are not payload claims. Conversely, `iss`, `sub`, `aud`, `exp`, `iat`, and `jti` normally live in payload claims.

Do not confuse `typ` with an application-defined payload claim `type`. `typ` is a JOSE header parameter; `type` in the payload has meaning only if defined by a profile or application.

Headers also do not establish trust by themselves. Never select arbitrary algorithms or key sources just because a token declares `alg`, `kid`, `jku`, or `x5u`; verify against the verifier's trust configuration and policy.

## 10. How to Determine Which Claims Must Be Checked

A validator should start from the token type and receiving resource—not by accepting any JWT with a valid signature.

Reference workflow:

1. **Identify the token type/profile:** RFC 9068 access token, OIDC ID Token, DPoP proof, or internal JWT.
2. **Determine the expected issuer and recipient:** trust configuration must come from administrative config, never from unverified claims self-establishing trust.
3. **Verify cryptographic protection:** verify the signature/MAC or JWE using allowed algorithms and keys.
4. **Validate profile-mandated claims:** never apply one generic checklist to all JWT types.
5. **Validate types and semantics:** `aud` may be a string or array under JWT; `scope` follows profile format; `roles` must follow application schema.
6. **Validate context:** is the token meant for the current API/client, and is it the right type and purpose?
7. **Handle unknown claims:** ignore or reject per profile/contract; never grant permissions from unrecognized claims.
8. **Enforce authorization:** verified claims are inputs to access decisions, not replacements for access control policies.

### Example Validator Matrix

| Token type | Core checks | Specific claims/attributes to inspect |
| --- | --- | --- |
| Generic application JWT | Issuer, signature, timestamps, audience per contract | Application-defined custom claims |
| OAuth JWT access token | RFC 9068 profile, issuer, audience, lifetime, token type | `client_id`, `jti`, `scope`, `cnf` if present |
| OIDC ID Token | OIDC Core, issuer, audience/client ID, timestamps, signature | `nonce`, `auth_time`, `azp`, `acr`, `amr` conditionally |
| DPoP proof JWT | RFC 9449, proof signature/key, method, URI, timestamp | `jti`, `htm`, `htu`, `ath`, `nonce` as applicable |

## 11. Designing Custom Claims Safely

When an application needs information beyond standardized claims, design an explicit contract.

### Choose Namespaced Names

- For public claims or claims shared across organizations, prefer collision-resistant names per RFC 7519 guidance.
- For private claims, use them only when parties control and agree on the contract; avoid colliding with standard or other-protocol names.
- Never repurpose standard claim names with different meanings.

### Define Schema and Semantics

For each custom claim, specify:

- Data type: string, number, boolean, array, or object.
- Value semantics and units.
- Scope: subject, tenant, client, resource, or system-wide.
- Data source and who is authorized to issue it.
- Whether the claim is mandatory or optional in each token profile.
- Validation rules, allowed values, and behavior when missing or mistyped.
- Schema versioning and backward compatibility rules.

Example claim contract:

```json
{
  "https://claims.example.com/tenant_id": "tenant-17",
  "https://claims.example.com/roles": ["invoice-reader", "invoice-approver"],
  "https://claims.example.com/permissions_version": 4
}
```

The contract must state clearly which issuer owns `tenant_id`, whether roles are tenant-scoped or global, and how `permissions_version` is used. Never infer privileges from field names alone.

### Omit Unnecessary Sensitive Data

JWS payloads can typically be read by anyone holding the token; Base64URL is not confidential encryption. Include only claims needed by the recipient and avoid putting passwords, secret keys, excessive personal data, or unnecessary details in tokens. If content confidentiality is needed, use appropriate encryption while still evaluating token storage and transmission risks.

## 12. Handling Unknown or Unsupported Claims

A JWT may contain extension claims unfamiliar to the verifier. Proper behavior depends on the protocol and the claim's role.

- If the claim carries supplemental info with no security impact, the verifier may ignore it per contract/profile.
- If the claim is mandatory per the profile, its absence must cause rejection.
- If the system relies on a claim to determine tenant, audience, permissions, or key binding yet cannot understand it, never continue as if the check passed.
- If two parties use the same claim name with different schemas/semantics, use versioning or namespacing to avoid misinterpretation.
- Never treat unknown claims as extra privileges, and never map unfamiliar values onto familiar roles.

JWT has no generic payload-claim mechanism that automatically marks arbitrary unknown claims as "critical." Profiles must therefore explicitly state which claims are essential, and verifiers must know how to handle unsupported ones. JOSE's `crit` mechanism applies to header parameters per JOSE rules, not as an arbitrary marker for payload claims.

## 13. Preventing Confusion Among JWT Types

A system may use several JWT types: access tokens, ID Tokens, DPoP proofs, internal assertions, or service-to-service exchange tokens. All can share the JWT structure and overlapping claim names while serving different purposes.

Risk arises when a verifier checks only the signature and then uses a JWT in the wrong context. Examples:

- An API accepts an ID Token as an access token.
- A client treats an access token as proof of user login.
- A resource server accepts a DPoP proof as an access token.
- A JWT from one issuer or audience is accepted at a different resource.

Mitigations:

1. Define clear profiles for each token type.
2. Validate `typ` in the JOSE header when required by the profile.
3. Bind issuer, audience, and key sets to the specific token type.
4. Validate profile-mandated claims and specific conditions.
5. Never reuse one permissive validator across all JWTs just because they share the same format.
6. If the same issuer mints multiple token types, still separate token type, audience, and claim semantics.

This reflects the **explicit typing** and token-context isolation principles in [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725).

## 14. Summary Comparison: Same Claim Name, Different Contexts

| Claim | In generic JWT | In a protocol/profile | What the verifier must do |
| --- | --- | --- | --- |
| `sub` | Subject of the JWT | OIDC: user subject identifier; RFC 9068: access token subject | Interpret within the issuer and profile scope |
| `aud` | Intended recipient | OIDC ID Token: client; access token: resource server/API | Match against the token's right recipient type |
| `iat` | Issuance time | OIDC ID Token/access token: issuance time of that specific token | Do not confuse with user authentication time (`auth_time`) |
| `jti` | JWT ID | Access token: token ID; DPoP: proof ID | Enforce replay/revocation against the right object |
| `nonce` | Not one of RFC 7519's seven core registered claims | OIDC: binds ID Token to Authentication Request; DPoP: protocol challenge | Validate per protocol and exact flow |
| `scope` | Not a core RFC 7519 claim | OAuth JWT access token: permission scopes per profile | Do not treat scope as audience or grant access outside policy |
| `roles` | No universal semantics defined by RFC 7519 | Typically defined by application/provider | Validate agreed schema, issuer, scope, and mapping |

Crucially, never interpret claims independently of token type. Identical names like `sub` or `aud` can appear across multiple token types while recipients hold different expectations.

## 15. Checklist When Integrating a New JWT Type

Before accepting JWTs from a new issuer or protocol, establish:

| Question | What must be clarified |
| --- | --- |
| What type of token is it? | Access token, ID Token, DPoP proof, or custom JWT |
| Which specification defines it? | RFC, OIDC Core, profile, or application contract |
| Which issuer is trusted? | Expected `iss` value and trusted key source |
| Which audience is accepted? | Resource server or client identifier per profile |
| Which claims are mandatory? | Claim list, data types, and requirement conditions |
| Which claims are optional? | Behavior when absent or carrying unsupported values |
| Which claims are protocol-specific? | Semantic and validation rules per protocol |
| Are custom claims namespaced? | Avoid name collisions and define schema |
| Which header parameters must be checked? | `typ`, `alg`, `kid`, and relevant JOSE rules |
| How are unknown claims handled? | Ignore or reject per profile and security role |
| How are permissions decided? | Map claims to defined authorization policy |
| Could this token be confused with another type? | Check explicit typing, issuer, audience, and purpose |

## 16. Key Principles to Remember

1. JWT is a claim container format; not every claim is defined by RFC 7519.
2. RFC 7519 distinguishes registered, public, and private claim names.
3. The seven core registered claims are `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`; they are optional in generic JWTs unless required by a profile.
4. "Registered claim" and "protocol-defined claim" describe two different dimensions; a protocol claim can also be registered.
5. OAuth JWT access tokens, OIDC ID Tokens, and DPoP proofs each have distinct claim sets and rules; do not share one permissive validator.
6. JOSE header parameters such as `alg`, `typ`, and `kid` are not payload claims.
7. Custom claims need clear namespacing, schema, semantics, data types, and validation policies.
8. Never infer meaning or privileges from claim names alone; identical names can carry different scopes across profiles.
9. Handle unknown claims per protocol; essential claims that are not understood must trigger rejection rather than being ignored.
10. Verify cryptographic protection, issuer, audience, token type, and mandatory claims before using claims for authorization.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Sections 4 and 10.1](https://www.rfc-editor.org/rfc/rfc7519): registered, public, private claim names, and claim registration.
- [IANA — JSON Web Token Claims Registry](https://www.iana.org/assignments/jwt/jwt.xhtml#claims): catalog of registered claim names and referencing specifications.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims and rules specific to JWT access tokens.
- [OpenID Connect Core 1.0, Sections 2 and 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDToken): ID Tokens and OIDC authentication claims.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): claims and headers of DPoP proof JWTs.
- [RFC 7800 — Proof-of-Possession Key Semantics for JSON Web Tokens](https://www.rfc-editor.org/rfc/rfc7800): confirmation claim `cnf` and binding tokens to keys.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): explicit typing, context isolation, and JWT verification best practices.

**Conclusion:** Standard JWT claims provide common semantics for the token format; protocol/profile claims add flow-specific meanings and usage constraints; application-specific claims require explicit contracts to avoid collisions and misinterpretation. Always establish the token type and applicable specification before deciding which claims are mandatory, how to verify them, and how to use them for authorization.
