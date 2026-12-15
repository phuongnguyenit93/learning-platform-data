# Token Audience — Which System Is This Token Intended For?

A token with a valid signature is not necessarily permitted for use at the API receiving it. The same IAM system may issue tokens for an HR portal, a timesheet API, and a payroll API. If every service accepts every token signed by that system, application boundaries can break down.

**Audience** identifies the recipient that the token was issued to be used at. In a JWT, this information typically resides in the `aud` claim. The resource server checks audience to answer the question: "Is this token intended for me?" before using scope, roles, or other attributes to decide access.

This lesson focuses on JWT access tokens in OAuth and ID Tokens in OpenID Connect (OIDC), and explains how to apply recipient-restriction principles when access tokens are opaque.

## 1. Why Does IAM Need to Restrict Audience?

Suppose an enterprise has three components:

- Authorization Server: `https://login.example.com/`.
- Timesheet API: resource identifier `urn:example:timesheet-api`.
- Payroll API: resource identifier `urn:example:payroll-api`.

An employee is issued a token to read timesheet data. That user or an application holding the token tries sending it to the Payroll API.

```text
Authorization Server
    |
    | token with aud = urn:example:timesheet-api
    v
Employee application
    |
    +----> Timesheet API: right recipient, proceed to check permissions
    |
    +----> Payroll API: wrong recipient, reject token
```

The token in the example may be unexpired, belong to the right user, and be signed with the official key. Those properties do not turn a timesheet token into a payroll token.

Audience narrows where a token is accepted. By itself, it does not prevent an attacker who steals a bearer token from using it at the API that has the matching audience, does not encrypt token contents, and does not replace per-resource authorization checks. Transport protection, token lifecycle management, and sender-constraining mechanisms remain separate responsibilities.

## 2. Meaning and Data Type of `aud`

According to [RFC 7519, Section 4.1.3](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.3), `aud` identifies the intended recipients of a JWT. It can be a single string when there is one audience or an array of strings. Values are compared case-sensitively.

Example single audience:

```json
{
  "aud": "urn:example:timesheet-api"
}
```

Example multiple audiences:

```json
{
  "aud": [
    "urn:example:timesheet-api",
    "urn:example:reporting-api"
  ]
}
```

An audience array is not a scope list and cannot be processed as a comma-separated string. The API must check recipient eligibility against exact elements in the array, rather than searching for text similar to its identifier.

RFC 7519 defines `aud` as an optional claim at the generic JWT layer. That does not mean every application may omit it. Protocol profiles and integration contracts can mandate audience. In this lesson, the Timesheet API requires JWT access tokens with a valid audience; tokens missing `aud` are rejected.

## 3. Audience Differs from Issuer, Subject, Client, and Scope

An illustrative access token payload may contain:

```json
{
  "iss": "https://login.example.com/",
  "sub": "employee-1042",
  "aud": "urn:example:timesheet-api",
  "client_id": "employee-web",
  "scope": "timesheet:read",
  "iat": 2000000000,
  "exp": 2000000300,
  "jti": "demo-access-token-1042"
}
```

This is JSON for learning purposes only, without a JOSE header or signature, so it is not a usable token. Timestamps are fixed numbers illustrating a 300-second window.

| Field | Question answered in the example | Illustrative value |
|---|---|---|
| `iss` | Who issued the token? | Enterprise Authorization Server |
| `sub` | Which subject is the token about? | Employee `employee-1042` |
| `aud` | Which party is the intended token consumer? | Timesheet API |
| `client_id` | Which OAuth client requested the token? | Application `employee-web` |
| `scope` | What access scope was granted? | Reading timesheet data |
| `exp` | Until what time is the token accepted? | Token expiration timestamp |

The exact meaning of each claim still depends on token type and profile. For example, `azp` in some OIDC contexts describes the authorized party; do not arbitrarily treat it, `client_id`, and `aud` as interchangeable names for the same data.

**Audience identifies where permissions apply; scope describes the permission range within that resource's contract.** Another API that also happens to have a scope named `read` must not accept a Timesheet API token on that basis.

Even once the audience matches, `timesheet:read` does not allow reading every employee's timesheet. The API still needs to check record owner, tenant, role, or ABAC policies. This connects token verification with least privilege in IAM.

## 4. Access Tokens and ID Tokens Have Different Audiences

In typical OIDC integrations, the ID Token is sent to the client so the client can verify sign-in details; the access token is used at the resource server to access resources.

| Token type | Intended consumer | Audience in example |
|---|---|---|
| ID Token | OIDC client / Relying Party | `employee-web` |
| Access token for timesheets | Timesheet API | `urn:example:timesheet-api` |
| Access token for payroll | Payroll API | `urn:example:payroll-api` |

[OIDC Core, Section 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation) requires the client to verify that the ID Token's `aud` contains its registered `client_id`; any additional audiences must also be trusted by the client. `azp` checks apply per integration extensions and rules, and do not replace audience.

The Timesheet API must not use the ID Token's audience as the access token audience configuration just because both tokens come from the same identity provider. The client must also not send an ID Token as a bearer token to call an API under this lesson's OAuth access token contract.

For JWT access tokens under [RFC 9068, Section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4), the resource server must check that audience contains the resource identifier it expects for itself, while checking issuer, signature, and expiration. This profile also requires JOSE `typ` identifying the access token as `at+jwt` or `application/at+jwt`. Do not enforce that `typ` value across every JWT of every protocol.

To avoid confusing token types, maintain explicit validators and contracts for each type. Do not use a single generic "JWT with valid signature" function that lets both ID Tokens and access tokens enter the same API authorization flow.

## 5. Checking Audience Against Trusted Configuration

The Timesheet API needs to know in advance which identifiers it accepts. Example system contract:

```text
Trusted issuer:     https://login.example.com/
Expected audience:  urn:example:timesheet-api
Accepted purpose:   OAuth access token
Required scope:     timesheet:read
```

`Expected audience` must come from the API's configuration or managed resource mapping. Never take the audience inside the token as the expected value to compare against itself. Also do not derive trust configuration directly from `Host`, query parameters, or arbitrary caller-supplied headers.

Merely Base64URL-decoding to see `aud` does not prove the claim is legitimate. A caller-crafted payload can also write the Timesheet API's name. Verify the entire token with allowed keys, algorithms, and issuer before using verified claims to build a security context.

[RFC 8725, Section 3.9](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.9) requires using and verifying audience when the same issuer can issue JWTs for multiple applications. A missing audience or an audience not bound to the recipient in such cases must lead to token rejection. This is an important barrier against cross-application token substitution.

### 5.1. Exact Matching, Not Guessing Equivalence

If the contract chooses `https://api.example.com/timesheet` as the audience, the following values are not automatically treated as identical:

```text
https://api.example.com/timesheet
https://api.example.com/timesheet/
https://API.example.com/timesheet
https://api.example.com/timesheet-admin
```

Audience is an identifier under the token contract, not a prompt to perform URL normalization. Do not automatically lowercase the whole string, strip `/`, use `startsWith`, use wildcards, or compare domain names alone to widen accepted tokens.

An audience formatted as a URL also does not mean the API must fetch that URL. The recipient must not fetch keys or metadata from an arbitrary address inside the `aud` claim.

### 5.2. Handling Single or Multiple Audiences

With a policy requiring the exact identifier `urn:example:timesheet-api`, the basic check is finding an element equal to that exact identifier in the verified audience set.

```text
audienceMatches(aud, expectedAudience):
    if aud is a non-empty string:
        return aud == expectedAudience

    if aud is a non-empty array and every item is a non-empty string:
        return any item == expectedAudience

    return false
```

This is pseudocode for the lesson's policy. Wrong JSON types, `null`, empty arrays, or arrays with non-string elements are all rejected. Do not coerce numbers or objects into strings to "rescue" a token.

If the application also restricts additional audiences, check that policy separately. Merely appearing in an array does not satisfy all rules of every profile; OIDC ID Tokens are an example that has rules for additional audiences.

## 6. Integrating Audience into the Full Access Decision Flow

The illustrative flow below applies to the Timesheet API receiving signed JWT access tokens. Function names represent design responsibilities, not a specific Java library's API.

```text
authorizeTimesheetRead(rawToken, request):
    policy = configuredPolicyForTimesheetApi()

    verifiedClaims = verifyAccessToken(
        rawToken,
        trustedIssuer = policy.issuer,
        trustedKeys = policy.signingKeys,
        allowedAlgorithms = policy.algorithms,
        acceptedTokenProfile = policy.tokenProfile
    )

    requireValidTimeClaims(verifiedClaims, policy.clockTolerance)
    require audienceMatches(verifiedClaims.aud, policy.expectedAudience)

    identity = resolveSubjectWithinIssuer(verifiedClaims.iss, verifiedClaims.sub)
    requireAllowedTenant(identity, request.targetTenant)
    requireScope(verifiedClaims, "timesheet:read")
    requireAllowedRecordAccess(identity, request.timesheetOwner)

    return allowRead()
```

Systems may organize internal check ordering differently, but must not grant access from unverified claims or skip any mandatory condition. Audience checking is one gate in the decision chain, not a complete token verification function.

For multiple issuers, configuration should preserve the relationship between each issuer, trusted keys, profile, and corresponding audience. For example:

```text
Company A issuer -> key A -> audience timesheet-A -> tenant A
Company B issuer -> key B -> audience timesheet-B -> tenant B
```

Do not merge them into two independent lists of issuers and audiences and accidentally accept arbitrary cross combinations. The same `sub` or same audience string is also not enough to prove a token belongs to the right tenant; relationships must be checked per the identity contract.

## 7. How Is a Token Granted an Audience?

The Authorization Server decides which resources a token may target based on the client request and authorization policy. A client can request a resource, but cannot thereby grant itself permission to use that resource.

[RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html#section-2) standardizes the `resource` parameter for clients to express desired resources. The value is an absolute URI without a fragment. The Authorization Server can use that value directly as the audience or map it to an appropriate resource identifier.

For example, a system contract may map:

```text
Client requests resource:
    https://api.example.com/timesheet

Authorization Server applies policy and issues token with aud:
    urn:example:timesheet-api
```

This mapping is an illustrative choice, not a rule derived automatically from hostnames. If a vendor uses a parameter named `audience`, verify their protocol and documentation; do not assume it is a universal parameter replacing `resource` in all OAuth requests.

For workload identities, audience means the same thing: the calling service is the client, and the target API is the token recipient. The absence of an interactive user does not make the audience the calling workload's identifier.

## 8. Audience Through Gateways and Across Services

Audience should reflect logical resource boundaries as designed. Multiple instances of the same Timesheet API can share one audience; there is no need to issue a distinct audience per pod or IP address just because a deployment has multiple replicas.

However, a shared gateway does not automatically turn all backends into the same resource. Distinguish two designs:

- The gateway routes to the Timesheet API, and the token is already intended for the Timesheet API. The backend continues validating the token under that contract.
- The token is intended only for a gateway resource. If the gateway needs to call an independent API with a different trust relationship, an appropriate authorization or token mechanism is needed for the next hop.

In the second design, do not fix audience errors by letting every backend accept the gateway's audience. Specify clearly whom the gateway represents, which resources it may call, and whether permissions are narrowed.

[RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html#section-2.1) defines OAuth Token Exchange, allowing a service to request a target token with resource/audience details under Authorization Server policy. This is one mechanism available when a service needs a suitable token for a downstream service; not every system supports it, and exchanging tokens does not implicitly grant every requested permission.

Design example:

```text
Application -> Timesheet API
           token T1, aud = timesheet-api

Timesheet API -> permitted token issuance/exchange mechanism
               receives T2, aud = reporting-api

Timesheet API -> Reporting API
               uses T2 and restricted scope for reporting
```

If multiple APIs genuinely need to receive the same multi-audience token, evaluate their shared permission scope and the risk of token forwarding between them. Issuing a single system-wide token merely for integration convenience undermines recipient-restriction benefits.

## 9. Audience with Opaque Tokens

Access tokens do not have to be readable JWTs. With opaque tokens, the resource server can use introspection or another verification mechanism agreed with the Authorization Server to know whether the token is active and where it may be used.

[RFC 7662, Sections 2.2 and 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) specifies that the introspection response contains `active`; fields such as `aud` are optional. When a token is restricted by resource server, the Authorization Server must enforce checks applicable to the introspecting resource server.

Therefore, do not rigidly insist that every introspection response must include JSON `aud`, nor assume `active: true` is a license to use the token at any API. The contract must state clearly whether the Authorization Server has already validated the token for the introspecting caller or whether the API must check additional audience/resource fields from the response.

Clients should use access tokens per the OAuth contract instead of building business logic around decoding tokens themselves. A JWT can be swapped for an opaque token while preserving recipient semantics and permission scope.

## 10. Scenarios to Verify

Suppose the Timesheet API trusts issuer `https://login.example.com/` and requires access tokens with audience `urn:example:timesheet-api` and scope `timesheet:read`. The cases below are study scenarios, not test results run against a specific application.

| Scenario | Expected decision |
|---|---|
| Signature, issuer, time valid; `aud` is Timesheet API | Proceed to check scope, tenant, and record |
| Token unexpired, but `aud` is Payroll API | Reject token at Timesheet API |
| Scope has `timesheet:read` but wrong audience | Reject; scope does not compensate for audience |
| Decoding shows matching audience, but signature invalid | Reject |
| Token missing `aud` | Reject per the example's access token policy |
| `aud` is string array containing Timesheet API | Passes membership check; subject to additional audience policy |
| `aud` is array with valid string and an integer | Reject due to wrong type per example policy |
| `aud` only has similar prefix, like `timesheet-api-admin` | Reject |
| ID Token with audience `employee-web` sent to call API | Reject per API's token-type contract |
| Audience matches, but issuer belongs to unapproved partner | Reject |
| Test-environment token sent to production | Reject if it does not satisfy production issuer/audience/profile |
| Valid token for API, but user not permitted to read target record | Deny operation per authorization policy |

When diagnosing audience failures, compare the API's expected value with the actual token issued in a safe test environment, and check token type and resource request parameters. Avoid logging raw bearer tokens, pasting real tokens into public decoders, or disabling audience validation as a quick workaround.

If two environments have different trust boundaries, configure identifiers and issuers/profiles accordingly so tokens do not cross environments. Merely having different endpoint hostnames does not prove audience validation separates the two environments.

## 11. Self-Check

**With the same issuer and signing key, can a token be used for every API?** No. An API must verify the token is intended for it and matches its profile, then evaluate permissions.

**Does a matching audience mean the user can read all data?** No. Scope, tenant, record ownership, and RBAC/ABAC policies must still be evaluated.

**Is an ID Token's audience always the access token's audience?** No. In typical OIDC integrations, the ID Token is intended for the client, whereas the access token is intended for the resource under the OAuth contract.

**Can you add an audience to the payload yourself to call another API?** No. Modifying a signed JWT breaks integrity. Accessing another resource requires obtaining an appropriate token from the Authorization Server per policy.

**Does audience prevent replay at the right API?** Not by itself. Audience restricts the recipient; preventing stolen-token usage at the intended recipient requires other controls suited to the token type and usage flow.
