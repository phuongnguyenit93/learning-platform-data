# Using the Issuer-Subject Pair for Account Linking

When a user signs in with OpenID Connect (OIDC), the OpenID Provider (OP) sends the client an ID Token containing claims that describe the authentication result. Two essential claims for identifying an external account are `iss` (issuer) and `sub` (subject). The client should use the **`(iss, sub)` value pair** as the stable identifier for the identity issued by the OP.

`sub` alone is not sufficient for global identification because two different issuers can issue the same subject value for two different people. Conversely, email, display name, or username can change, be reused, or fail to be unique. Using the issuer-subject pair allows an application to accurately link an OIDC identity to an internal account, even when users sign in through multiple providers.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, understanding the `iss` and `sub` pair is foundational for identity management, multi-provider login, and secure account linking across web, mobile, and services. The concepts apply generally to OAuth 2.0/OIDC and do not depend on Java, Spring, or any specific framework.

## 1. What Do Issuer and Subject Mean?

- **Issuer (`iss`)** identifies the OP that issued the ID Token. This value is the issuer identifier published in OIDC Discovery and must be matched exactly.
- **Subject (`sub`)** is the user identifier assigned by the issuer. According to OIDC Core, the subject must be a locally unique identifier within the issuer scope, must never be reassigned to another person, and must contain only ASCII characters with a maximum length of 255 characters.

For example, a verified ID Token may contain:

```json
{
  "iss": "https://identity.example.com",
  "sub": "00u8abc123xyz789",
  "aud": "web-client-42",
  "exp": 1796385600,
  "iat": 1796382000
}
```

In this example, `https://identity.example.com` is the issuer and `00u8abc123xyz789` is the subject assigned by that issuer to the user. The application identifies the external identity using both values:

```text
(iss, sub) = ("https://identity.example.com", "00u8abc123xyz789")
```

If another OP issues a token where `sub` also equals `00u8abc123xyz789`, it is still a different identity because the issuer differs. Therefore, do not store or look up `sub` as an independent global key.

### Exact Issuer Matching

`iss` is an identifier, not a domain name for the application to normalize on its own. The client must compare the value in the ID Token against the pre-configured and verified issuer. Do not strip a trailing `/`, change the scheme, change the host, or treat two similar-looking URLs as the same issuer.

For example, the following values are different issuer identifiers:

```text
https://identity.example.com
https://identity.example.com/
http://identity.example.com
https://login.example.com
```

The application may only accept issuers in its trusted configuration. Do not take `iss` from an unverified token to automatically fetch the discovery endpoint or JWKS; trust must be established before verifying the token.

## 2. Why Use the `(iss, sub)` Pair Instead of Email or Username?

Email and username are profile attributes, not durable OIDC identifier keys. They can change, be omitted, collide, or be reused after an account is closed. An email address can also appear across multiple issuers with different verification policies.

| Value | Suitable as an OIDC identifier key? | Reason |
| --- | --- | --- |
| `sub` | Only when combined with `iss` | Subject is unique within the issuer scope, not necessarily unique across issuers. |
| `(iss, sub)` | Yes | Identifies the subject within the issuing issuer's identifier namespace. |
| `email` | No | Can change, be missing, collide, or be reused. |
| `preferred_username` | No | A display/login name per OP policy; not guaranteed unique or immutable. |
| `name` | No | Profile data can change and multiple people can share the same name. |

Even the `email_verified: true` claim does not turn an email into a long-term identifier key. This claim indicates that the issuer verified the email according to its policy at the time of issuance; it does not guarantee that the email will not change, will not be reused, or that two issuers use the same verification method.

An application can use email for display, sending notifications, or helping users locate an account. However, account-linking decisions must be based on authentication evidence and a dedicated controlled process, not by automatically merging accounts just because two emails match.

## 3. Public Subject and Pairwise Subject

OIDC defines two common types of subject identifiers:

| Type | Characteristics | Impact on applications |
| --- | --- | --- |
| **Public subject** | The same subject is used across the issuer's clients within the published scope. | Clients can receive the same `sub` for the same user; sharing identifiers must comply with privacy policies. |
| **Pairwise subject** | The issuer generates different subjects per sector identifier. Clients in the same sector may share a subject, while clients in another sector receive a different value. | Reduces the ability for independent applications to link the same user's activity using subject alone. |

With a pairwise subject, the same person may receive:

```text
Client A: (iss = https://id.example.com, sub = p-7f2a...)
Client B: (iss = https://id.example.com, sub = p-91bc...)
```

Two subjects can differ even for the same user and the same issuer. This is intentional behavior aimed at reducing cross-application tracking. A client must not assume that `sub` will be identical across all clients.

The sector identifier is determined by OIDC rules, typically tied to the client's redirect URIs or a sector identifier URI supported by the OP. If multiple clients belong to the same sector per OP configuration, they may receive the same pairwise subject. Changing domains, redirect URIs, or sector configuration can affect how the OP computes the subject; impact must be assessed before deployment.

### Impact When Linking Multiple Clients

If an organization operates a web app and a mobile app under two separate OIDC clients, it should not assume by default that they receive the same `sub`. If the application needs the same internal account across both platforms, it needs a verified identity-linking flow or a suitable sector design supported by the OP. Do not infer that two subjects belong to the same person based solely on name, email, or login timestamp.

## 4. Model for Storing External Identities

Applications should separate internal accounts from OP-issued identities. An internal account has a system-managed ID; one account may link one or more external identities according to product policy.

Example logical data model:

| Field | Role |
| --- | --- |
| `local_user_id` | Internal ID, independent of login provider. |
| `issuer` | Exact verified `iss` value. |
| `subject` | Exact verified `sub` value. |
| `linked_at` | Timestamp when the identity was linked. |
| `last_authenticated_at` | Timestamp when this identity was last authenticated. |
| `status` | Link status, e.g., active or revoked. |

The system needs a unique constraint on the `(issuer, subject)` pair so that one external identity cannot be linked simultaneously to multiple internal accounts if policy forbids it. At the same time, `local_user_id` can appear in multiple records if a user explicitly links multiple OPs.

Example data:

```json
{
  "local_user_id": "usr_8f31",
  "issuer": "https://identity.example.com",
  "subject": "00u8abc123xyz789",
  "linked_at": "2026-12-04T09:30:00Z",
  "status": "active"
}
```

Do not store ID Tokens, access tokens, or refresh tokens in the identity-linking table as if they were identifiers. Tokens have their own lifecycle and purpose; the application only needs to store verified claims and the minimum required linking information. If tokens must be stored to call APIs, manage them in a secret store or separately protected storage.

## 5. Sign-In and Account Lookup Flow Using Issuer-Subject

When a user signs in via OIDC, the application must complete token verification before looking up or creating an internal account.

```mermaid
flowchart TD
    A[User selects trusted OP] --> B[Execute OIDC Authorization Code + PKCE]
    B --> C[Receive token response]
    C --> D[Verify ID Token signature and claims]
    D --> E{Valid iss and sub?}
    E -->|No| X[Reject sign-in]
    E -->|Yes| F[Look up external identity by iss + sub pair]
    F --> G{Already linked?}
    G -->|Yes| H[Load corresponding local_user_id]
    G -->|No| I[Apply account registration policy]
    I --> J[Create account or require linking flow]
    H --> K[Create application session]
    J --> K
```

Core steps:

1. Select the OP from configuration or the trusted issuer list; do not accept an arbitrary issuer from an unverified token.
2. Execute the OIDC Authorization Code Flow, typically combined with PKCE for public clients.
3. Verify the ID Token: signature, `iss`, `aud`, `exp`, `iat`, `nonce`, and relevant OIDC conditions.
4. Extract the `(iss, sub)` pair from the verified ID Token.
5. Look up the external identity record using both issuer and subject.
6. If an active link exists, load the corresponding internal account and create a session according to application policy.
7. If no link exists, apply the new-account registration policy or require an explicit account-linking flow.

In OIDC, if the client calls the UserInfo Endpoint, the `sub` claim in the UserInfo Response must match the `sub` of the verified ID Token. If they do not match, the client must not use those UserInfo claims to update the current session's profile.

## 6. Linking Two Accounts Securely

Account linking allows a user to sign in to the same internal account using multiple identities, such as a corporate OP and a personal OP. This is a sensitive operation because if an attacker links their identity to a victim's account, they can maintain access even after the victim changes their password at another provider.

A secure flow should require that the user is already signed in to the internal account and explicitly initiates the linking operation:

1. **Verify the current session:** require a valid active session; for high-risk operations, require re-authentication or step-up authentication.
2. **Communicate the intent:** inform the user that the new provider will be linked and can be used to sign in to the internal account.
3. **Create a dedicated OIDC transaction:** use a fresh state, nonce, and PKCE; bind the transaction to the exact local user and active session.
4. **Authenticate the new identity:** redirect the user to the second OP and complete the OIDC flow.
5. **Fully verify the ID Token:** check issuer, signature, audience, expiration, nonce, and required claims.
6. **Check for conflicts:** check whether `(iss, sub)` is already linked. If it belongs to another internal account, stop and require a controlled resolution process; do not automatically transfer the link.
7. **Confirm and record the link:** display the verified provider details, require final confirmation, and save the mapping atomically.
8. **Notify and audit:** notify the account owner through registered channels and record the timestamp, issuer, action, and outcome without storing secret tokens.

### Never Auto-Link Solely Because Emails Match

A critical mistake is looking up an internal account by the email in an ID Token and automatically attaching a new `(iss, sub)` to that account. Email can be unverified, reused, span multiple tenants, or be managed by two issuers under different policies.

Even when `email_verified` is `true`, the application still needs explicit linking proof. The safe approach is for the user to prove control over both the currently signed-in internal account and the new identity within the same flow, then confirm the link. Email should only be used for display or to assist in locating accounts per policy, never as the sole proof to merge accounts.

### Protecting the Linking Transaction

- Use a random, single-use state bound to the currently signed-in local user/session to prevent CSRF and account-linking injection.
- Use a nonce for OIDC and verify the nonce in the ID Token.
- Use PKCE for the Authorization Code Flow, especially with public clients.
- Do not allow `return_to`, `user_id`, or issuer parameters from the browser to determine the target account without server-side controls.
- Use a unique controlled write operation to prevent two concurrent requests from linking the same external identity to two local accounts.
- Require re-authentication before adding or removing critical sign-in methods.

## 7. Handling Conflicts and Edge Cases

| Scenario | Handling approach |
| --- | --- |
| `(iss, sub)` is already attached to the current account | Do not create a duplicate record; show that the identity is already linked. |
| `(iss, sub)` already belongs to another internal account | Reject direct linking; require the user to prove ownership of both accounts or use a controlled support workflow. |
| Emails match but no mapping exists | Do not auto-merge; require sign-in and explicit link confirmation. |
| `sub` matches but `iss` differs | Treat as two separate external identities. |
| Same person has different pairwise `sub` values across two clients | Do not infer automatically; use a verified linking flow or an OP-supported sector configuration. |
| Issuer changes URL | Treat as a trust/migration change; verify the OP and map identities through a controlled process. |
| UserInfo `sub` differs from ID Token `sub` | Reject the UserInfo Response for that session and log a verification error. |
| User wants to unlink | Re-authenticate the user, verify another sign-in method remains, and update the mapping status safely. |

If a local account has only one external identity as its sole sign-in method, unlinking it can lock the user out. Before allowing unlinking, the application should require setting up a recovery or alternative sign-in method, re-authenticate, and notify the user of the result.

## 8. Migrating Issuers or Changing Identity Providers

When an organization moves from an old OP to a new OP, both the issuer and the subject may change. Never assume `sub` at the new issuer will equal `sub` at the old issuer. Likewise, never automatically merge two accounts solely because emails match.

A migration process should:

- Verify and approve the new issuer before accepting tokens.
- Require users to sign in with both the old identity and the new identity, or use a migration process backed by reliable evidence from both providers.
- Create an explicit mapping from `(old_iss, old_sub)` to `(new_iss, new_sub)` after verifying control.
- Retain change history for auditing and investigation if disputes arise.
- Define when to stop accepting the old issuer, handle active sessions/tokens, and notify users.

An issuer identifier change is a trust configuration change, not a simple string replacement in the database. Distinguish between an OP changing its domain, changing its tenant, changing its subject format, and switching entirely to a new provider.

## 9. Example: A User Linking Two Login Providers

A user has an internal account `usr_8f31` in a task management application. Initially, they sign in using the company OP:

```text
Issuer:  https://login.company.example
Subject: emp-10482
Local:   usr_8f31
```

Later, the user wants to add a personal OP as a backup sign-in method. They sign in to `usr_8f31`, select "Link account", authenticate at the personal OP, and confirm. The new verified ID Token contains:

```text
Issuer:  https://accounts.personal.example
Subject: user-7c91a
Local:   usr_8f31
```

The system stores two separate external identities pointing to one local account:

| Issuer | Subject | Local user |
| --- | --- | --- |
| `https://login.company.example` | `emp-10482` | `usr_8f31` |
| `https://accounts.personal.example` | `user-7c91a` | `usr_8f31` |

When the user signs in next time, the application verifies the ID Token, extracts the exact issuer-subject pair, and looks up the mapping. If signing in via the company OP, the first mapping is used; if signing in via the personal OP, the second mapping is used. Email or display name may differ while still resolving to the same local account because mapping relies on verified identities.

## 10. Implementation Checklist

- [ ] Process `iss` and `sub` only after the ID Token has been verified.
- [ ] Use the `(iss, sub)` pair as the external identity key; never use `sub` alone, email, or username.
- [ ] Match `iss` exactly against the trusted configured issuer.
- [ ] Ensure the `(issuer, subject)` mapping has a unique constraint in the identity store.
- [ ] Understand the difference between public and pairwise subjects; never assume the same `sub` across clients.
- [ ] If calling UserInfo, verify UserInfo `sub` matches `sub` in the ID Token.
- [ ] Link accounts only when the user is authenticated into the target account and has verified the new identity.
- [ ] Never automatically merge accounts solely because emails match, even when `email_verified` is present.
- [ ] Use state, nonce, PKCE, and session verification for the linking transaction.
- [ ] Handle conflicts when an external identity already belongs to another local account.
- [ ] Record audit events and notify users when adding/unlinking; never write tokens to logs.
- [ ] Maintain safe unlink and issuer migration procedures to avoid locking users out of their accounts.

The `(iss, sub)` pair identifies an OIDC identity within the scope of an issuer. By storing this pair separately from the internal account, an application can support multiple login providers without relying on email or username. Linking should occur only after verifying both the target account session and the new identity, with conflict controls and full audit logging.
