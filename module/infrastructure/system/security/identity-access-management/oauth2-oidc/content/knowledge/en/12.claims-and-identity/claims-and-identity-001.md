# Sub Is the Subject Identifier Within the Issuer Scope

In OpenID Connect (OIDC), the `sub` (subject) claim is the identifier of the subject authenticated by the OpenID Provider (OP). This value is unique only within the scope of the issuer that issued it. Therefore, an application should not use `sub` alone as a global identifier key; a user's external identity must be identified by the **`iss` + `sub`** pair.

For example, two identity providers may both issue `sub: "user-123"` for two different people. Even the same user may receive different `sub` values from two issuers. The issuer and subject pair allows the application to distinguish those identities accurately while avoiding confusion when integrating multiple OPs, multiple tenants, or multiple login systems.

OIDC adds an authentication layer on top of OAuth 2.0. In an ID token, `iss` indicates which OP issued the authentication evidence, while `sub` identifies the subject within that OP's scope. This pair is the foundation for a client to map an external identity to an internal account. It does not by itself prove that the user has permission to access a specific resource; permissions must still be determined using access tokens, scopes, and the application/API authorization policy.

## 1. What Is `sub` and What Are Its Properties?

`sub` is a standard claim in an OIDC ID token. It is a subject identifier assigned and managed by the issuer. According to OIDC Core, the `sub` value must be a non-empty string, locally unique within the issuer scope, and never reassigned to another subject. This value has a length limit specified by the standard and uses ASCII characters.

Key properties:

- **Unique within the issuer:** the same issuer must not use the same `sub` to identify two different subjects.
- **Never reused:** when an account is deleted, the issuer must not reassign that `sub` to another person.
- **Stable:** `sub` is designed as an identifier, not a display name or profile attribute that can change frequently.
- **Opaque:** clients should treat the value as a string without internal structure. Do not parse `sub` to infer an email, username, account type, or tenant.
- **Scoped:** the same `sub` string across two different issuers does not represent the same identity.

Abbreviated ID token example:

```json
{
  "iss": "https://id.example.com",
  "sub": "00u7x9abc123XYZ",
  "aud": "orders-web-client",
  "iat": 1796396400,
  "exp": 1796400000
}
```

In this example, `00u7x9abc123XYZ` is the subject assigned by the issuer `https://id.example.com`. The client stores and compares this exact string together with the issuer. Do not lowercase, trim, decode, or normalize the string using custom rules, as doing so may alter the identifier.

## 2. Why Must You Use the `iss` + `sub` Pair?

The `iss` claim identifies the token-issuing source; the `sub` claim identifies the subject within that source's identifier namespace. The two claims complement each other:

| `iss` | `sub` | Interpretation |
|---|---|---|
| `https://id-a.example.com` | `user-123` | An identity managed by issuer A. |
| `https://id-b.example.com` | `user-123` | A different identity managed by issuer B, even though the sub string is the same. |
| `https://id-a.example.com` | `user-456` | Another subject within the same issuer A. |

If an application stores only `sub`, two identities from different issuers can collide. Attackers or integration bugs can exploit this mis-mapping to cause the application to access the wrong internal account. Using the `(iss, sub)` pair as the external identity key avoids that ambiguity.

Before using this pair, the client must still verify the ID token: the signature must be valid using a trusted issuer's key; `iss` must match the configured issuer exactly; `aud` must contain the client ID; `exp` must still be valid; and `nonce` must match if a nonce was sent in the request. Never take `iss` from an unverified token and automatically trust that issuer or fetch keys from an address supplied by the token.

### Identity Mapping Example

An application can store the link between an internal account and an OIDC identity as follows:

```text
external_identity
-----------------
internal_user_id
issuer
subject
created_at
last_authenticated_at

UNIQUE(issuer, subject)
```

When a user signs in:

1. The client verifies the ID token against the trusted issuer.
2. Reads `iss` and `sub` from the verified token.
3. Searches for a record where both `issuer` and `subject` match exactly.
4. If found, maps to the corresponding internal account according to policy.
5. If not found, applies the designed registration or account-linking flow; do not automatically merge with an account solely because the email matches.

The unique constraint in the database should reflect the `(issuer, subject)` pair, not `subject` alone. Column naming or storage types may differ, but comparisons must preserve the original semantics and raw values.

## 3. Public and Pairwise Subject Identifiers

OIDC supports two common types of subject identifiers: **public** and **pairwise**. The main difference is the degree to which the same user's activity can be linked across multiple clients.

### Public Subject Identifier

With a public subject identifier, the same user typically receives the same `sub` value across clients of the same issuer. This is convenient when multiple applications need to recognize the same account, but it also allows clients to compare `sub` values to recognize that a user appears across multiple applications.

Example:

| Client | Issuer | Subject |
|---|---|---|
| `mail-web` | `https://id.example.com` | `user-2481` |
| `calendar-web` | `https://id.example.com` | `user-2481` |

The two clients can tell that both sessions belong to the same subject. This can be useful for integrated experiences, but it creates the ability to correlate users across services.

### Pairwise Subject Identifier

With a pairwise subject identifier, the OP issues different `sub` values for the same user across different sectors/clients. Clients cannot rely on `sub` alone to link users across sectors.

Example:

| Sector/client | Issuer | Subject |
|---|---|---|
| `mail.example.com` | `https://id.example.com` | `p-8f2a...` |
| `calendar.example.net` | `https://id.example.com` | `p-19bd...` |

The illustrative values differ, yet they can still represent the same account on the OP side. Clients should not try to infer a relationship between the two values.

The sector identifier is determined according to OIDC rules. The OP may use the registered `sector_identifier_uri`; otherwise, the sector is typically derived from the hostname in the client's redirect URI. Clients in the same sector may receive the same pairwise subject for a user, whereas clients in a different sector receive a different value. The exact calculation and management are performed by the OP per the specification; the client simply uses the `sub` value it receives.

### Which Subject Type to Choose?

| Need | Public subject | Pairwise subject |
|---|---|---|
| Multiple clients need to recognize the same subject directly | Convenient | Requires a dedicated linking mechanism supported by the OP or consented by the user. |
| Reduce the ability for clients to correlate the same user | More limited | Better across sectors. |
| Cross-application login integration | Simpler if policy allows | Requires controlled identity-sharing design. |
| Privacy across relying parties | May increase cross-tracking capability | Reduces linkability by subject. |

There is no single choice suitable for every system. The OP and system owners need to balance account-linking needs, privacy, and the data-sharing model. A client must not assume `sub` will be identical between two clients without knowing which subject type the OP uses and whether both clients belong to the same sector.

## 4. `sub` in ID Token and UserInfo

OIDC requires the ID token to contain the `sub` claim. The UserInfo endpoint also returns `sub` to identify the subject to which the profile claims in the response belong. If a client has received an ID token and then calls UserInfo, the client must verify that `sub` in the UserInfo response matches `sub` in the ID token.

Example:

```json
// Verified ID token
{
  "iss": "https://id.example.com",
  "sub": "00u7x9abc123XYZ",
  "aud": "orders-web-client"
}
```

```json
// UserInfo response
{
  "sub": "00u7x9abc123XYZ",
  "name": "Nguyen An",
  "email": "an@example.com"
}
```

If `sub` in UserInfo does not match, the client must reject using the response as data for the current session. Do not merge profile claims into an account solely because the email or display name matches.

UserInfo is called using an access token; an ID token is not a bearer credential for calling this endpoint. An access token may be an opaque token or a JWT and has its own rules. If an access token contains `sub`, the meaning and scope of that claim depend on the token profile and authorization server. Do not assume that `sub` in an arbitrary access token can replace the ID token's `sub` for signing a user in.

## 5. `sub` Is Not an Email, Username, or Access Permission

Profile attributes change frequently or can be duplicated. An `email` can change, `preferred_username` can be re-chosen by the user, display names can be identical, and phone numbers can be reassigned to someone else. They are useful for display or contact, but should not serve as a stable account identifier key.

| Claim/attribute | Common purpose | Should it be used as an external identifier key? |
|---|---|---|
| `sub` | Subject identifier within the issuer. | Yes, combined with `iss`. |
| `iss` | Identifier of the issuer that issued the token. | Must be combined with `sub`. |
| `email` | User's email address. | No. Can change or be duplicated. |
| `email_verified` | Indicates that the OP verified the email according to its policy. | No. This is an email verification status, not a stable ID. |
| `preferred_username` | Preferred login/display username. | No. Can change and is not necessarily globally unique. |
| `name` | Display name. | No. Not guaranteed to be unique or stable. |
| `groups`, `roles` | Group/role information if issued by the OP. | No. This is authorization or organizational data and can change. |

`sub` also does not by itself prove that a user is active, has granted consent for all permissions, or has permission to access an API. It only identifies the subject within the context of a verified issuer and token. The application still needs to check internal account status, scopes, audience, and business permissions.

## 6. Linking Multiple Identities to One Internal Account

A person may sign in using multiple OPs, such as a corporate account and a personal account. In that case, the application can link multiple `(iss, sub)` pairs to one internal account. Linking must be a controlled action, not an automatic inference from matching emails.

A secure linking flow may include:

1. The user is signed in to the existing internal account with a verified, sufficiently trusted session.
2. The user explicitly chooses to add an identity provider.
3. The application executes a new OIDC Authorization Code Flow using appropriate `state`, `nonce`, and PKCE.
4. The application verifies the ID token from the new issuer, including signature, issuer, audience, expiration, and nonce.
5. The application checks that the `(iss, sub)` pair is not already linked to another internal account.
6. Requires additional confirmation or re-authentication if policy demands, then records the link on the current account.
7. Logs an audit event so users and administrators can view, remove, or investigate links.

Do not automatically merge accounts simply because two ID tokens share the same `email`. An email may be unverified, may change, may be reassigned, or may be managed by multiple issuers under different policies. Even when `email_verified: true`, merging still requires a clear policy and proof of control over both accounts.

When removing a link, the application must ensure the user still has another valid sign-in method or an account recovery flow. Unlinking an internal identity does not necessarily revoke sessions or tokens at the OP; those are separate lifecycle operations.

## 7. Issuer Changes, Identity Migration, and Account Lifecycle

Because `sub` is stable only within the scope of an issuer, changing the issuer can change the external identifier even when the underlying user data is migrated. For example, an organization changes its OP domain, migrates from a legacy environment to a new identity system, or merges two tenants. In such cases, the application should not assume the old `sub` and new `sub` can be compared directly.

A migration plan should determine:

- Whether the old issuer and new issuer are two different trust domains.
- Whether there is a user-mapping mechanism verified by the OP or organizational governance.
- Whether users need to authenticate both accounts or administrators need to approve.
- Whether the old `(iss, sub)` pair is retained for history or disabled after migration.
- How existing sessions, tokens, and account links are handled.

Do not reuse an `(iss, sub)` pair for another subject in the application system. If an internal account is deleted and recreated, do not automatically re-attach the old identity based solely on email or username. Link history and audit logs must be clear enough to prevent a new account from inheriting the previous user's permissions or data.

## 8. Privacy and Identity Data Protection

A subject identifier is identifying data. A public subject can allow clients to link a user's activity; a pairwise subject helps reduce correlation across sectors. However, pairwise does not guarantee complete anonymity: profile data, network addresses, cookies, or other attributes can still enable user linking.

Applications should:

- Store only the `(iss, sub)` pair and claims truly needed for functionality.
- Never write full ID tokens or sensitive claims into logs, telemetry, URLs, or error reports.
- Restrict read permissions on the identity mapping table and protect data according to retention policies.
- Not share subject identifiers with third parties without a legitimate purpose and basis.
- Limit scopes and claims requested from the OP according to the principle of least privilege.
- Provide a way to view and manage linked identities when supported by the product.
- Keep audit logs for adding, modifying, or removing identity links.

Pairwise subjects are a correlation-reduction measure at the identity layer; they do not replace consent, data minimization, access control, or an overall privacy policy.

## 9. Common Pitfalls and Checklist

Pitfalls to avoid:

- Using `sub` alone as a global key, leading to collisions across issuers.
- Using email or username instead of `sub`, causing profile changes to break account links.
- Assuming `sub` is identical across all clients or all tenants of an OP.
- Normalizing letter case yourself or parsing the internal structure of `sub`.
- Using `sub` from an unverified ID token or an issuer not on the trusted list.
- Merging UserInfo into a session without comparing `sub` against the ID token.
- Automatically merging accounts solely because emails match, even when the email is marked verified.
- Treating `sub` as access permission or proof that an account is still active.
- Sharing public subjects across clients without assessing privacy correlation risks.

Before taking an OIDC integration to production, confirm:

1. The ID token is fully verified before using `iss` and `sub`.
2. The application uses the `(iss, sub)` pair as the external identifier and enforces a unique constraint on this pair.
3. The `sub` value is stored and compared verbatim, without normalization or structural inference.
4. The UserInfo response has a `sub` matching the ID token before using profile claims.
5. Public vs. pairwise subjects are properly understood and aligned with integration/privacy requirements.
6. The identity-linking flow requires proof of account control and prevents one identity from being attached to multiple accounts without authorization.
7. Issuer changes or system migrations have an approved mapping process rather than relying solely on email.
8. `sub`, ID tokens, and profile data are protected in storage, logs, and analytics systems.
9. API access permissions are checked separately using access tokens and resource server policies, not inferred from `sub`.

`sub` identifies a subject within an issuer's namespace. When an application verifies tokens and uses the `(iss, sub)` pair for identity mapping, it can integrate multiple OIDC providers without confusing accounts. Public and pairwise subjects allow balancing cross-application linking and privacy; all account-linking, authorization, and session-management decisions still require dedicated processes.
