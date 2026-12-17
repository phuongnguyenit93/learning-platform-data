# Validating `iss`, `aud`, and `azp` Against OIDC Conditions

When an application receives an ID token from an OpenID Provider, it must verify that the token was issued by the expected issuer and intended for the right client. The three claims `iss`, `aud`, and `azp` validate three distinct aspects: **who issued the token, who the intended recipients are, and which client is authorized to use the token**. Skipping these checks can lead an application to accept an ID token with a valid signature that was issued for a different system, by a different issuer, or for an unexpected party.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. This lesson covers protocol-level and general security architecture concepts, independent of Java, Spring, or any specific framework.

## 1. Why Must `iss`, `aud`, and `azp` Be Checked?

An ID token is a JWT issued by an OpenID Provider to communicate user authentication results to an OIDC client (Relying Party). An ID token can carry a valid signature and still not be permitted for use in the receiving application.

For example, an organization has two applications:

- `client_id=planner-web`: a task management application.
- `client_id=expense-portal`: an expense management application.

Both applications may trust the same OpenID Provider. If `expense-portal` receives an ID token issued for `planner-web`, the signature may still be valid because the same issuer signed it. However, the token was not issued for `expense-portal`, so the application must reject it. Checking the signature while ignoring audience breaks the boundary between clients.

Each of the three claims plays a specific role:

| Claim | Question | Core Check |
|---|---|---|
| `iss` (issuer) | Who issued the ID token? | The value must match the exact issuer configured and trusted by the client. |
| `aud` (audience) | Who was the token issued for? | Must contain the `client_id` of the OIDC client validating the token. |
| `azp` (authorized party) | Which client is authorized to use the token? | If present, must be checked per OIDC; typically must equal `client_id`. Especially important when `aud` has multiple values. |

A concise way to remember: `iss` identifies the issuing source; `aud` identifies the intended recipient; `azp` identifies the authorized party. None of these claims replace signature verification, expiration checks, nonce validation, or other OIDC requirements.

## 2. `iss`: Verifying the Right OpenID Provider

`iss` is the issuer identifier of the OpenID Provider that issued the ID token. When configuring OIDC, the client needs a trusted issuer, typically obtained from integration configuration or verified during provider onboarding.

According to OIDC Core, the `iss` value in the ID token must match the issuer identifier expected by the client. Matching is an exact, case-sensitive string comparison; the client must not arbitrarily normalize URLs before comparing.

For example, the client has configured the issuer:

```text
https://login.example.test/tenant-a
```

The following values must not be automatically treated as equivalent:

```text
https://login.example.test/tenant-a/
https://LOGIN.example.test/tenant-a
https://login.example.test/tenant-b
https://other-idp.example.test/tenant-a
```

Differences in trailing slashes (`/`), letter casing, path, or hostname may represent a different issuer. Clients must not strip trailing `/`, alter hostnames, or infer that two issuers are the same just because they point to the same infrastructure.

### Where Should the Issuer Come From?

The client should start from a preconfigured, trusted issuer. When using OIDC Discovery, the client downloads metadata over HTTPS from the discovery address associated with the known issuer, verifies the certificate/hostname, and confirms that the `issuer` field in the metadata matches the configured issuer exactly. The client then uses the endpoints and JWKS URL specified in the verified metadata.

Do not read `iss` from an unverified ID token and use that value to automatically discover endpoints or fetch keys from an arbitrary server. Doing so lets an attacker-crafted token steer the client to an untrusted issuer or JWKS. For applications supporting multiple issuers, an allowlist of permitted issuers or an independent issuer resolution flow is required before processing the transaction.

### Why Is Issuer Mismatch Dangerous?

An issuer mismatch can occur in situations such as:

- A client accepts a token from another IdP that happens to share keys or account names.
- A multi-tenant application confuses a token from one tenant with another tenant.
- A client suffers an issuer mix-up attack when interacting with multiple Authorization Servers.
- Discovery configuration points to the wrong environment, such as staging instead of production.
- An attacker submits a valid token from an issuer the application does not intend to trust.

Even if `sub` or email in the token matches an internal account, an issuer mismatch must still cause the token to be rejected. OIDC identities must be scoped to the issuer; the same `sub` across two different issuers does not automatically refer to the same person.

## 3. `aud`: Checking Whether the ID Token Is Meant for This Client

`aud` is the audience claim, identifying one or more recipients for which the ID token was issued. Per OIDC Core, `aud` must contain the OAuth 2.0 `client_id` of the Relying Party validating the ID token.

Suppose the validating client has:

```text
client_id = planner-web
```

Possible cases:

| `aud` value in ID token | Check result for `planner-web` |
|---|---|
| `"planner-web"` | Passes audience check. |
| `["planner-web"]` | Passes audience check. |
| `["planner-web", "reporting-client"]` | Contains client; must additionally check `azp` per OIDC conditions. |
| `"expense-portal"` | Reject: token is not intended for this client. |
| `["reporting-client", "expense-portal"]` | Reject: does not contain `planner-web`. |

`aud` can be represented as a single string or an array of strings. During validation, the client must verify that its own `client_id` is a valid audience, avoiding naive array-to-string comparisons and never accepting a token merely because `aud` contains some arbitrary value.

### Audience Is Not the Issuer

These two claims are easily confused:

- `iss` is usually the URL identifying the OpenID Provider.
- `aud` contains the `client_id` or designated audiences of the ID token.

Do not compare `aud` against the issuer URL. Also do not use `client_id` as a substitute for checking `iss`. A token must simultaneously come from the right issuer and be intended for the right client.

### Do Not Use an ID Token as an API Access Token

In OIDC, an ID token typically has the OIDC client as its `aud`. APIs usually require an access token whose audience/resource matches the API itself. For example, an ID token with `aud=planner-web` must not be used to call `calendar-api` merely because both trust the same issuer. The Resource Server must validate access tokens against the API contract, while the OIDC client validates ID tokens against the OIDC contract.

## 4. `azp`: Identifying the Authorized Party

`azp` is the **Authorized Party** claim in an ID token. It indicates the party authorized to use the ID token. Typically, the `azp` value is the `client_id` of the OIDC client.

`azp` is particularly useful when `aud` has multiple values. When an ID token is targeted at multiple audiences, the client needs to know which client is authorized to use the token in the current transaction.

OIDC Core gives the following validation recommendations:

- If `aud` contains multiple audiences, the client **SHOULD** check `azp`.
- If the `azp` claim is present, the client **SHOULD** verify that its value equals the client's own `client_id`.

The keyword SHOULD in the specification is a strong recommendation rather than a MUST requirement. A deployment can enforce a stricter policy—such as requiring `azp` to be present whenever `aud` contains multiple values—if the contract with the OpenID Provider guarantees it. Clients should document this policy in integration configuration and avoid arbitrary interpretation.

Suppose the validating client is `planner-web`:

| `aud` | `azp` | Assessment |
|---|---|---|
| `"planner-web"` | Absent | Audience matches; there is no requirement to check `azp` simply because the claim is absent. |
| `"planner-web"` | `"planner-web"` | Both audience and authorized party match. |
| `["planner-web", "reporting-client"]` | `"planner-web"` | Matches; authorized party is the current client. |
| `["planner-web", "reporting-client"]` | `"reporting-client"` | Does not match current client; should be rejected. |
| `["planner-web", "reporting-client"]` | Absent | OIDC Core recommends checking `azp`; client policy must define how to handle this and may reject under strict mode. |
| `"expense-portal"` | `"planner-web"` | Reject because `aud` does not contain the client, even though `azp` matches. |

`azp` is not a scope, role, or API permission. Nor is it proof that the user has permissions inside the application. It adds context about the authorized client in the ID token; audience and issuer checks remain mandatory.

## 5. Placing the Three Claims in the ID Token Validation Flow

Validating `iss`, `aud`, and `azp` is part of the complete ID token validation pipeline. Never simply decode the JWT and trust claims in the payload. The payload can be read without a key; integrity and origin are established only after verifying the signature with a trusted key.

General flow:

1. Retrieve the ID token from the token response of the pending OIDC transaction.
2. Determine the expected issuer from the client's trusted configuration, not from an unverified token.
3. Fetch the OIDC configuration/JWKS associated with the verified issuer over HTTPS; verify TLS and confirm the issuer in metadata.
4. Check JWT structure, permitted signing algorithm, and select the matching public key, typically using `kid` in the JOSE header.
5. Verify the signature with the trusted key. If the token is encrypted per OIDC configuration, decrypt per configuration and proceed to verify the signed content as required.
6. Match `iss` against the expected issuer using exact comparison.
7. Verify that `aud` contains the application's `client_id`.
8. If `aud` has multiple values, check `azp` per OIDC recommendations; if `azp` is present, verify it matches `client_id`. Enforce stricter policy if required by the integration profile.
9. Verify time claims such as `exp`, `iat`, and `nbf` if present, per OIDC rules and a reasonable clock skew policy.
10. Verify `nonce` if the authorization request included a nonce; check `auth_time`, `acr`, `amr`, `c_hash`, or `at_hash` when required by the flow and authentication requirements.
11. Accept the authentication result only when all mandatory checks succeed; only then link the identity and create an application session.

```mermaid
flowchart TD
    A[Receive ID token from token response] --> B[Get trusted issuer from client configuration]
    B --> C[Download metadata and JWKS over verified HTTPS]
    C --> D[Verify algorithm and signature]
    D --> E{Signature valid?}
    E -- No --> X[Reject ID token]
    E -- Yes --> F{iss matches exactly?}
    F -- No --> X
    F -- Yes --> G{aud contains client_id?}
    G -- No --> X
    G -- Yes --> H{Multiple aud values or azp present?}
    H -- Yes --> I[Check azp per OIDC and policy]
    H -- No --> J[Check expiration, nonce, and related claims]
    I --> K{azp valid?}
    K -- No --> X
    K -- Yes --> J
    J --> L{Remaining checks pass?}
    L -- No --> X
    L -- Yes --> M[Accept authentication and handle session]
```

## 6. ID Token Examples and Evaluation

Suppose an OIDC client has the configuration:

```json
{
  "issuer": "https://login.example.test/tenant-a",
  "client_id": "planner-web"
}
```

### Valid Example with a Single Audience

Illustrative payload after the JWT signature has been verified:

```json
{
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-4821",
  "aud": "planner-web",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "n-0S6_WzA2Mj"
}
```

Evaluation:

- `iss` matches the configured issuer.
- `aud` contains the exact `client_id`.
- `azp` is absent; with a single audience, there is no requirement to check `azp` simply because the claim is absent.
- The client must still verify signature, expiration, nonce, and other transaction conditions.

### Valid Example with Multiple Audiences and Matching `azp`

```json
{
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-4821",
  "aud": ["planner-web", "reporting-client"],
  "azp": "planner-web",
  "exp": 1893456000,
  "iat": 1893452400
}
```

`aud` contains `planner-web`; `azp` also explicitly identifies `planner-web` as the authorized party. This pair of claims matches the validating client, provided the signature and remaining checks are all valid.

### Example That Must Be Rejected Due to Wrong Issuer

```json
{
  "iss": "https://attacker.example.test",
  "sub": "user-4821",
  "aud": "planner-web",
  "azp": "planner-web"
}
```

`aud` and `azp` may match, but `iss` is not a trusted issuer. The client must reject the token. Never ignore an issuer error simply because the user or email in the token looks familiar.

### Example That Must Be Rejected Due to Wrong Audience

```json
{
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-4821",
  "aud": "expense-portal",
  "azp": "planner-web"
}
```

The issuer matches, but the token was not issued for `planner-web`. `azp` cannot compensate for a wrong audience; the client must reject it.

### Example That Must Be Rejected Due to Authorized Party Mismatch

```json
{
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-4821",
  "aud": ["planner-web", "reporting-client"],
  "azp": "reporting-client"
}
```

`aud` contains `planner-web`, but `azp` identifies `reporting-client` as the authorized party. Under the `azp` check for the current client, the token is invalid and should be rejected.

The payloads above illustrate claims only. Never treat a JSON payload as a trusted token before verifying the signature and OIDC conditions. An attacker can craft JSON containing plausible-looking values.

## 7. Handling `kid`, JWKS, and Key Rotation

ID tokens are typically signed using the OpenID Provider's private key. The client verifies the signature using the corresponding public key, usually published at `jwks_uri` in metadata.

The JOSE header may include `kid` (Key ID) to hint at which key in the JWKS should be used. `kid` is only a key selector, not proof that a key is trustworthy. The client must:

- Fetch JWKS from the URL bound to the verified and trusted issuer.
- Select a key with matching `kid`, key type, and algorithm per configuration.
- Verify the signature using a vetted JOSE/OIDC library.
- Never trust `jku`, `x5u`, or arbitrary key URLs provided by an unverified token unless allowed by the profile and trust policy.
- Cache JWKS with a reasonable TTL and support refreshing when the issuer rotates keys.

If `kid` is not found, the client may perform a bounded policy-compliant JWKS refresh and retry verification. Do not fetch JWKS repeatedly on every failing token, as this can be abused to cause overload. If the signature still fails to verify, reject the token and log an error without raw token material.

Key rotation may cause a valid ID token to use a new key before the client refreshes its JWKS cache. A proper caching and refresh strategy is needed, but never accept an arbitrary key just to "fix" errors. Keys must always remain bound to the trusted issuer.

## 8. Multiple Issuers, Multiple Tenants, and Identity Linking

An application may integrate with multiple OpenID Providers or multiple tenants of the same provider. In that case, using `sub` alone to identify a user is insufficient. OIDC defines the subject identifier within the scope of an issuer; the same `sub` string from two different issuers may represent two different accounts.

Applications should use the `(iss, sub)` pair as the linked OIDC identifier. For example:

| Issuer | Subject | Linked Identity |
|---|---|---|
| `https://login.example.test/tenant-a` | `user-4821` | Account A in tenant A. |
| `https://login.example.test/tenant-b` | `user-4821` | A different account in tenant B. |

Do not automatically merge two accounts merely because `sub`, email, or display name match. Account linking requires a separate verification workflow, such as having the user already signed into an existing account confirm the link, or an administrator executing it under organizational policy.

For multi-issuer applications, configuration must explicitly specify which issuers are allowed, which client registration belongs to each issuer, which redirect URIs are used, and which token endpoint/JWKS corresponds to each. Do not pick an issuer solely from a claim inside an unverified ID token.

## 9. Distinguishing `aud` and `azp` from API Access Permissions

`aud` and `azp` in an ID token serve to verify whether the token was issued for the OIDC client. They are not scopes or permissions. A valid ID token only allows the client to accept the user's authentication result; it does not authorize the client to call arbitrary APIs.

When calling APIs:

- The client sends an access token, never an ID token as a substitute.
- The Resource Server validates the access token against its issuer, audience/resource, signature or status, expiration, and supported profile.
- The API checks the scope/permissions required for the action.
- The API continues by checking permissions on the specific resource, such as owner, tenant, and sharing relationships.

An access token may be opaque or a JWT. Do not assume the `aud` claim in an access token always has the same meaning or value as `aud` in an ID token; follow the access token profile and the API's contract.

## 10. Common Validation Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Skipping the `iss` check | Accepts tokens from untrusted issuers or other tenants. | Match the issuer exactly against trusted configuration. |
| Comparing issuers after self-normalizing URLs | May accidentally conflate two different issuers. | Compare strictly per OIDC without stripping slashes or altering case. |
| Checking only signature, skipping `aud` | Client may accept an ID token issued for another application. | Require `aud` to contain `client_id`. |
| Accepting any `azp` | Token may designate another client as the authorized party. | If `azp` is present, verify it matches `client_id`; check when `aud` has multiple values. |
| Assuming `azp` replaces `aud` | A token not intended for the client may still be accepted. | Check both `aud` and `azp` per rules; do not use one claim to compensate for the other. |
| Fetching JWKS URL from an unverified token | Attackers can steer the client to keys they control. | Bind JWKS to the configured issuer and verified metadata. |
| Only decoding the JWT and trusting the payload | The payload can be tampered with or forged. | Verify the signature and all mandatory claims. |
| Using `sub` or email as a global identifier | Cross-issuer/tenant account mislinking. | Use `(iss, sub)` and a secure account-linking workflow. |
| Using an ID token to call APIs | The API receives a token with the wrong audience/purpose. | Use a properly scoped access token for the resource and validate it at the Resource Server. |

## 11. `iss`, `aud`, `azp` Test Matrix

Suppose the client has trusted issuer `https://login.example.test/tenant-a` and `client_id=planner-web`.

| Test Case | `iss` | `aud` | `azp` | Expected Outcome |
|---|---|---|---|---|
| 1 | Matches | `planner-web` | Absent | Passes these claim checks. |
| 2 | Matches | `planner-web` | `planner-web` | Passes these claim checks. |
| 3 | Matches | `[planner-web, reporting-client]` | `planner-web` | Passes these claim checks. |
| 4 | Matches | `[planner-web, reporting-client]` | `reporting-client` | Reject because authorized party does not match current client. |
| 5 | Matches | `[planner-web, reporting-client]` | Absent | Apply OIDC recommendation and policy; may reject under strict profile. |
| 6 | Mismatch | `planner-web` | `planner-web` | Reject due to issuer mismatch. |
| 7 | Matches | `expense-portal` | `planner-web` | Reject because audience does not contain client. |
| 8 | Matches | `[reporting-client, expense-portal]` | `planner-web` | Reject because audience does not contain client. |
| 9 | Matches | `planner-web` | `expense-portal` | Reject because `azp` is present and does not match client per OIDC check. |
| 10 | Matches | Valid | Valid | Still reject if signature, `exp`, nonce, or other mandatory check fails. |

"Passes these claim checks" does not mean the token is fully accepted. Signature, algorithm, expiration, nonce, and other OIDC conditions must still pass.

## 12. Key Takeaways

During ID token validation, `iss` must match the trusted issuer exactly; `aud` must contain the OIDC client's `client_id`; and `azp` identifies the authorized party and must be checked per OIDC conditions, especially when `aud` has multiple values. OIDC Core recommends checking `azp` when multiple audiences are present and whenever the claim appears; deployments may enforce stricter policies under provider contracts. Never use `azp` to replace `aud`, never normalize issuers arbitrarily, and never fetch JWKS from a source dictated by an unverified token. These three claims must be validated alongside signature, expiration, nonce, and other OIDC requirements before establishing a session. ID tokens are for clients; APIs require access tokens with the right audience/resource and must independently enforce authorization.

## Reference Standards

- OpenID Connect Core 1.0 — Sections 2 (ID Token) and 3.1.3.7 (ID Token Validation).
- RFC 7519 — *JSON Web Token (JWT)*, `iss` and `aud` claims and audience representation.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- OpenID Connect Discovery 1.0 — issuer, metadata, and JWKS endpoint.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
