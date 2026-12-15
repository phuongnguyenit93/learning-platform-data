# Token Subject

## 1. Which Question Does Subject Answer?

The **subject** is the entity that the statements in a token refer to. In JWTs, the claim commonly used to identify this entity is `sub`. A subject can be a user or an application identity, depending on the token type and issuance rules.

For example, an invoice management application calls an API on behalf of employee An. The token may have An's account as its subject, while the invoice management application is the client that requested the token. If an automated job calls the API using its own permissions, the subject may instead represent that application.

Under JWT, the `sub` value is a case-sensitive string; the identifier must be unique within the issuer's scope or globally unique. Generic JWT does not require every token to have `sub`; the usage profile must specify when this claim is required. [RFC 7519, Section 4.1.2](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.2)

In IAM, reading the subject is the step of identifying "which entity this token represents." That does not yet answer whether the entity is allowed to read an invoice, which tenant it belongs to, or whether it can perform administrative actions.

## 2. Reading Subject in an Example

Below is illustrative data from an access token under a hypothetical integration contract. It is not a complete token, carries no cryptographic proof, and cannot be used to access a system:

```json
{
  "iss": "https://identity.example.test",
  "sub": "person-7b32",
  "aud": "invoice-api",
  "client_id": "invoice-web",
  "scope": "invoices:read"
}
```

It can be interpreted as follows:

| Component | Role in example |
| --- | --- |
| `iss` | Issuer making the statements in the token |
| `sub` | Subject the token refers to: `person-7b32` |
| `aud` | API intended to receive the token: `invoice-api` |
| `client_id` | Client that requested the token: `invoice-web` |
| `scope` | Access scope represented in this integration |

Thus, subject is not the API's URL and is not necessarily the client ID. The fact that values sometimes coincide in a specific flow does not make them the same concept.

The token contract must clearly document claim names, data types, required fields, and the meaning of each field. One cannot see a JSON object with familiar field names and conclude it fully satisfies an access token standard.

## 3. Identifying via the Issuer and Subject Pair

Suppose an API accepts two independent identity providers:

| Issuer | Subject | Actual identity in example |
| --- | --- | --- |
| `https://idp-a.example.test` | `42` | An's account at IdP A |
| `https://idp-b.example.test` | `42` | Bình's account at IdP B |

If the API looks up users solely by `sub = "42"`, the two identities can be merged into one. Such a mapping bug can lead to reading data, exercising roles, or taking over another person's account even though both tokens carry valid signatures from their respective issuers.

Designs typically use an external identity key like this:

```text
ExternalIdentityKey = (validatedIssuer, validatedSubject)
```

The word "validated" matters: issuer and subject must come from a token verified against trusted configuration. A caller can write any issuer string in JSON; matching a URL does not prove the URL's owner issued the token.

A database mapping model might include:

| Field | Role |
| --- | --- |
| `issuer` | Issuer identifier configured as trusted |
| `subject` | Exact subject value per the issuer's rules |
| `local_principal_id` | Internal ID used by the application for the user or workload |
| `link_status` | Whether the link is active or disabled |

There should be a unique constraint on `(issuer, subject)` and account linking should go through a controlled process. Do not concatenate two strings with an arbitrary delimiter while ignoring delimiter ambiguity; a composite database key or structured type expresses the relationship more safely.

When an issuer also defines namespace or identity-type rules, the internal model must represent them consistently. Do not use an unverified tenant value to "fix" identifier collisions.

## 4. User Subjects and Workload Subjects

Do not assume every `sub` can be looked up in the employees table.

In the JWT Access Token Profile for OAuth 2.0, for flows involving a resource owner, subject typically corresponds to the resource owner; for flows such as client credentials with no resource owner involved, subject typically corresponds to an application identifier determined by the authorization server. This is profile semantics, not an inference from string shape. [RFC 9068, Section 2.2](https://www.rfc-editor.org/rfc/rfc9068.html#section-2.2)

Two illustrative scenarios:

```text
Employee using a web app:
  subject maps to a human user
  client maps to the web application

Sync job running with its own permissions:
  subject maps to an application identity
  client maps to the application requesting the token
```

The authorization system needs to know the principal type from trustworthy data. For example, a rule "only employees may self-approve their own records" must not accidentally apply to a workload just because the workload also has a `sub` string.

The authorization server must manage subject namespaces so an application cannot pick a client ID matching a privileged user's subject and inherit that user's permissions. RFC 9068 also notes this confusion risk when using client ID as the subject for client credentials. [RFC 9068, Section 5](https://www.rfc-editor.org/rfc/rfc9068.html#section-5)

On the API side, do not identify principal types purely by prefixes like `person-` or `service-` unless the integration contract guarantees and enforces that rule. A string looking like a username is not proof that a user signed in or completed MFA.

## 5. Distinguishing Subject from Similar Identifiers

| Field | Question to answer |
| --- | --- |
| Subject, typically `sub` | Which entity is the token about? |
| Issuer, typically `iss` | Who issued and stands behind the statements? |
| Audience, typically `aud` | Which recipient is the token intended for? |
| `client_id` in applicable profiles | Which client requested the token? |
| `azp` in OpenID Connect | Party identified as authorized party per OIDC semantics |
| Actor in delegation models | Who is acting on behalf of the subject? |
| Token ID, typically `jti` | Which specific token is this? |
| Email or display name | What profile information is being provided? |

One user can receive many different tokens over time. Thus, token ID is unsuitable as a long-term account ID. Similarly, display names can collide and emails can change; do not assume those values have the stability of a contract-guaranteed subject identifier.

In token exchange, the `act` claim can represent an authorized acting party. The top-level `sub` still refers to the token's subject, while information inside `act` identifies the actor. Never swap these two roles when making access decisions or writing audit records. [RFC 8693, Section 4.1](https://www.rfc-editor.org/rfc/rfc8693.html#section-4.1)

Example of logical information in a system-supported delegation flow:

```json
{
  "iss": "https://identity.example.test",
  "sub": "person-7b32",
  "aud": "invoice-api",
  "act": {
    "sub": "support-operator-18"
  }
}
```

This example expresses that the subject is `person-7b32` and the current actor is `support-operator-18`. It does not by itself authorize support operators to act on anyone's behalf. Both issuing the delegation token and accepting the operation at the API must be permitted by policy.

## 6. When Can a Subject Be Trusted?

A `sub` string read from a payload cannot yet become the request's identity. Handling must depend on the chosen token type and profile:

```text
Receive credential
  -> determine token type accepted by API
  -> validate using library and trusted configuration
  -> check issuer, audience, time, and applicable constraints
  -> verify subject matches schema and profile requirements
  -> map external identity to internal principal
  -> check status and permissions for the resource
```

For signature-protected JWTs, verify integrity, allowed algorithms, and keys belonging to the right issuer per trusted configuration. Do not let the token specify an arbitrary issuer or key location and blindly trust it. For opaque tokens, subject info must come from the system's trusted verification mechanism rather than trying to decode the string.

If the API requires a subject, define clearly how to handle missing `sub`, `null`, numeric types, or strings violating the contract. Never silently fall back to `email`, `username`, or a default subject to continue access.

Preserve the identifier's comparison rules. For instance, JWT specifies `sub` as a case-sensitive string; lowercasing everything can merge two subjects into one. Also do not coerce `"00042"` into the number `42` just for query convenience.

The API must verify the right token type before using the subject. An ID token intended for client sign-in does not automatically become a valid API access token just because it has a `sub` the API recognizes.

## 7. From Subject to Object-Level Access Control

Suppose after verifying the token, the API maps:

```text
(issuer, subject) -> local principal P100
```

An invoice in the database has owner `P200`. If the request is:

```http
GET /invoices/invoice-819 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
```

The API must check whether `P100` is authorized to view `P200`'s invoice. A valid signature and an existing subject only establish identity, not object ownership.

An illustrative policy can be expressed as:

```text
Allow reading invoice if:
  credential is valid for invoice-api
  AND principal is active
  AND token has required read scope
  AND principal is allowed to access the invoice's tenant
  AND (principal is owner OR has explicitly granted delegated-view permission)
```

In this policy, subject is an input used to look up the principal. Scope, account status, tenant, and relationship to the object still require separate evaluation. Roles or attributes must also come from authoritative sources, not be inferred from identifier contents.

Do not take a `userId` parameter in the URL as the request's subject. The caller can alter the URL, whereas the verified identity must be established by the security layer. If the API supports acting on behalf of others, that is a separate permission that must be checked and audited.

## 8. Subject in OpenID Connect and Privacy

For OpenID Connect ID tokens, `sub` is required and identifies the user within the issuer's scope; it must not be reassigned to another user. OIDC defines public and pairwise subject types. With pairwise, identifiers are computed per sector, so the same user can have different subjects across sectors; clients sharing a sector may receive the same corresponding identifier. [OpenID Connect Core, Sections 2 and 8](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes)

For example, the same user signing into a learning app and a retail app may appear with two different pairwise subjects. This design limits the ability of parties to correlate activity solely via a shared ID.

Therefore, do not assume every app in an organization can join accounts simply by comparing `sub`. Also do not automatically merge different subjects merely because they share an email. Account linking requires an ownership verification process and authoritative data sources.

Public subjects do not mean data should be made public on the Internet. Pairwise subjects also do not guarantee all data in the token is anonymous: email, phone number, tenant, or access logs can still help identify the user.

Do not assume the subject in an access token always equals the subject in an ID token. Token types have different recipients and profiles; rely only on relationships guaranteed by the issuer and documented in the integration contract.

## 9. Subject in the Identity Lifecycle

When a user changes their name or email, account links should not break merely because the application chose mutable profile info as a primary key. A stable subject identifier decouples changeable profile details from the identity relationship managed by the application.

However, a stable subject does not mean the account is always allowed access. If the internal principal is disabled, provisioning and request validation must enforce the corresponding policy. Simply seeing that `(issuer, subject)` previously existed in the database is not enough to restore old permissions.

When migrating IdPs or changing issuers, a mapping plan backed by evidence is required. The same subject string under a new issuer is not automatically the same account. Conversely, if pairwise logic or sector configuration changes so subjects differ, do not blindly create duplicate accounts while bypassing the designed migration process.

Linking a new external identity to a privileged account is a sensitive operation. Verify that the requester is authorized to perform the link and retain an audit trail of who created, modified, or removed the mapping.

## 10. Audit and Test Scenarios

Audit logs should distinguish internal principal, issuer, subject, client, and actor when present. This helps answer "whose permissions were used" and "who performed the action" without logging entire tokens.

Subjects can be indirect identifying data. Log only necessary fields, restrict log access and retention; do not treat an opaque-looking string as non-sensitive data. For unverified tokens, do not record the self-declared subject as a successfully authenticated identity.

The following scenarios help verify the design:

| Scenario | Expected outcome |
| --- | --- |
| Two trusted issuers have the same `sub` string | Map to two independent external identities |
| JWT contains a known subject but invalid signature | Do not establish a principal from that subject |
| Token intended for a different audience | Do not use subject to bypass recipient validation |
| Missing or wrong-typed `sub` when required by profile | Reject; do not silently fall back to email |
| Subjects differing only by case or leading zeros | Compare per contract; do not normalize into ambiguity |
| Workload presents a valid token | Apply the appropriate machine-identity policy |
| Subject belongs to a different user than invoice owner | Check object-level permissions before returning data |
| Two pairwise subjects share the same email | Do not automatically merge accounts |
| Token has a delegated actor | Distinguish actor from subject in authorization and audit |
| Principal has been disabled | Enforce designed status and revocation policies |

Understanding token subject connects token data to the application's identity model. Identifier keys must be scoped by issuer, principals must be mapped from verified evidence, and access decisions must combine status, permissions, and the specific resource.
