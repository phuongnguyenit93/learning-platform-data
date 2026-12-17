# Audience Differs from Scope

In OAuth 2.0, **audience** and **scope** describe two different aspects of an access token. Audience indicates which resource server or API the token was issued for. Scope describes the group of permissions granted to the client when accessing resources. A token is only appropriate when sent to the right recipient and carrying sufficient permissions for the requested action.

For example, an ordering application may receive an access token with audience `https://api.example.com/orders` and scope `orders.read`. Audience indicates the token is intended for the Orders API; scope indicates the token is permitted to read orders per API policy. If the token has `orders.read` but its audience points to the Billing API, the Orders API must reject the token. If the audience matches the Orders API but the token only has `orders.read`, the API must also reject a delete-order operation.

OAuth 2.0 focuses on authorization; OpenID Connect (OIDC) adds user authentication. In OIDC, an ID token has the client that requested authentication as its audience, whereas an access token has an audience directed to a resource server. Therefore, one must distinguish an ID token's audience from an access token's audience when verifying each token type.

## 1. Audience and Scope Answer Two Different Questions

When a client requests an access token, the authorization server needs to determine which resource the token is issued for and which permissions are allowed. These two pieces of information cannot replace each other:

| Concept | Question | Example | Primary verifying component |
|---|---|---|---|
| Audience (`aud`) | Which resource server/API is the token sent to? | `orders-api` or `https://api.example.com/orders` | Resource server verifies whether the token is intended for that exact API. |
| Scope (`scope`) | Which group of actions is the token permitted to perform? | `orders.read`, `orders.write` | Resource server checks required permissions for the endpoint/action. |

Audience identifies **the recipient**; scope identifies **the permission boundary**. One can picture an access token like an access badge: audience is the gate or zone where the badge is accepted, while scope is what the badge holder is permitted to do inside that zone. A badge valid in this zone does not mean the holder is allowed to do everything.

Scope does not necessarily map directly one-to-one to URLs, HTTP methods, or a data record. A scope like `orders.read` may allow reading multiple kinds of order data, while the API still needs to check whether the user has permission to view a specific order. Similarly, audience typically identifies a resource server or group of endpoints; it does not describe individual operations in detail.

## 2. Scope: Permissions Requested and Granted to the Client

In OAuth 2.0, the `scope` parameter indicates the permissions the client wants to obtain. The value is typically a space-delimited list of strings; scope strings are case-sensitive. The meaning of each scope is agreed upon between the authorization server and resource server in the system.

Example:

```text
scope=orders.read orders.write profile
```

In this example, the client requests reading orders, writing/updating orders, and receiving certain profile info as defined by the provider. This is a request, not the final grant decision. The authorization server may:

- Grant all requested scopes if client, user, and policies all permit.
- Grant only a subset of scopes, e.g., only `orders.read`.
- Reject the request or require the user to complete consent.
- Restrict scopes by client type, resource, tenant, user state, or governance policy.

The client must use the actual permissions granted in the token response. It must not assume that the returned scope is always identical to the requested scope. If a needed permission is not granted, the application must notify or handle it per business logic rather than assuming the permission exists.

### Least Privilege Scopes

The principle of least privilege requires the client to request only permissions needed for the current task. For example, an order list screen only needs `orders.read`; it should not ask for `orders.write`, `orders.delete`, or administrative permissions if there are no corresponding features. Broader permissions mean greater potential damage if the token is stolen or the application is compromised.

Some systems use scopes by feature group (`orders.read`, `orders.write`), others use scopes by resource (`documents`) or combine multiple levels. Scope names do not carry universal security meaning across all providers. Parties must clearly define what permissions a scope grants, which resources it applies to, whether it is bounded by subject or tenant, and which behaviors require additional checks.

## 3. Audience: Which Resource Server Is the Token Issued For?

Audience is the intended recipient of the token. With JWTs, this information typically resides in the `aud` claim. The resource server must verify that the audience contains its own identifier before accepting the token. The audience value may be a string or a list of strings depending on the token format and applicable standard.

Illustrative JWT access token payload example:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "exp": 1796400000,
  "iat": 1796396400
}
```

In this example, the token is issued by issuer `https://id.example.com`, intended for the Orders API, and has scope `orders.read`. The API needs to verify the signature or corresponding token authentication mechanism, issuer, audience, expiration, and scope before processing the request. The claims in the example do not mean every access token is a JWT or contains these exact fields.

An access token may be:

- **JWT/self-contained token:** the resource server can verify the signature with a trusted key and inspect claims according to the applied token profile. The `aud` claim usually indicates the intended resource server.
- **Opaque token:** a token that does not directly reveal its contents to the client or resource server. The resource server can use introspection or a lookup mechanism supported by the authorization server to determine status, audience, and permissions.

One must not assume all access tokens can be decoded and their claims read. Clients typically treat an access token as an opaque string and send it to the designated resource server. Only the resource server or an authorized component decides how to verify the token per the system contract.

## 4. ID Token Audience Differs from Access Token Audience

OIDC uses ID tokens to convey authentication proof from the OpenID Provider to the client. Therefore, the `aud` of an ID token must identify the OIDC client that sent the Authentication Request. Conversely, an access token is used to call APIs, so its audience must identify the resource server/API permitted to receive the token.

| Token | Typical target audience | Verifying party | Purpose |
|---|---|---|---|
| ID token | OIDC client (`client_id`) | Client | Verify user authentication result and create a login session. |
| Access token | Resource server/API | Resource server | Permit resource access within granted permission boundaries. |

For example, the `orders-web` application receives an ID token with `aud` as `orders-web`, and simultaneously receives an access token with `aud` as `orders-api`. The application verifies the ID token for itself; the Orders API verifies the access token for the API. If the application sends the ID token to the Orders API, the API must reject it because the token was not issued for the API. If the application sends the access token to another API, that API must also reject it when the audience does not match.

A valid signature does not make a token suitable for every recipient. A token issued by a trusted issuer can still be misused if the resource server does not check audience. This is why checking `aud` must be tied to a specific resource server identifier, rather than merely checking whether the token has a valid signature.

## 5. Selecting the Resource and Requesting Tokens for the Right API

A system may have multiple independent APIs, such as Orders API, Billing API, and Profile API. The client needs to request a token for the exact resource it intends to call. OAuth 2.0 Resource Indicators for OAuth 2.0 (RFC 8707) defines the `resource` parameter for the client to indicate the intended resource server to receive the token.

For example, a token request or authorization request may specify:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=CODE_VERIFIER&
resource=https%3A%2F%2Fapi.example.com%2Forders&
```

This is a conceptual example. The `resource` parameter may be used in the authorization request or token request depending on the grant and RFC 8707 rules; the authorization server must support it and apply corresponding policies. Some providers use custom parameters such as `audience`; that is an implementation difference and should not be assumed equivalent to the standard `resource` parameter without checking the provider's documentation.

The authorization server can use the resource indicator to bind the access token to the requested API, setting an appropriate `aud` claim in a JWT or issuing an opaque token with equivalent metadata. The client must not modify the `aud` claim itself or turn a token intended for one API into a token for another API.

### One Token for Multiple APIs?

Some systems allow a token to have multiple audiences, yet issuing a token for multiple resources expands the surface where the token may be accepted. If the token is stolen, an attacker can try using it against more APIs. Prefer separate tokens per resource server or group of resources with similar trust boundaries, unless architecture and policy provide a clear reason to use multiple audiences.

If a client needs to call both the Orders API and the Billing API, a generally safer design is to request a token intended for the Orders API with the needed scopes, then request another token for the Billing API with its own scopes. This reduces permission sprawl, separates auditing and revocation, and limits impact if one token is leaked.

## 6. How Does the Resource Server Check Audience and Scope?

The resource server should not check only one of the two. It needs to verify that the token is valid and intended for that API, and then check scopes and authorization rules for the specific resource.

A typical verification sequence:

1. Receive the access token from the `Authorization: Bearer` header over a TLS connection.
2. Verify the token per the system-defined format and mechanism: signature and claims for JWT, or introspection/lookup for opaque tokens.
3. Verify the issuer is a trusted authorization server.
4. Verify the audience contains the current API's identifier.
5. Verify the token is unexpired, unrevoked under the applied status mechanism, and of the right token type.
6. Verify the scope contains the required permission for the endpoint or action.
7. Check permissions on the specific resource: owner, tenant, relationships, business state, and additional policies.

Example decision matrix:

| Audience | Scope | Requested API operation | Result |
|---|---|---|---|
| `orders-api` | `orders.read` | Read order | May allow if other checks pass. |
| `orders-api` | `orders.read` | Delete order | Deny due to missing delete permission. |
| `billing-api` | `orders.read` | Read order on Orders API | Deny due to wrong audience. |
| `orders-api` | `orders.write` | Write/update order | May allow if permissions on the specific order also pass. |
| `orders-api` | Missing required scope | Read order | Deny due to insufficient permissions. |

In the example, "may allow" emphasizes that scope is not the entire decision. The API still needs to check whether the user is permitted to view or update that exact order. For example, `orders.read` should not allow a user to read another tenant's order if policy requires tenant isolation.

If audience is missing or incorrect, the resource server must reject the token rather than guessing based on scope. If scope is missing, the API should return an appropriate error, usually `403 Forbidden`; if the token is invalid or not intended for the API, the response is typically `401 Unauthorized` depending on bearer token implementation and error handling.

## 7. Commonly Confused Scenarios

### Correct Scope but Wrong Audience

The client receives a token containing `orders.read`, yet the token was issued for `billing-api`. The Orders API must not accept this token. Scope describes permissions; it does not prove the token was issued for the Orders API. Accepting it could create a confused deputy: an API tricked into using a token intended for another system.

### Correct Audience but Insufficient Scope

The token is intended for `orders-api` yet only has `orders.read`. When the client sends a request to delete an order, the API rejects it because the token lacks the required permission. The right audience does not equate to full permissions.

### Client Requests Broader Scopes Than Consented

The client requests `orders.read orders.write`, yet the user or policy only allows `orders.read`. The authorization server may grant partial permissions. The client must read the actually granted scopes and must not infer that `orders.write` is active.

### One Token Accepted by Multiple APIs

A token with multiple audiences or accepted across APIs due to overly broad configuration can increase blast radius when stolen. Each resource server needs to define its own audience, accept only tokens intended for itself, and restrict permissions by scope. Do not configure a shared audience such as `all-apis` without a clear trust model and controls.

### Using Scope Instead of Object-Level Permission Checks

The `documents.read` scope may allow reading documents in general, yet the API still needs to check whether the user is allowed to read the document with a specific ID. Scope does not prevent horizontal access across users, groups, or tenants on its own. Object-level and business access control must be combined.

## 8. Common Security Mistakes and Defenses

- **Not checking audience:** a valid token for another API gets accepted. Configure each resource server's audience identifier and reject mismatches.
- **Treating scope as audience:** the API thinks having `orders.read` is enough to accept the token. Check both the destination and the permissions.
- **Granting overly broad scopes:** a leaked token can perform too many actions. Request minimal scopes, limit consent, and restrict permissions per client/user/resource.
- **Using one token for multiple APIs unnecessarily:** increases where the token can be accepted. Prefer per-resource tokens and narrow audiences.
- **Trusting claims from an unverified token:** an attacker can forge `aud` or `scope` if the signature is not verified. Verify the token before reading claims to make decisions.
- **Allowing APIs to accept ID tokens:** an ID token's audience targets the client. Resource servers must accept only access tokens with a matching audience.
- **Skipping object-level permissions:** valid scope yet the user can access others' data. Perform authorization by owner, tenant, and business rules.
- **Assuming every token is a JWT:** opaque tokens cannot be verified by decoding. Use introspection or the verification mechanism specified by the authorization server.
- **Modifying audience on the client side:** the client cannot turn a token into one intended for another API on its own. It must request a new token from the authorization server for the appropriate resource.

## 9. Design and Verification Checklist

When designing OAuth 2.0/OIDC for an application or API, confirm:

1. Have the resource servers that will receive tokens been identified and audience identifiers configured consistently between the authorization server and APIs?
2. Are scopes defined according to required actions, clearly meaningful, and adhering to the principle of least privilege?
3. Does the client request the right resource using a mechanism supported by the authorization server, such as the `resource` parameter per RFC 8707?
4. Does the resource server verify token signature/status, issuer, audience, expiration, and token type before processing?
5. Does the API check required scopes for each endpoint and permissions on the specific object/tenant?
6. Does the ID token have the client as its audience and the access token have the API as its audience? Does the API reject ID tokens?
7. If a token has multiple audiences, are the business justification and trust boundaries documented, controlled, and tested?
8. Does the client handle cases where the authorization server grants only partial scopes or rejects the requested resource?
9. Have tests been run for right scope with wrong audience, right audience with missing scope, expired tokens, revoked tokens, and wrong issuer?

Audience and scope complement each other in authorization decisions. Audience helps the resource server verify the token is intended for it; scope helps determine which permissions the client was granted. Only when the token is valid, targets the right resource, has sufficient scope, and satisfies policies at the specific resource level should the API allow the request.
