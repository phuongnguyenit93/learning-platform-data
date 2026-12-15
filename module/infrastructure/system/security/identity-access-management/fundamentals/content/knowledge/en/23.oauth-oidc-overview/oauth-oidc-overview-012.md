# Claim

## 1. A Claim Is a Statement Placed in a Trust Context

In IAM, a **claim** is a statement about a subject or a security context. A claim is commonly represented as a **name-and-value** pair, such as:

```json
{
  "sub": "user-7c42",
  "name": "Nguyễn Lan",
  "email_verified": true
}
```

In the example, `sub`, `name`, and `email_verified` are claim names; the corresponding strings and boolean value are claim values. The entire set of statements is called a **claim set**.

A claim's meaning does not lie solely in its name and value. The consumer must also know **who issued it, whom the statement is intended for, when it is valid, and which decisions it may inform**.

For example, a browser-submitted request containing `"role": "admin"` does not prove the sender is an administrator. A token with a valid signature also only confirms the issuer and integrity under the verified mechanism; the application must still evaluate whether that source has authority to make the statement being used.

A claim is a concept about asserted information. JWT is one way to represent and protect a claim set; not every claim in an identity system must reside inside a JWT. See [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html).

## 2. Reading a Claim Set Through an Example

Suppose a learning portal uses OIDC to sign in. A decoded ID token payload might look like this:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-7c42",
  "aud": "learning-web",
  "iat": 1767225600,
  "exp": 1767225900,
  "auth_time": 1767225480,
  "nonce": "example-transaction-nonce",
  "name": "Nguyễn Lan",
  "email": "lan@example.com",
  "email_verified": true,
  "amr": ["pwd", "otp"]
}
```

This is illustrative data, not a usable token: it lacks the full cryptographic protection structure and timestamps are fixed values to explain the lesson. Being able to read JSON does not confirm any information inside is trustworthy.

The following questions can be asked when reading the example:

| Information group | Claim in the example | Question to answer |
| --- | --- | --- |
| Issuer | `iss` | Which system is making the statement? |
| Subject | `sub` | Which identity in the issuing system does this statement relate to? |
| Recipient | `aud` | Was the token issued for the application currently processing it? |
| Token time | `iat`, `exp` | When was the token issued and is it still within its accepted lifetime? |
| Sign-in transaction | `nonce` | Does the result match the sign-in attempt initiated by the application? |
| Profile | `name`, `email`, `email_verified` | Which information can be used for display or a related workflow? |
| Authentication context | `auth_time`, `amr` | When did the user authenticate and by which methods? |

In this example, `exp - iat = 300` seconds, meaning the span from issuance to expiration is five minutes. `auth_time` is earlier than `iat`, illustrating that token issuance time is not necessarily when the user just re-authenticated.

A proper UI use is displaying Lan's name after the login flow is verified. An improper use is seeing `email_verified: true` and granting tuition-editing rights. Those two decisions require different kinds of evidence.

## 3. Standard Names and System-Specific Claims

### 3.1. Some Common JWT Claims

| Claim | Basic meaning |
| --- | --- |
| `iss` | Token issuer |
| `sub` | Token subject |
| `aud` | One or more intended recipients |
| `exp` | Expiration time; the token must no longer be accepted from this point on, accounting for configured clock skew |
| `nbf` | Earliest time at which the token begins to be accepted |
| `iat` | Issuance time |
| `jti` | Identifier of the JWT |

`exp`, `nbf`, and `iat` use NumericDate, measured in seconds since the Unix epoch. When working in Java, pay attention to the difference between seconds and milliseconds; do not pass a seconds value directly into an API expecting milliseconds.

The base JWT RFC does not require every token to include all the claims above. Protocols or profiles using JWT specify additional required claims and corresponding validation rules. See [RFC 7519, Section 4 — JWT Claims](https://www.rfc-editor.org/rfc/rfc7519.html#section-4).

For example, one cannot infer that an ID token is allowed to omit `sub` merely because that claim is optional in base JWT. The contract of the specific token type is the basis for determining validity.

### 3.2. Business Claims Must Have a Clear Contract

Suppose the learning portal needs to know an instructor's department. The design team can agree on a custom claim such as:

```json
{
  "https://claims.example.com/department": "training"
}
```

Namespaced names reduce the risk of two parties using the same name with different meanings. A URL-shaped namespace is an identifier name, not an instruction forcing the application to make an HTTP call to that URL.

JWT claim names can belong to registered, collision-resistant public, or private names agreed upon by parties. The word **private** in "private claim name" refers to how the name is agreed upon, not a promise that the value is encrypted or kept confidential.

For the example's department claim, at minimum agree on:

- Which source has authority to determine department: HR records, an administrator, or user self-declaration?
- Is the value a string or a list? Does `training` mean the same thing across organizations?
- Which applications is the claim issued to and what is it used for?
- When transferring departments, how is old data updated or invalidated?

Clear naming is the first step. Governing the data source and claim semantics enables the application to use it consistently.

## 4. Where Do Claims Appear in OAuth and OIDC?

| Container or provider of information | Purpose | Primary consumer |
| --- | --- | --- |
| OIDC ID token | Conveys information about user authentication outcome | OIDC client, also called relying party |
| OIDC UserInfo response | Provides claims about the user within permitted access rights | OIDC client |
| JWT-formatted OAuth access token | Carries information the API needs to verify and enforce permissions per profile | Resource server |
| Metadata associated with non-self-describing access token | Provides needed info via an agreed system mechanism, such as introspection | Resource server |

**Do not use an ID token in place of an access token to call an API.** A valid ID token for `learning-web` is not implicitly valid authorization evidence for `course-api`.

OAuth does not mandate access tokens to be JWTs. If an access token is non-self-describing, the client must not try to decode it as a JWT and infer permissions. Even when an access token is a JWT, the client should handle it per the published contract rather than arbitrarily depending on its internal payload. [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html) defines one specific profile; it does not turn every OAuth access token into a JWT.

With OIDC, scopes like `profile` and `email` are ways to request groups of user information. Requesting does not guarantee all claims are available or present in the ID token; the application must handle the actual returned data. When using UserInfo, verify `sub` matches the subject in the verified ID token. See [OpenID Connect Core — Claims](https://openid.net/specs/openid-connect-core-1_0.html#Claims).

## 5. From Received Claims to Usable Claims

A conceptual pipeline for processing JWTs on a backend comprises these validation layers:

```mermaid
flowchart TD
    A[Receive token from request or login result] --> B[Identify token type and applicable contract]
    B --> C[Verify cryptographic protection with trusted config]
    C --> D[Verify issuer, audience, time, and protocol bindings]
    D --> E[Verify required claims, data types, and authoritative source]
    E --> F[Build verified identity context]
    F --> G[Apply policy on actions and resources]
```

If a mandatory condition fails, the processing flow must reject the result rather than continuing with optimistic assumptions. The diagram organizes responsibilities, not a cryptographic verification algorithm to rewrite yourself.

Principles to preserve when choosing libraries and configurations:

- Accept only algorithms and keys matching trusted configuration; do not let sender-supplied data dictate the entire verification policy.
- Match issuer and audience per contract. A valid signature on a token intended for another application still fails usage conditions.
- Check time constraints; clock skew allowance must be small and intentional, not a way to bypass expired tokens.
- Separate processing rules across token types to avoid confusing ID tokens with access tokens.
- Place only verified claims into the context used for security decisions.

This guidance aligns with [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

In OIDC, apply the full rules of the flow in use. For instance, if `nonce` was sent when initiating sign-in, verify the corresponding value in the result; for multi-audience cases, there are also related checks specified by the profile. Do not treat the list above as a substitute for a library's protocol validator.

### Signatures Do Not Prove Every Value Is Business-Accurate

Suppose users may edit their own "job title" profile field. The issuer places that value into the token and signs the token properly. This does not turn a self-declared field into sufficient evidence for granting administrative privileges.

In the learning portal design, the implementation team should distinguish:

| Claim in the example | Data source | Appropriate usage |
| --- | --- | --- |
| Display name | User profile permitted to be edited | Display in UI, while rendering safely |
| Department synced from HR system | Authoritative organizational management source | One input to an agreed policy |
| Course admin role | Controlled permission-granting process | Evaluate permissions by role and course scope |

The token-signing system also needs to restrict client applications from requesting or injecting values into claims that affect privileges.

## 6. How Are Claim, Scope, Role, and Attribute Related?

| Concept | Role | Example in the learning portal |
| --- | --- | --- |
| Claim | Statement transmitted to a consumer | `"department": "training"` under a custom contract |
| Attribute | Property of a subject, resource, or environment | Department in HR records |
| Scope | Access extent requested by or granted to an application | `courses.read` |
| Role | Role mapped to permissions under policy | `course-editor` |

An attribute can be carried inside a token as a claim. Scope and role information can also be represented by claims in an access token profile. Therefore, these concepts are related but not synonymous.

For example, a JWT access token in the illustrative system might carry a snippet like:

```json
{
  "aud": "course-api",
  "scope": "courses.read courses.update",
  "roles": ["course-editor"],
  "https://claims.example.com/tenant_id": "tenant-a"
}
```

This snippet extracts only part of a payload to illustrate business data, not a complete token or minimal claim set under RFC 9068. Scope names, role names, and the tenant claim belong to the example's contract.

RFC 9068 mentions `roles`, `groups`, and `entitlements` claims, yet does not define a universal set of role names for all systems. The value `course-editor` only has meaning once the issuer and API agree on which permissions it represents. See [RFC 9068, Section 2.2.3.1](https://www.rfc-editor.org/rfc/rfc9068.html#section-2.2.3.1).

In this design, Course API can require simultaneously an update scope, an appropriate role, and that the course belongs to the right tenant. Having the role does not bypass the remaining constraints.

## 7. Using Claims to Link Identity Stably

In OIDC, applications use the **`iss` and `sub`** pair as the stable identifier basis for a user from the corresponding issuer. Do not use display name or email as a stable key guaranteed by OIDC. Moreover, pairwise subjects can cause the same person to receive different `sub` values across different client groups. See [OpenID Connect Core, Section 5.7 — Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Example:

```text
Issuer A: sub = user-101
Issuer B: sub = user-101
```

Two identical `sub` strings do not prove this is the same person. The application must preserve issuer context rather than merging two accounts by matching ID strings.

Similarly, when Lan changes her email, her courses and learning history should not vanish merely because the email field changed. In the illustrative system, the internal profile can use its own ID and link to the verified issuer/subject pair.

`email_verified: true` states that the issuer verified control of the address at verification time, per the issuer's mechanism. It does not by itself prove administrative privilege, current employee status, or ownership of another account with the same email. Do not auto-link sensitive accounts purely by email comparison; a linking flow with appropriate evidence is required.

## 8. Authentication Claims and Privilege Claims

Some claims describe **how or when authentication occurred**, rather than permission to manipulate data:

- `auth_time`: when user authentication occurred, distinct from token issuance time.
- `amr`: methods used in authentication, with semantics agreed upon by participating parties.
- `acr`: authentication context class, to be checked against policy and the issuing system's definitions.

For example, RFC 8176 defines `pwd` for password and `otp` for one-time password in `amr`. See [RFC 8176 — Authentication Method Reference Values](https://www.rfc-editor.org/rfc/rfc8176.html).

Applications should not see a string that looks MFA-related and automatically conclude the user has admin rights. Even when authentication context satisfies requirements, permissions on the action must still be checked separately.

Suppose exporting learning results requires class management permission and sufficiently fresh authentication. The design team can set two independent conditions:

```text
1. The actor has permission to export reports for the requested class.
2. Authentication context and freshness satisfy policy for that action.
```

If the first condition is missing, requiring re-authentication does not grant extra permissions. If the second condition is missing, having class management permission is still insufficient to complete the action under this policy.

## 9. Claims May Be Accurate at Issuance Yet Stale at Use

Tokens contain data issued at a point in time. Depending on architecture, they do not automatically update when profiles or permissions change in the source system.

Consider a hypothetical scenario with a JWT access token that an API only verifies locally:

| Time | Event |
| --- | --- |
| 09:00 | Token issued for Lan, role `course-editor`, expires at 09:10 |
| 09:03 | Administrator removes Lan's course-editing role |
| 09:04 | Lan submits the token received at 09:00 again |

If the API only checks the signature, expiration, and role inside the token, it may still see the old role. Removing the role in the database does not alter the payload of an already-issued token.

The design team must decide how much of this lag is acceptable. Options to consider include short token lifetimes, checking current status/permissions for sensitive operations, or revocation mechanisms supported by the system. Each option affects performance, availability when the identity service is disrupted, and how quickly permission revocation takes effect.

`jti` can help identify a token to build tracking mechanisms. Simply adding `jti` to the payload does not automatically create a revocation list or replay protection; corresponding state storage and enforcement logic are needed.

For workload identities, the same issue occurs when service permissions are reduced or credentials are suspected compromised. Lifecycle must be considered for both credentials and existing tokens, rather than changing just one field in an application record.

## 10. Data Types and Missing Data Are Part of the Contract

The following two values are not equivalent in JSON:

```json
{"email_verified": true}
```

```json
{"email_verified": "true"}
```

The first field is a boolean; the second is a string. Likewise, `"roles": ["course-editor"]` differs from `"roles": "course-editor"`. Do not coerce types arbitrarily just to let authorization decisions pass.

For a claim affecting permissions, the contract should specify:

| Contract property | Example decision for Course API |
| --- | --- |
| Name and data type | Tenant claim is a string, role is a set of values per agreed schema |
| Requiredness | Tenant-scoped admin operations require a valid tenant |
| Authoritative source | Only use claims from an issuer accepted for that tenant |
| Semantics | `course-editor` permits editing within a specific scope, not system-wide |
| When missing or wrong type | Deny the corresponding privilege decision; do not default to admin |
| When schema changes | Controlled rollout between issuer and consumers |

A missing claim, a claim with `null`, and a claim with an empty list may represent different states. Handling must be defined; do not treat all three as implicit permission.

If only the display name is missing, the UI can use an appropriate fallback label. If mandatory information to identify a tenant is missing, the API should not take the tenant from an optional caller parameter and treat it as equivalent to verified evidence.

## 11. Minimizing Sensitive Data in Claims

Signed JWTs are not encrypted by default. With common JWS formats, anyone holding the token can usually read the payload. Long claim names, custom namespaces, or Base64url do not create content confidentiality.

Therefore, in the illustrative learning system:

- Course API does not need date of birth or home address just to check course-update permissions.
- Do not put passwords, API keys, or workload credentials into claims.
- Do not log full tokens in support logs. Log only audit info required by policy, such as action, outcome, and appropriately handled identifiers.
- Profile claims displayed on web pages still need safe rendering. A signed source does not mean every string inside is safe to insert directly as HTML.

Minimizing claims also helps prevent one token from serving too many purposes. The more unnecessary data an API receives, the harder the blast radius is to control if tokens or logs leak.

## 12. Applying It: Three Decisions for the Same User

Suppose Lan has signed in and needs to use three features of the learning portal:

| Feature | Evidence to inspect in the example design | What must not be inferred |
| --- | --- | --- |
| Display greeting | Verified login result and name claim if present | Having a display name does not mean having admin rights |
| Update course content | Valid access token for Course API, update scope, role/extent, and relationship to course | Web ID token does not replace API access permissions |
| Export sensitive report | Permissions on the class along with context, authentication freshness, and current status per policy | `email_verified` does not replace permissions or authentication requirements |

A rule for updating a course can be described as follows:

```text
Accept when:
  access token is verified per Course API profile
  AND access extent permits updating courses
  AND subject has permissions on the requested course
  AND resource tenant matches the permitted scope
  AND all current policy constraints are met
```

This is an illustrative application policy, not a standard algorithm provided automatically by JWT or OAuth. Claims are inputs to decisions. To decide accurately, the application must combine claim semantics, authoritative source, intended usage, timing, and the specific resource.
