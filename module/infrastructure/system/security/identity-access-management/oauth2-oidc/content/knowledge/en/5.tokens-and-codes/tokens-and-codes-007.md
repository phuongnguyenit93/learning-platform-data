# Audience, Scope, Issuer, Subject, and Expiration

In OAuth 2.0 and OpenID Connect (OIDC), tokens carry information enabling the recipient to determine **who issued the token, who the token is intended for, which subject it represents, what actions are permitted, and until when it remains valid**. The concepts of `issuer`, `subject`, `audience`, `scope`, and expiration often appear together, yet each addresses a different security question.

An application should accept a token only after verifying its issuing source and signature (if signed), checking the exact intended recipient, expiration, and required permissions. One cannot conclude a token is valid simply because it contains a desired `scope` claim or can be decoded successfully. The principles below apply to web servers, SPAs, native apps, APIs, and automated workloads; OAuth 2.0 focuses on authorization, while OIDC adds user identity authentication information.

## 1. Four Questions to Answer When Reading a Token

| Concept | Security Question | Common Claim or Field |
| --- | --- | --- |
| **Issuer** | Who issued the token? | `iss` |
| **Subject** | Which user or entity does the token represent? | `sub` |
| **Audience** | Which application or API was the token issued for? | `aud` |
| **Scope** | What types of operations does the token permit? | `scope` or provider-profile permission field |
| **Expiration** | During what time window is the token valid? | `exp`, often paired with `iat` and sometimes `nbf` |

These values complement one another. `iss` identifies the trusted source, `sub` identifies the subject within the issuer's domain, `aud` restricts who may accept the token, `scope` describes granted permissions, and `exp` bounds usage duration. The recipient must check all required conditions according to the token type and protocol in use.

## 2. Issuer (`iss`): Who Issued the Token?

The **Issuer** is the identity server or domain that issues tokens. In OIDC, the ID token's `iss` claim must match the issuer configured and trusted by the RP exactly. In OAuth systems issuing JWT access tokens, the Resource Server must also verify the issuer per the Authorization Server's token contract.

Example issuer:

```text
https://identity.example.com
```

When configuring an OP, an RP typically fetches metadata from a known issuer, confirms that the `issuer` field in the metadata matches the configured value exactly, and then uses published endpoints such as `authorization_endpoint`, `token_endpoint`, and `jwks_uri`. This establishes a chain of trust from initial configuration to the keys used for signature verification.

### 2.1. How to Verify the Issuer

- Compare `iss` against the trusted issuer according to exact protocol rules; do not arbitrarily strip trailing `/`, change casing, or normalize URLs in ways that make two distinct values equal.
- Bind JWKS keys, metadata, and caches to the exact issuer. Never use issuer A's keys to verify a token claiming to be issued by issuer B.
- If the application supports multiple issuers, maintain an explicit allowlist of issuers and per-issuer policies. Never automatically trust an issuer taken from user parameters or token contents.
- Fetch metadata and JWKS only over HTTPS from configured and verified endpoints. Never automatically fetch keys from arbitrary URLs inside a JWT header.

A valid signature only proves the token was signed with the corresponding key. If an application accepts keys from an untrusted issuer, forged tokens can still pass signature verification. Therefore, signature verification and `iss` verification are two necessary, interconnected steps.

## 3. Subject (`sub`): Who Does the Token Represent?

`sub` is the **subject** identifier within the issuer's domain. In an OIDC ID token, `sub` identifies the End-User authenticated by the OP. RPs typically use the `(iss, sub)` pair as a stable identifier key for the account linked to the OP.

Example:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-8f31a2"
}
```

The `sub` value does not have to be an email, username, phone number, or employee ID. It may be an internal identifier string carrying no business meaning for the RP. Having the same `sub` string from two different issuers does not mean the same person.

### 3.1. Why Pair `iss` with `sub`?

OIDC identifiers are scoped per issuer. For example:

| Issuer | Subject | Identity in Integration |
| --- | --- | --- |
| `https://id-a.example.com` | `u-1042` | Subject `u-1042` managed by issuer A |
| `https://id-b.example.net` | `u-1042` | Subject `u-1042` managed by issuer B |

The two rows have the same `sub` yet represent two distinct identities because their issuers differ. Using `sub` alone as a global key can lead to merging the wrong accounts.

### 3.2. Pairwise Subjects and Privacy

An OP may issue **pairwise subject identifiers**: the same user receives different `sub` values across different RPs or groups of RPs. This limits multiple applications from correlating the same user's activity using a shared identifier.

Therefore, an RP should not assume a user's `sub` will match across all applications or client configurations. If linking multiple accounts is needed, there must be an authenticated account-linking workflow with appropriate user consent, rather than automatically merging solely based on matching email or display name.

### 3.3. Subject in Access Tokens

Do not assume `sub` in every access token is always an end user. In delegated flows on behalf of a user, `sub` may represent the user or delegated subject. In Client Credentials, the token represents a client/workload, and the meaning of `sub` depends on the token profile and Authorization Server policy. The Resource Server must understand the system's token contract to distinguish user permissions from service permissions.

Claims such as `client_id`, `azp`, or provider-specific claims can provide additional context about the application that requested the token. Do not infer a user identity merely from the presence of `client_id`.

## 4. Audience (`aud`): Who Is the Token For?

**Audience** identifies the intended recipient for which the token was issued. The recipient must verify that the token is intended for itself before accepting it. This is a critical boundary preventing a token issued for one application or API from being used at another service.

In an OIDC ID token, `aud` must include the RP's `client_id`. In an access token, the audience typically identifies the Resource Server or API permitted to accept the token, per the profile and contract published by the Authorization Server.

Illustrative payload example:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-8f31a2",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "exp": 1796400000
}
```

The orders API must confirm that the audience matches its API identifier. An HR profile API should not accept the token merely because it has the `orders.read` scope or was signed by the same Authorization Server.

### 4.1. Audience Can Be Single or Multiple Values

In a JWT, `aud` can be a string or an array of strings. Recipients must apply the rules for their token type:

```json
{
  "aud": "https://api.example.com/orders"
}
```

Or:

```json
{
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ]
}
```

A Resource Server should accept a token only when its own identifier is present in the audience according to defined policy. Do not accept any token simply because `aud` exists or skip audience checks because the token was signed by a trusted OP.

For ID tokens with multiple audiences, the RP must apply the relevant OIDC rules, including checking `azp` (authorized party) when applicable. `azp` helps identify the client authorized as the token recipient; it does not replace checking `aud`.

### 4.2. Audience Differs from Scope

Audience answers **which service the token is sent to**; scope answers **what types of operations are permitted at that service**. The two conditions are independent:

- Token has the right audience but insufficient scope: the API received a token meant for it, but must deny over-privileged actions.
- Token has a scope named `orders.read` but an audience for another API: the orders API must still reject it because the token is not intended for it.
- Token has a trusted issuer and is unexpired, but has the wrong audience: the recipient must reject it.

This is why each API needs to define its own audience and check scopes/permissions for each endpoint or operation.

## 5. Scope: What Does the Token Permit?

**Scope** represents the range of permissions a client requests and the Authorization Server may grant. Clients typically send the `scope` parameter in authorization requests or token requests. The Authorization Server evaluates the request against client registration, user permissions, consent, and security policy, then grants a permission set equal to or narrower than originally requested.

Example client request:

```text
scope=openid profile email orders.read
```

Each value carries a distinct meaning:

- `openid` triggers an OIDC authentication request.
- `profile` requests OIDC-defined user profile claims.
- `email` requests email-related claims if available and permitted by the OP.
- `orders.read` is an example API-defined scope for reading orders.

Standard OIDC scopes such as `profile` and `email` describe groups of user claims that may be disclosed. API scopes such as `orders.read` or `payments.write` are conventions agreed upon between the API provider and Authorization Server. There is no universal meaning for all custom scopes; the Resource Server must rely on the system's contract.

### 5.1. Requested Scope vs. Granted Scope

Requesting a scope does not guarantee that permission will be granted. The Authorization Server may:

- Grant all requested scopes if the client and user satisfy policy.
- Grant a smaller set of scopes because the user consented partially or policy restricts permissions.
- Reject the request if the client is not registered for that scope or the permission is disallowed.
- Require user consent before granting permissions, depending on policy and application type.

When the token endpoint returns a `scope` field, the client should record the actual granted scope set. Under OAuth 2.0, if the granted scopes match what the client requested, the Authorization Server may omit the `scope` field from the token response; if the granted scopes differ, the response must state the actual granted scopes. When the client does not send `scope`, default issuance depends on Authorization Server policy. The Resource Server must still check actual permissions from the access token or defined authorization mechanism.

In a JWT access token, scopes are often represented as a space-delimited string claim, for example:

```json
{
  "scope": "orders.read orders.update"
}
```

Some systems use other claims such as `permissions`, `roles`, or custom permission structures. Representations cannot be assumed identical across providers. The Resource Server must determine the exact permission source and mapping according to the agreed token profile.

### 5.2. Scope Is Not Synonymous with Role

Scope typically describes permissions that a client is allowed to request or that a token is granted. Role typically describes a group of responsibilities or position of a subject in a system, such as `billing_operator` or `support_agent`. One role can map to multiple permissions; a scope may be granted via user consent or policy.

Example:

| Component | Example | Meaning |
| --- | --- | --- |
| Role | `order_manager` | Set of responsibilities assigned to an account in the business system. |
| Permission | `order:approve` | Specific action allowed by policy. |
| Scope | `orders.read` | OAuth permission granted to a client/token to read order resources under the API contract. |

An API may need to check both scopes and fine-grained business permissions. Having `orders.read` scope does not necessarily permit reading every order; the user may still be restricted by tenant, owner, status, or business rules.

### 5.3. Principle of Least-Privilege Scopes

- Request only the scopes needed for the feature being executed.
- Separate read and write permissions whenever possible, such as `orders.read` and `orders.update`.
- Do not request administrative scopes merely to avoid handling missing-permission cases.
- Use an appropriate audience to restrict the token to the exact API.
- Check scopes at the Resource Server on every protected operation; do not check only once at login.
- Review scopes and consent when the application changes functionality or no longer needs an old permission.

## 6. Token Lifetime: `exp`, `iat`, and `nbf`

Tokens need bounded lifetimes to limit the impact when stolen or leaked. Common time claims in JWTs include:

| Claim | Meaning | How to Verify |
| --- | --- | --- |
| `exp` | Expiration time, when the token expires. | Reject when current time is at or after the expiration time, subject to allowed clock skew rules. |
| `iat` | Issued at, when the token was issued. | Check value reasonableness, e.g., not too far in the future or outside policy bounds. |
| `nbf` | Not before, when the token begins to be valid. | Reject the token if the allowed start time has not yet been reached. |

NumericDate values in JWT represent time in seconds since the Unix epoch (UTC), not arbitrarily formatted date strings. For instance, `exp: 1796400000` is a numeric timestamp; recipients must use a JWT processor that understands this format accurately.

`iat` is not the expiration time. A recently issued token can still be expired if `exp` has passed or if the token was revoked via system mechanisms. Likewise, a token with `exp` in the future but `nbf` also in the future is not yet valid for use.

### 6.1. Clock Skew

Issuing and verifying machines may experience slight clock drift. Systems often configure a bounded tolerance (clock skew) to avoid falsely rejecting tokens due to minor time differences. The tolerance should be small, consistent, and monitored; it should not be overly extended because that increases how long tokens remain accepted past their intended cutoff.

For example, if an API allows a 30-second clock skew by policy, it can apply that tolerance when checking `exp` or `nbf`. Exact values should depend on infrastructure clock accuracy and security requirements, not a blind default across all systems.

### 6.2. Lifetimes of Access Tokens and Refresh Tokens

Access tokens usually have relatively short lifetimes because they are sent to Resource Servers to access resources. Refresh tokens may have longer lifecycles and are sent to the token endpoint to request new access tokens; they must not be sent to APIs in place of access tokens.

Longer lifetimes reduce login or refresh frequency, but increase the window during which an attacker can use a stolen token. Design must balance:

- Value and sensitivity of the protected data.
- Trust level of the device or client runtime environment.
- Token detection and revocation capabilities.
- User experience requirements and workload operating duration.
- Refresh token rotation, sender constraints, and user re-authentication when needed.

An unexpired access token should never be treated as the sole proof that access remains authorized. A user may be locked out, consent may be revoked, or business permissions may change. Systems need mechanisms to handle those changes according to risk requirements, such as short-lived access tokens, introspection, denylists, revocation events, or session state checks.

## 7. Distinguishing Claims in ID Tokens and Access Tokens

ID tokens and access tokens serve two different purposes, so claim semantics must be read in the right context.

| Attribute | ID token (OIDC) | Access token |
| --- | --- | --- |
| Primary recipient | OIDC RP/client | Resource Server/API |
| `iss` | OP issuing identity assertions | Authorization Server issuing access permissions |
| `sub` | End-User authenticated at the OP | Authorized subject; may be a user or workload depending on grant/profile |
| `aud` | Must include RP's `client_id` | Must identify API/resource server permitted to accept the token per contract |
| `scope` | Not a core claim for RP identity confirmation; may appear depending on context/optional claims | Often represents granted access permissions or permissions per token profile |
| `exp` | Limits how long RP accepts the authentication result | Limits how long Resource Server accepts access permissions |
| `nonce` | Binds token to RP authentication request when nonce was sent | Has no analogous OIDC login verification role |

Illustrative decoded ID token payload example (not a real token):

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-8f31a2",
  "aud": "employee-portal-client",
  "exp": 1796400000,
  "iat": 1796396400,
  "nonce": "n-0S6_WzA2Mj"
}
```

The RP verifies that `aud` contains `employee-portal-client`, `iss` matches the trusted OP, the signature is valid, the token is unexpired, and `nonce` matches the pending login transaction. Only then does the RP use `(iss, sub)` to link the identity and create a local session.

Illustrative access token payload example following a JWT access token profile (not every provider uses this exact structure):

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-8f31a2",
  "aud": "https://api.example.com/orders",
  "client_id": "employee-portal-client",
  "scope": "orders.read",
  "exp": 1796400000,
  "iat": 1796396400,
  "jti": "at-5e81c2"
}
```

The orders API checks the token against the agreed profile, verifying issuer, signature, API audience, expiration, and required scope for the operation. The API must still check permissions on the specific record, such as whether the user is allowed to view orders belonging to their tenant.

Note: JWT payloads are normally only Base64URL-encoded, not securely encrypted. Any party holding the token can read claims. Do not place passwords, secrets, sensitive data, or unnecessary details into a token merely because it is signed.

## 8. How Recipients Evaluate a Token

RPs and Resource Servers play different roles, so their verification checklists differ.

### 8.1. RP Verifying an ID Token

1. Only accept tokens from an OIDC transaction initiated by the RP; verify `state` at callback.
2. Verify the signature using public keys fetched from the trusted issuer's JWKS URI.
3. Confirm the algorithm is in the allowlist and the key matches the algorithm.
4. Compare `iss` exactly against the configured issuer.
5. Check that `aud` contains the RP's `client_id` and handle `azp` per OIDC rules when applicable.
6. Check `exp`, `iat`, `nonce`, and other authentication requirements such as `auth_time` if requested.
7. Use `(iss, sub)` to identify the subject; create a local session only after all required checks succeed.

### 8.2. Resource Server Verifying an Access Token

1. Determine the access token type and profile published by the Authorization Server: JWT or opaque.
2. For JWTs, verify signature and algorithm with keys belonging to the trusted issuer; for opaque tokens, use introspection or the defined verification mechanism.
3. Check `iss` and `aud` to ensure the token originates from a trusted source and is intended for the current API.
4. Check expiration (`exp`, and `nbf` if present), token status, and additional constraints.
5. Check scopes/permissions required for the invoked operation.
6. Enforce business authorization on specific resources, such as ownership, tenant, status, or relationships between objects.
7. Reject tokens missing required claims, failing verification, or lacking sufficient permissions; never relax checks when a verification endpoint encounters an error.

### 8.3. Access Decision Illustration

```mermaid
flowchart TD
    A[Receive access token] --> B{Valid token format/profile?}
    B -- No --> X[Reject]
    B -- Yes --> C{Valid issuer and signature/status?}
    C -- No --> X
    C -- Yes --> D{Audience matches current API?}
    D -- No --> X
    D -- Yes --> E{Token within lifetime?}
    E -- No --> X
    E -- Yes --> F{Sufficient scope/permission for action?}
    F -- No --> X
    F -- Yes --> G{Resource policy allows?}
    G -- No --> X
    G -- Yes --> H[Allow operation]
```

## 9. Practical Example: HR Portal and Orders API

An enterprise runs an HR portal using a centralized OP and two APIs: an employee profile API and an internal orders API. The HR portal logs users in via OIDC; when needing to call an API, the backend obtains an access token with the audience targeting the corresponding API.

- The ID token has `aud` set to `employee-portal-client`, because it is meant for the RP to confirm user login.
- The access token for calling the orders API has `aud` set to `https://api.example.com/orders` and scope `orders.read`.
- The access token for calling the profile API has its own audience and appropriate scope such as `employees.profile.read`.
- Both access tokens may share the same `iss` and `sub`, yet differ in audience and scope per resource.

If the HR portal sends the profile API's access token to the orders API, the orders API rejects it because the audience does not match. If a token targets the orders API but only has `orders.read`, update operations are still rejected. If the token has expired, the API rejects it even if audience and scope match. If an account is locked after token issuance, the system needs status-update or revocation mechanisms aligned with security requirements.

## 10. Common Mistakes

| Mistake | Why Dangerous | How to Fix |
| --- | --- | --- |
| Checking signature only while skipping `iss` | Tokens issued by another issuer can be accepted by mistake. | Compare issuer exactly and bind JWKS to the issuer. |
| Skipping `aud` check | Tokens intended for another app/API can be misused elsewhere. | Each RP/API validates its own audience. |
| Using `sub` alone as a global account key | Two issuers can issue the same subject string to two different people. | Use the `(iss, sub)` pair; maintain explicit account-linking workflows. |
| Assuming `sub` is always an end user | Workload tokens may represent a client/service. | Determine subject semantics from the grant and token profile. |
| Treating requested scope as granted scope | Clients may assume they hold unapproved permissions. | Check actual granted scopes in the response/token and at the Resource Server. |
| Treating scope as role or access to all records | Having read scope does not mean permission to read every resource. | Combine scopes with object-level business authorization. |
| Ignoring `exp` or allowing overly large clock skew | Stolen tokens can be used longer than intended. | Enforce lifetimes with small tolerances and synchronized clocks. |
| Using ID tokens to call APIs | APIs receive tokens with the wrong purpose and audience. | Use access tokens specifically intended for the Resource Server. |
| Trusting claims because JWT payload is readable | Base64URL does not protect integrity. | Verify signatures before trusting any claim. |

## 11. Design and Review Checklist

**Issuer and Subject**

- [ ] `iss` matches the configured, trusted issuer exactly.
- [ ] JWKS/metadata are fetched from the source matching the issuer; do not trust arbitrary key URLs inside tokens.
- [ ] `sub` is interpreted according to the exact issuer and grant; account identity uses `(iss, sub)` where appropriate.
- [ ] Do not use email or display name as an automatic linking key without a verification workflow.

**Audience and Permissions**

- [ ] RP verifies that the ID token has `aud` containing its `client_id`.
- [ ] Resource Server verifies that the access token has an audience intended for the API itself.
- [ ] Requested scopes are minimal, and actual granted scopes/permissions are checked.
- [ ] APIs combine scopes with resource-level authorization and business context.

**Lifetime and Token Type**

- [ ] Check `exp`, and `nbf` if present; check `iat` per policy.
- [ ] Clock skew is small, consistently configured, and monitored.
- [ ] Distinguish ID tokens, JWT access tokens, and opaque access tokens.
- [ ] Policies exist to handle tokens/sessions when accounts, consent, or business permissions change.

When inspecting a token, ask in order: **Who issued it? Whom does it represent? Which service is it for? What actions does it permit? Until when is it valid?** Only when every answer aligns with the current transaction and policy should the recipient proceed with handling the request.
