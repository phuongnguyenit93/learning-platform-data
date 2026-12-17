# Requesting Claims and Authentication Properties

## Lesson Objectives

After this lesson, learners will be able to distinguish scopes from claims in OpenID Connect (OIDC), request specific claims using the `claims` parameter, decide whether claims should be returned in the ID token or UserInfo, and request authentication levels or freshness using `acr_values`, `max_age`, and related parameters. Learners will also know how to verify `auth_time`, `acr`, and `amr`, and handle cases safely when an OpenID Provider does not fulfill the request.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 used for authorization from OIDC used for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content operates at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## Scopes, Claims, and Authentication Properties

In OIDC, a **claim** is a piece of information asserted about a user or an authentication event. For example, `name` is the display name, `email` is the email address, `email_verified` indicates email verification status, `auth_time` indicates when the user was authenticated, and `acr` describes the authentication context.

A **scope** is a group of permissions or claims requested by the client. Standard scopes like `profile` and `email` request common claim sets. When a client needs to specify exactly which claims should appear and how important each claim is, OIDC provides the `claims` parameter in the authorization request.

| Concept | Question Answered | Example |
|---|---|---|
| Scope | Which group of permissions or claims does the client want to request? | `openid profile email` |
| Claim | What specific piece of information is asserted? | `name`, `email_verified`, `auth_time`, `acr` |
| Claims request | Which specific claims does the client want, where, and with what necessity? | Request `email_verified` in UserInfo and `auth_time` in the ID token. |
| Authentication context | Under what conditions or assurance level was the user authenticated? | `acr` identifies an authentication class/context defined by the provider. |

The `openid` scope triggers an OIDC authentication request. It does not mean the client automatically receives all profile information. The `profile` and `email` scopes request standard claim groups, yet the provider returns only claims that are available and permitted to be shared. A claims request lets the client express finer-grained needs; it still grants no right to override policy, consent, or provider capabilities.

## The `claims` Parameter in Authorization Requests

OIDC defines the `claims` parameter for clients to request specific claims. Its value is a JSON object, typically with two sections:

- `userinfo`: claims the client wants to retrieve from the UserInfo endpoint.
- `id_token`: claims the client wants to receive directly inside the ID token.

The following JSON example is shown decoded for readability:

```json
{
  "userinfo": {
    "given_name": { "essential": true },
    "email": { "essential": true },
    "email_verified": { "essential": true, "value": true },
    "picture": null
  },
  "id_token": {
    "auth_time": { "essential": true },
    "acr": {
      "essential": true,
      "values": ["urn:example:assurance:strong"]
    },
    "amr": null
  }
}
```

Meaning in the example:

- The client requests `given_name` and `email` in UserInfo and marks them as essential for functionality.
- The client requests `email_verified` with value `true`; this is a value constraint, not merely requesting the claim's presence.
- `picture: null` requests the avatar claim without extra constraints.
- The client requests `auth_time` in the ID token to know when authentication occurred.
- The client requests a specific `acr` value and marks it as essential.
- The client also requests the `amr` claim if the provider can supply it.

In actual authorization requests, the JSON is encoded to pass as the `claims` parameter value. If the request becomes long or carries sensitive details, Request Objects or Pushed Authorization Requests (PAR) can be used when supported by the provider, rather than placing large JSON in the URL. Regardless of transport, the client still must verify issuer, state, PKCE, and other protocol conditions.

### Properties Inside a Claim Request

| Property | Meaning |
|---|---|
| `essential` | Boolean indicating whether the claim is considered essential to the request. `true` tells the provider the client needs this claim to complete functionality; it is not a mandate forcing the provider to disclose data. |
| `value` | Requests that the claim have one specific value. |
| `values` | Requests that the claim have one of the values in the list. |
| `null` | Requests the claim without adding extra constraint properties. |

For example, `email_verified: { "value": true }` expresses that the client only wants a verified email claim. `acr: { "values": ["level-a", "level-b"] }` expresses acceptable authentication contexts according to provider ordering or selection rules. `acr` values must be agreed upon in a contract with the provider; do not assume names or levels carry universal meaning across all systems.

The `essential` property signals the degree of necessity for a claim. The provider still decides based on capabilities, policies, and OIDC rules. If an essential claim cannot be provided, the provider may decline to complete the request or handle it according to published policy. The client must inspect the actual result; never assume setting `essential: true` guarantees the claim will appear.

## Should Claims Be Returned in the ID Token or UserInfo?

Clients can request claims in `id_token` or `userinfo` depending on purpose and usage needs.

| Return Location | Purpose | How the Client Uses It |
|---|---|---|
| ID token | Carries authentication information and claims issued directly by the provider in the token. | Verify signature, issuer, audience, expiration, nonce, and mandatory claims before use. |
| UserInfo endpoint | Supplies user claims via an endpoint protected by an access token. | Call with an appropriate access token; confirm `sub` in the response matches `sub` in the verified ID token. |

Do not request all claims inside the ID token merely for convenience of reading. The ID token is designed for the client to verify the authentication result; UserInfo is suited for profile attributes that may be fetched separately. Conversely, if the application needs `auth_time` to evaluate authentication freshness, the client must ensure that claim is present in the ID token per OIDC requirements.

Example UserInfo response:

```json
{
  "sub": "user-7d29",
  "given_name": "Minh",
  "email": "minh@example.net",
  "email_verified": true
}
```

`sub` is the subject identifier at the issuer. The client must match UserInfo's `sub` against `sub` in the verified ID token. If the two values do not match, do not merge UserInfo data into the logged-in account.

An absent claim does not necessarily mean authentication failed. The provider may lack the data, not support the claim, or not be permitted to share it. The client must distinguish claims mandatory for business logic from claims used merely to enrich the UI.

## Important Authentication Properties

OIDC includes several claims that help clients evaluate the context of an authentication event. These claims supplement user identity information, yet must be understood according to the provider's definitions and contract.

### `auth_time`: Time When the User Was Authenticated

`auth_time` is the time when the user was authenticated, expressed as seconds since the Unix Epoch. It describes the authentication timestamp at the OpenID Provider, not when the ID token was issued.

Distinction:

- `auth_time`: time when user authentication took place.
- `iat`: time when the token was issued.
- `exp`: time when the token expires.

An ID token may have just been issued while relying on a login session authenticated hours earlier. Therefore, do not use `iat` in place of `auth_time` when checking whether the user authenticated recently.

If the client sends `max_age` in the authorization request, the OpenID Provider must include `auth_time` in the ID token per OIDC Core. The client can compare the current time against `auth_time` to determine whether the authentication is recent enough for the business action, accounting for reasonable clock skew.

### `acr`: Authentication Context Class Reference

`acr` describes the authentication class or context applied by the provider. The value is usually an identifier string following the provider's convention or an agreed assurance framework.

Illustrative example:

```json
{
  "acr": "urn:example:assurance:strong"
}
```

There is no universal set of `acr` values understood identically by all providers. One provider might use custom URIs or strings to denote multi-factor authentication, passkeys, identity proofing, or other assurance levels. The application must know the exact meaning of values through documentation or an agreement with the provider.

When a sensitive feature requires a specific assurance level, the client should request `acr_values` or the `acr` claim per the agreed configuration, then inspect the actual `acr` in the ID token. If the provider does not return a value satisfying policy, the application must not infer that authentication was strong enough.

### `amr`: Authentication Methods References

`amr` is an array of strings referencing the authentication methods that were used. Illustrative example:

```json
{
  "amr": ["pwd", "otp"]
}
```

This example might represent a password and a one-time code, though exact interpretation depends on the values used by the provider. Do not assume labels such as `otp`, `mfa`, `hwk`, or `fpt` are implemented identically by every provider. `amr` reports the methods used; it does not by itself prove the assurance level or quality of the authentication process.

If the application requires multi-factor assurance or a specific method, define criteria based on provider documentation and check the corresponding `acr`/`amr`. Never simply look for a string resembling "mfa" and accept it without verifying its meaning.

## Requesting Authentication Level with `acr_values`

`acr_values` is an authorization request parameter used to request one or more Authentication Context Class References. Values are typically space-separated. The client can list values in order of preference; the OpenID Provider handles them according to its capabilities and policy.

Example:

```text
acr_values=urn:example:assurance:strong urn:example:assurance:standard
```

This request asks the provider to use one of the listed authentication contexts. It is not a scope and grants no API access rights. It describes the authentication condition desired by the client for the OIDC session.

After receiving the ID token, the client must verify the actual `acr` claim. Sending `acr_values` alone without inspecting the result is insufficient. If an authentication level is a mandatory security requirement, the client must deny the sensitive operation when `acr` is missing, invalid, or fails to meet the agreed policy.

## Requesting Fresh Authentication with `max_age`

`max_age` is an authorization request parameter specifying the maximum allowable elapsed time in seconds since the user's last authentication accepted by the client. If the time since `auth_time` exceeds the limit, the OpenID Provider must re-authenticate the user per OIDC.

Example:

```text
max_age=300
```

The client requests an authentication no older than 300 seconds. Upon receiving the ID token, the client inspects `auth_time` and computes the authentication age:

```text
authentication_age = current_time - auth_time
```

If the authentication age exceeds the allowed limit, the client should not treat the session as satisfying sensitive requirements. Account for reasonable clock skew, verify the token before trusting claims, and obtain the current time from a trusted clock source.

`max_age` differs from `prompt=login`:

- `max_age` sets a limit on authentication age. The provider may avoid prompting the user again if the current authentication is still within the limit.
- `prompt=login` asks the provider to perform a fresh interactive login regardless of any existing SSO session.

If the request includes `max_age`, the ID token must contain `auth_time` so the client can enforce that condition.

## Parameters Related to Authentication Experience

Several authorization request parameters can influence how the provider interacts with the user:

| Parameter | Purpose | Limits to Remember |
|---|---|---|
| `prompt=login` | Asks the provider to perform re-login. | Does not replace verifying `auth_time`, `acr`, or the ID token. |
| `prompt=none` | Requests completion without displaying an interactive UI. | If login, consent, or account selection is needed, the provider may return errors such as `login_required`, `consent_required`, or `interaction_required`. |
| `prompt=consent` | Requests displaying a consent UI per provider policy. | Does not guarantee the user will approve. |
| `prompt=select_account` | Asks the user to choose an account when supported by the provider. | Not proof of additional authentication. |
| `ui_locales` | Hints preferred languages for the provider's UI. | Affects presentation only; does not determine the language of returned claims. |
| `claims_locales` | Hints preferred languages for returned claims. | Provider may not support the requested language. |
| `login_hint` | Hints the login identifier for the provider to prefill or select an account. | Merely a hint, not proof that the user owns the account. |

Do not confuse `ui_locales` with `claims_locales`: one hints the login UI language, while the other hints the language of returned claims. Neither raises the authentication level nor replaces claim checks.

## Combining Claims Requests and Authentication Requirements

An OIDC authorization request can combine scopes, `claims`, `acr_values`, and `max_age`. For instance, a financial management app wants recent user authentication, a verified email, and a strong authentication context:

```text
response_type=code
scope=openid profile email
max_age=300
acr_values=urn:example:assurance:strong
```

Illustrative claims request JSON:

```json
{
  "userinfo": {
    "email": { "essential": true },
    "email_verified": { "essential": true, "value": true }
  },
  "id_token": {
    "auth_time": { "essential": true },
    "acr": { "essential": true }
  }
}
```

After the user authenticates, the client must:

1. Verify the ID token signature using the trusted issuer's key.
2. Verify `iss`, `aud`, `exp`, `iat`, `nonce`, and other mandatory claims.
3. Verify `auth_time` to confirm the authentication falls within the `max_age` limit.
4. Check whether `acr` belongs to the acceptable set under the contract with the provider.
5. If calling UserInfo, use an appropriate access token and confirm `sub` matches the ID token.
6. Verify `email_verified` is actually boolean `true` before using the email in workflows requiring a verified email.
7. Proceed with the sensitive operation only if all mandatory conditions are met.

Requesting claims does not replace token verification. A claim can be sent in a response and still be untrustworthy if the signature, issuer, or audience is invalid.

## Step-Up Authentication for Sensitive Operations

Step-up authentication means requiring the user to prove their identity again or satisfy a higher assurance level before performing a sensitive action. Examples include changing payment methods, viewing financial data, adding a beneficiary, or changing account security settings.

A step-up workflow may proceed as follows:

1. The application detects an action requiring fresh authentication or a higher assurance level.
2. The client initiates a new OIDC authorization request, specifying `max_age=0` or `prompt=login` if re-authentication is required, and requesting appropriate `acr_values` per policy.
3. The provider performs the authentication interaction or step-up according to its capabilities.
4. The client receives a new ID token and verifies the entire signature, issuer, audience, expiration, nonce, and related claims.
5. The client checks `auth_time`, `acr`, and/or `amr` against agreed criteria.
6. Allow the action only if the authentication level satisfies requirements; otherwise, deny or request a different authentication method.

Not every provider supports all `acr_values` or step-up flows. Applications must check actual capabilities, assurance definitions, and fallback behavior when a provider cannot comply. Never silently downgrade requirements to a lower level just to let an operation succeed.

## Common Claim Interpretation Mistakes

| Misconception | Why It Is Wrong | Correct Understanding |
|---|---|---|
| `iat` is when the user entered their password. | `iat` is when the token was issued. | Use `auth_time` to evaluate authentication time. |
| `acr` means the same thing across all providers. | ACR values are defined by each provider or an agreed framework. | Establish mappings and policies per issuer. |
| `amr` containing `otp` means assurance is always high enough. | A method name does not itself prove implementation quality, strength, or factor independence. | Evaluate per provider contract and assurance policy. |
| `essential: true` forces the provider to return the claim. | It is a signal of necessity, not a power to compel data disclosure. | Inspect actual returned claims and handle cases where the provider does not fulfill them. |
| Having `email` means the email is verified. | The `email` and `email_verified` claims are distinct. | Check `email_verified` and verification policy. |
| Sending `acr_values` means the provider used that authentication level. | It is only a request parameter in the authorization request. | Verify the `acr` claim in the verified ID token. |
| UserInfo returned claims so identity needs no check. | The response must belong to the same subject and issuer as the OIDC session. | Match UserInfo `sub` against the verified ID token `sub`. |

## Protecting Privacy When Requesting Claims

Claims may contain personal data or sensitive authentication metadata. Clients should request only the data needed and explain its purpose to users. Important practices:

- Do not request all of `profile` if only a display name is needed.
- Request email only when functionality genuinely needs it; check `email_verified` separately.
- Request authentication claims such as `auth_time`, `acr`, and `amr` only when security policy requires them.
- Never write full ID tokens or UserInfo payloads into logs, analytics, or support systems.
- Do not retain claims longer than needed; restrict internal access.
- Avoid putting personal data or specific claim values into URLs when Request Object/PAR options are supported by the provider.
- When an essential claim is not returned, halt the feature depending on it or trigger an appropriate flow; never fabricate placeholder values.

## Practical Example: Reconfirming Before Changing a Bank Account

A financial application lets users view balances normally, yet requires fresh authentication before changing a payout bank account. The application needs to guarantee recent authentication and a strong authentication context agreed upon with the provider.

When the user selects to change the payout account, the client initiates a new OIDC authorization request with `max_age=300`, appropriate `acr_values`, and a claims request asking for `auth_time` and `acr` in the ID token. The provider may require the user to re-authenticate using a policy-supported method.

After receiving the response, the client verifies the ID token. If `auth_time` shows authentication occurred within the last 5 minutes and `acr` belongs to the application's accepted strong set, the application proceeds. If the token lacks `auth_time`, `acr` does not satisfy policy, or the signature/issuer/audience is invalid, the application rejects the change and informs the user that re-authentication is required.

The application does not rely on `iat` to conclude the user just authenticated, does not extrapolate from undefined `amr` strings, and does not treat merely sending `acr_values` as proof that the provider met the requirement.

## Self-Check

1. How do scopes and claims differ? When should you use the `claims` parameter rather than merely requesting `profile` or `email`?
2. What are the purposes of the `userinfo` and `id_token` sections in a claims request?
3. How do `essential`, `value`, and `values` express claim requirements? Why does `essential: true` not guarantee the provider will return the claim?
4. How does `auth_time` differ from `iat`? When should a client verify `auth_time`?
5. What do `acr` and `amr` describe? Why must their values be understood per provider?
6. How does `acr_values` differ from `max_age`?
7. How does `prompt=login` differ from `max_age`?
8. Why must the client verify the ID token and match `sub` when calling UserInfo?
9. Describe how to request step-up authentication before a sensitive operation.

When integrating OIDC, identify which claims are truly needed, where each claim should be returned, and what authentication freshness or assurance level suits the operation's risk. Once the provider responds, verify the token and check the actual claims against agreed policy; parameters in the authorization request merely express what the client desires, while security decisions must rest on verified results.
