# `sub`: Subject and Uniqueness Scope Within the JWT Issuer Context

## 1. What Is `sub`?

In **Security - JSON Web Token (JWT)**, the standard claim **`sub` (subject)** indicates **the principal that is the subject of the JWT**. The subject may be a user, service account, client application, device, or another entity, depending on the token type and protocol in use.

For example, an identity system issues a token with the payload:

```json
{
  "iss": "https://identity.example.com/organizations/acme",
  "sub": "usr_8f42b6",
  "aud": "orders-api",
  "iat": 1893452400,
  "exp": 1893456000
}
```

In the context above:

- `iss` identifies the **issuer** of the JWT.
- `sub` identifies the **subject** referred to by the token according to the issuer's identifier scheme.
- `aud` identifies the **intended recipient** of the token.
- `iat` and `exp` indicate the issued-at and expiration timestamps, expressed as NumericDate (seconds since the Unix epoch).

In this example, `usr_8f42b6` is the identifier of a subject according to the convention of issuer `https://identity.example.com/organizations/acme`. That value **does not by itself prove** the subject is authorized to access `orders-api`; the system must still verify the token and check audience, timestamps, permissions, and other applicable conditions.

According to [RFC 7519, Section 4.1.2](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.2), `sub` is a *registered claim* that is **not mandatory in every JWT**. However, a profile such as OpenID Connect, JWT-formatted OAuth access tokens, or an application protocol may require `sub` and impose specific rules on its meaning.

## 2. Core Rule: Locally Unique Within the Issuer or Globally Unique

RFC 7519 states that the `sub` value **must either be scoped to be locally unique in the context of the issuer (`iss`) or be globally unique**. This yields two principled identification approaches:

| Identification approach | Example `sub` | Uniqueness scope |
| --- | --- | --- |
| Issuer-scoped local identifier | `usr_8f42b6` | The same issuer never assigns that value to two distinct subjects |
| Global identifier | `urn:example:subject:7b12f0` | Identifier defined by convention to be unique across a scope broader than one issuer |

**A `sub` value is not required to be unique across different issuers.** Two issuers can both issue `sub = "user-123"` for completely different subjects.

Consider two tokens:

```json
{
  "iss": "https://login.example.com/tenant/alpha",
  "sub": "user-123",
  "aud": "reporting-api"
}
```

```json
{
  "iss": "https://login.example.com/tenant/beta",
  "sub": "user-123",
  "aud": "reporting-api"
}
```

Even with the same `sub`, the two tokens have **different issuers**; the receiving system must not infer that `user-123` from `alpha` is the same as `user-123` from `beta`.

Therefore, when working with multiple issuers, **the (`iss`, `sub`) pair** is typically the natural subject key within the application's trust scope:

```text
("https://login.example.com/tenant/alpha", "user-123")
    !=
("https://login.example.com/tenant/beta",  "user-123")
```

Two distinct ideas must be kept separate:

1. **Uniqueness per the JWT spec:** the issuer must assign `sub` so that subjects are distinguishable within the scope it owns, or use a globally unique identifier.
2. **Stability over time:** RFC 7519 does not by itself guarantee that a `sub` value will exist forever, never change, or never be reassigned. Long-term guarantees depend on the issuer's conventions and the profile in use. Some profiles such as OpenID Connect impose stricter stability requirements.

When building a persistent identity system, explicitly agree with the issuer on allocation rules, non-reuse, and the lifecycle of `sub`, rather than inferring guarantees from the string format.

## 3. Data Type and Comparison Rules

According to [RFC 7519, Section 2](https://www.rfc-editor.org/rfc/rfc7519#section-2), `sub` must be a **string-typed** JSON value of the `StringOrURI` type. Comparison of `StringOrURI` values is case-sensitive and performs no automatic transformation or normalization.

Examples:

| Value A | Value B | Same string? |
| --- | --- | --- |
| `"user-123"` | `"user-123"` | Yes |
| `"user-123"` | `"User-123"` | No |
| `"00123"` | `"123"` | No |
| `"urn:example:user:42"` | `"urn:example:user:042"` | No |
| `"https://id.example.com/u/42"` | `"https://id.example.com/u/42/"` | No |

Notes:

- `sub` is **not a number** even if it contains only digits: `"123"` is a string, whereas `123` is a JSON number and is invalid for this claim's data type.
- Do not change letter casing, trim whitespace, strip leading zeros, alter delimiters, or normalize URIs to decide whether two `sub` values are the same.
- If a `StringOrURI` string contains a colon `:`, it must be a URI. However, **there is no requirement that every `sub` be a dereferenceable URL**. `"user-123"` is an example of a valid string identifier, while `"urn:example:user:42"` illustrates a URI-formatted identifier.
- When `sub` looks like a URL, do not automatically fetch that URL to verify identity, load a profile, or retrieve keys. The value is an **identifier**, not a trusted network instruction.
- When the system's profile requires `sub`, reject tokens where `sub` is absent or has the wrong type; if a non-empty identifier is required, specify and enforce that in policy as well.

Having internal identity-mapping rules in an application does not justify arbitrarily altering claim comparisons at the trust boundary. If multiple identifiers must be merged, manage that mapping separately under strict controls.

## 4. `sub` Is Not Synonymous with the Logged-In User

`sub` is the *subject* of the JWT. It **is not implicitly a username, email, phone number, login session ID, or the actor directly sending the HTTP request**.

| Scenario | Subject that may appear in `sub` | Additional considerations |
| --- | --- | --- |
| User authentication token | A user identifier within the issuer | Token type, audience, login context |
| Access token for an API | A user or another principal per the token profile | Scope, permissions, grant type, actor/delegation if present |
| Service-to-service token | A service account or client | Client bindings, audience, token purpose |
| Delegated/impersonation token | The represented subject per protocol rules | Who is acting, who is represented, delegation authority |

In some token-exchange or delegation protocols, the subject described by `sub` and the actor performing the action may differ. In those cases, rely on claims and rules such as `act`, `client_id`, or binding information defined by the profile. You cannot deduce "who is directly acting" from `sub` alone.

In an authorization system, `sub` is typically an **input for looking up the principal**, while the allow-or-deny decision must additionally rely on:

- Whether the token was issued by a trusted issuer.
- Whether the token is targeted at the current resource/API (`aud`).
- Whether the token is still valid and properly cryptographically protected.
- Whether the principal has permissions for the specific action and resource (scopes, roles, policies, and business rules).
- Whether proof of subject presence, device binding, or delegation is required.

For example, two tokens both having `sub = "user-123"` but differing in `aud`, lifetime, or access rights **cannot be used interchangeably**.

## 5. Verifying `sub` in the JWT Validation Chain

A JWT can be Base64URL-decoded to inspect its payload **without verifying the signature**. Thus, an attacker can craft a payload carrying `sub = "admin"` or the `sub` of a legitimate account.

Example forged payload:

```json
{
  "iss": "https://identity.example.com/organizations/acme",
  "sub": "system-admin",
  "aud": "orders-api",
  "exp": 1893456000
}
```

Being able to read this string does not mean the token was actually issued by that issuer or that subject `system-admin` has been authenticated. A system receiving a JWS as authentication/authorization evidence must verify:

1. **Allowed issuer:** identify a trusted issuer appropriate for the API, tenant, environment, and token purpose. Never establish a trust relationship from an unverified `iss`.
2. **Valid cryptographic protection:** verify the signature/MAC using keys bound to the trusted issuer and an allowlisted algorithm.
3. **Verified claims:** match `iss` exactly against the expected issuer; verify `sub` is a string and meets the presence/format requirements of the profile.
4. **Token purpose:** verify `aud`, timestamps (`exp`, `nbf` when applicable), token type, and other required bindings.
5. **Mapping and authorization:** look up the right principal within the issuer's scope, then apply permissions for the specific resource.

```mermaid
flowchart TD
    A[Receive JWT] --> B[Select trusted issuer configuration]
    B --> C{Issuer in allowlist?}
    C -- No --> X[Reject]
    C -- Yes --> D[Verify signature/MAC with allowed keys]
    D --> E{Verification succeeded?}
    E -- No --> X
    E -- Yes --> F[Check iss, aud, timestamps, and token type]
    F --> G{Policy satisfied?}
    G -- No --> X
    G -- Yes --> H[Validate sub and resolve identity within issuer scope]
    H --> I{Valid subject and authorized?}
    I -- No --> X
    I -- Yes --> J[Allow operation]
```

The diagram depicts the case of a signed token. For JWE, how issuer authenticity and trust relationships are established depends on the profile and protection mechanism used; decrypting the contents **does not by itself prove** who issued it. In all cases, never grant access based on an unverified `sub` outside its proper context.

### Language- and Platform-Agnostic Pseudocode

```text
TRUSTED_ISSUERS = {
    "https://identity.example.com/organizations/acme": {
        allowedAlgorithms: ["RS256"],
        trustedKeys: ACME_KEYS,
        audience: "orders-api"
    }
}

function resolvePrincipal(jwt):
    # Only use unverified data to look up fixed configuration.
    issuerHint = peekIssuerWithoutTrust(jwt)
    config = TRUSTED_ISSUERS.get(issuerHint)
    if config is null:
        reject("unknown issuer")

    claims = verifySignedJwt(
        jwt,
        keys = config.trustedKeys,
        allowedAlgorithms = config.allowedAlgorithms
    )
    if verificationFailed(claims):
        reject("invalid JWT protection")

    if claims.iss !== issuerHint:
        reject("issuer mismatch")
    if not audienceContains(claims.aud, config.audience):
        reject("incorrect audience")
    if not timeAndTokenTypePolicyMatches(claims):
        reject("invalid token context")

    if not isString(claims.sub) or claims.sub is empty:
        reject("missing/invalid subject for this API")

    # Resolve internal identity by verified issuer and subject.
    principal = accountDirectory.findByIssuerAndSubject(
        claims.iss,
        claims.sub
    )
    if principal is null:
        reject("unrecognized subject")
    return principal
```

This pseudocode illustrates the principle. The `!==` operator represents exact string comparison. Checking `aud` must support both a string and an array of strings per the JWT specification; time and token-type checks are the responsibility of the profile/application. All queries to the identity store must use parameterized mechanisms and appropriate data constraints.

## 6. Designing Identity Keys for Multi-Issuer Systems

An application may integrate with multiple issuers. To avoid identifier collisions, the internal schema can store:

| Field | Example | Role |
| --- | --- | --- |
| `issuer` | `https://login.example.com/tenant/alpha` | Identifier namespace |
| `subject` | `user-123` | Issuer-scoped identifier |
| `internal_principal_id` | `p-7c8d` | Internal key managed by the application |
| `state` | `active` | Subject state in the application |

A uniqueness constraint on **(`issuer`, `subject`)** accurately distinguishes subjects from each issuer. Storing only `sub` as a globally unique key risks accidentally merging two subjects with the same value from different issuers.

Example mapping:

```text
(issuer="https://login.example.com/tenant/alpha", sub="user-123")
    -> internal_principal_id = "p-7c8d"

(issuer="https://login.example.com/tenant/beta",  sub="user-123")
    -> internal_principal_id = "p-2a9e"
```

**Single-issuer case:** a verified `sub` may be sufficient for lookup within the system's fixed namespace. However, explicitly storing the issuer is usually advantageous when expanding integrations, isolating environments, or migrating identity providers.

**Multi-tenant single-issuer case:** do not implicitly derive the tenant by splitting the `sub` string or from URL paths if the token contract does not specify it. When the tenant is an identity boundary, the issuer must guarantee `sub` uniqueness across its scope, or the profile/application design needs an explicit, verified tenant binding. Never allow two distinct subjects within the same issuer to share the same `sub` without a rigorously defined disambiguation mechanism.

### Should Email or Username Be Used as `sub`?

An issuer may choose the structure of `sub` according to its own rules, but **emails and usernames are generally not ideal long-term identity keys** because they can be renamed, transferred in ownership, or recycled. A common design is for the issuer to issue a stable technical identifier that carries no direct personal information, such as `usr_8f42b6`.

This also reduces the risk of treating an email-like string as grounds to link two accounts. Two accounts at two different issuers sharing the same email address **does not prove they belong to the same subject or are authorized to be merged**.

### One Person Can Have Multiple `sub` Values

In certain profiles, the identifier for the same person may vary by receiving application or privacy policy. For instance, OpenID Connect supports *public subject identifiers* and *pairwise subject identifiers*. With pairwise identifiers, the same user receives different `sub` values for different relying-party groups.

Consequently, **having different `sub` values does not always prove two tokens belong to different individuals**. Account linking across applications or issuers must follow a separate, authorized, and verified process—never merge automatically by name, email, or guessing the `sub` format.

## 7. Uniqueness Does Not Mean Authorized Access

Suppose a reporting API receives a token:

```json
{
  "iss": "https://login.example.com/tenant/alpha",
  "sub": "user-123",
  "aud": "reports-api",
  "scope": "reports:read",
  "exp": 1893456000
}
```

After verifying the signature and mandatory claims, the API can use the (`iss`, `sub`) pair to look up the account. However:

- `sub` does not mean "allowed to read all reports."
- `scope` only conveys permission scope agreed between the issuer and the API; policy may additionally require per-report authorization.
- If a token intended for `reports-api` is sent to `billing-api`, `billing-api` must check `aud` and reject it per its own policy.
- If the internal account is disabled or its permissions are revoked, the API must enforce an appropriate status/revocation policy even if the JWT remains cryptographically valid and unexpired.

Identifying the subject is part of **authentication and identity resolution** within the token context, whereas deciding allowed operations belongs to **authorization**. Both must rely on trusted claims and the current context.

## 8. Common Mistakes with `sub`

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Using `sub` as a global key without storing `iss` in multi-issuer setups | Confusing two subjects from two issuers | Map by verified (`iss`, `sub`) |
| Only Base64URL-decoding the JWT and using `sub` | Attacker self-asserts the subject | Verify cryptographic protection and token policy |
| Assuming `sub = "admin"` implies administrative rights | Privilege escalation by inferring rights from an identifier | Authorize using verified policies and permission claims |
| Comparing `sub` after lowercasing or stripping leading zeros | Accidentally merging distinct identities | Compare exact original strings per `StringOrURI` rules |
| Using email/username as the key to join accounts across issuers | Improper account merging, privacy impact | Link identities through a verified workflow |
| Assuming `sub` can only be a human user | Misinterpreting service or delegation tokens | Check the profile, token type, and subject role |
| Assuming `sub` will never change or be reassigned | Broken links or account takeover across lifecycle changes | Agree on provisioning, non-reuse, and migration policies |
| Automatically fetching a URL found in `sub` | Accessing untrusted sources, potential SSRF | Treat `sub` strictly as identifier data |
| Skipping `aud` and token-type checks when resolving `sub` | Misusing a token from another app or purpose | Verify audience, token type, and context |
| Not binding the issuer to its verification key set | Token could be verified with keys not belonging to the expected issuer | Use keys and algorithms bound to the trusted issuer |

## 9. Recommended Test Cases

For an API that requires `sub` for identity mapping, include these cases:

| Test case | Expected result |
| --- | --- |
| Validly signed token, right `iss`, string `sub`, valid audience and timestamps | Resolves subject via (`iss`, `sub`) |
| Two tokens from two issuers with the same `sub` | Mapped to two separate subjects unless a verified link exists |
| Token with `sub` matching an admin account but invalid signature | Rejected prior to authorization |
| Token with valid signature but `aud` targeting a different API | Rejected |
| Token with `sub` as a JSON number, object, array, or `null` | Rejected per string type requirement |
| Token missing `sub` on an API requiring a subject | Rejected |
| Token with `sub` differing only by case or leading zeros | Treated as a distinct identifier, never merged |
| Token from an issuer not in the allowlist even if `sub` exists in the directory | Rejected |
| Valid token lacking permission for the target resource | Operation rejected |
| Account changes email while keeping a stable subject per issuer contract | Subject-based link continues working, independent of email |
| Same user appears under two different pairwise `sub` values | Identities not merged automatically without an authorized linking mechanism |
| Token with a URL-shaped `sub` pointing to the internal network | URL is never fetched to resolve the subject |

These scenarios simultaneously validate **identifier accuracy**, **uniqueness scoping**, and **token trust conditions**.

## 10. Practical Guidelines

1. **Understand `sub` accurately:** it indicates the subject the JWT refers to, and does not itself represent permissions, a login session, an email, or the direct actor.
2. **Respect the uniqueness scope:** the issuer must ensure `sub` is unique within its namespace or globally; when accepting multiple issuers, typically use (`iss`, `sub`) as the identity key.
3. **Verify before trusting:** use `sub` for identity and authorization decisions only after verifying cryptographic protection, issuer, audience, and profile conditions.
4. **Compare strictly:** `sub` is a case-sensitive `StringOrURI` string; do not normalize it into another identifier key.
5. **Separate identifier from internal mapping:** an identity directory may use its own internal key and account-linking workflows; never merge automatically based on email/username.
6. **Align on lifecycle:** verify the issuer's policies regarding stability, mutation, reassignment, and privacy of the subject; avoid storing unguaranteed assumptions.
7. **Follow the token profile:** detailed rules in OpenID Connect, OAuth JWT access tokens, or custom protocols may be stricter than base JWT.

### References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.2](https://www.rfc-editor.org/rfc/rfc7519): `StringOrURI` type, `sub` definition, and uniqueness requirement.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): practices for verifying issuer, audience, algorithms, keys, and preventing JWT confusion.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): rules for interpreting and verifying claims in the access token profile.
- [OpenID Connect Core 1.0 — Subject Identifier Types](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes): public and pairwise subject identifiers and user identity context.

**Conclusion:** `sub` designates the **subject** within the uniqueness scope of the **issuer**. To identify principals accurately and securely, bind the subject to a verified issuer, preserve strict string comparison rules, and enforce the full policy for the JWT type in use.
