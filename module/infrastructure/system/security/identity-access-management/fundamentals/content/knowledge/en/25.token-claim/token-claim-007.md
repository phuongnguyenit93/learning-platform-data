# Token Scope

**Token scope** is the access scope attached to an access token. In OAuth 2.0, scope is typically represented by permission names agreed upon by the authorization server and the API, such as `orders.read` or `orders.create`. Scope helps limit the operations a token can be used to request, instead of granting a client all capabilities of a user or service account.

For example, a reporting application needs to read orders to build revenue charts. That application does not need to create orders, issue refunds, or modify customer profiles. Issuing a token with only `orders.read` restricts usage even if the user signed into the application has broader permissions.

In IAM, scope is a tool for enforcing the principle of least privilege at the token layer. The decision to allow a specific request still requires combining token validity, the receiving API, the data object, and business policy.

## 1. Distinguishing Scope from Related Information

Fields in a token jointly participate in access decisions while answering different questions:

| Concept | Primary question | Illustrative example |
|---|---|---|
| Subject | Which entity does the token represent? | User `user-42` or a workload |
| Client | Which application was issued the token? | `reporting-app` |
| Audience | Which recipient is the token intended for? | Orders management API |
| Scope | Which range of operations does the token have? | `orders.read` |
| Role | What role does the subject hold in the system model? | Sales representative |
| Object-level policy | May the subject operate on the requested record? | Read only orders of permitted tenant |

Scope and audience must be checked separately. A token with a scope named `orders.read` intended for a different API cannot be used at the orders API merely because the scope name matches. The distinction between access type and target location is clarified in [RFC 8707, Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html).

Roles also do not automatically turn into scopes. If an organization specifies that manager roles may request broader scopes, that is an organizational policy. An API should not assume a token with role `admin` bypasses all scope checks or tenant limits.

## 2. Requested Scope vs. Granted Scope

The client proposes the scope it needs, while the authorization server decides the granted scope per policy and appropriate consent/authorization. A client cannot grant itself permissions merely by adding a scope name to its request.

Under OAuth 2.0, scope names are case-sensitive and space-delimited; ordering carries no meaning. The authorization server may grant a scope different from what was requested and must inform the client of the actually granted scope when it differs. If the client omits the scope parameter, the server applies a defined default or returns an invalid scope error. See [RFC 6749, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

Consider a constructed scenario for the reporting app:

```text
Client requests:      orders.read orders.create
Client configured:    read-only data for reporting
Token actually issued: orders.read
```

The application must act based on the actually granted scope. It must not keep its requested list and treat that as existing permission. The API also must not trust an extra `scope` parameter sent by the client alongside the access token in a business request.

```mermaid
sequenceDiagram
    participant C as Reporting app
    participant A as Authorization server
    participant R as Orders API
    C->>A: Request token with desired scopes
    A->>A: Evaluate client, grant, and policy
    A-->>C: Token with actually granted scopes
    C->>R: Request with access token
    R->>R: Verify token and evaluate request permissions
    R-->>C: Allow or deny
```

The diagram only illustrates scope-related responsibilities, not a full OAuth flow or client authentication steps for the grant in use.

In the application's UI, the create-order button can be hidden if `orders.create` is absent. That is a user experience improvement. The API must still check permissions itself because the client can be modified or bypassed via direct API calls.

## 3. Interpreting Scope Names Exactly

The following names are examples defined by the orders system itself:

```text
orders.read
orders.create
orders.cancel
refunds.approve
```

Dots in names do not automatically create parent/child relationships. `orders.create` does not implicitly include `orders.read`; `orders.*` does not automatically become a wildcard. If a product supports composite or wildcard scopes, that meaning must be explicitly defined and enforced.

When an API checks scope, it must compare complete tokens after proper format parsing. Never use substring matching:

```text
Actual scope:   orders.readonly
Required scope: orders.read

Substring check may yield a false match.
Exact element check must conclude orders.read is missing.
```

Similarly, do not lowercase all names if the contract uses case-sensitive names. Do not split a scope string on commas when the agreed format is a space-delimited list.

For endpoints with multiple conditions, clearly document the combination logic. For example, an API design may require both `orders.read` and `reports.export` simultaneously to export detailed reports. Another endpoint may accept either scope per policy. Do not leave developers to guess whether a list of multiple scopes means AND or OR.

## 4. How Can Scopes Be Carried or Looked Up?

OAuth does not require every access token to be a JWT. Some systems use JWTs so APIs can verify information locally, while others use opaque tokens and look up status or authorization info via a configured mechanism.

The constructed JSON snippet below illustrates only part of a JWT access token's claims:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "https://orders-api.example.com",
  "client_id": "reporting-app",
  "scope": "orders.read reports.export",
  "tenant_id": "tenant-7"
}
```

This is not a complete usable token: it lacks headers, signature, and time claims required by the deployment profile. `tenant_id` is a custom example claim, not a default OAuth field. In JWT access tokens under RFC 9068, `scope` has semantics bound to the resources in `aud`; the API must also apply the profile's token validation rules. See [RFC 9068, Sections 2.2.3 and 4](https://www.rfc-editor.org/rfc/rfc9068.html).

Some vendors use different claim names or data types. An API should only support the representation configured for each trusted issuer, then normalize into an internal permission set. Do not scan every field named similarly to `scope`, `roles`, or `permissions` and sum them all into access rights.

With opaque tokens, an API cannot Base64-decode them to find scopes. If using OAuth Token Introspection, the response may provide `active`, `scope`, and related info. The API must authenticate its call to the introspection endpoint and apply its contract; `active: true` does not by itself prove every operation is permitted. See [RFC 7662, Section 2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2).

Client applications should also not rely on an access token's internal structure when the contract treats it as opaque. The information clients consume and the information APIs use to check permissions may come from different protocol surfaces.

## 5. Where Does the API Check Scope in an Access Decision?

Consider a request to read order `order-900` in tenant 7. A verification flow may include:

1. **Verify token:** the token is valid for the accepted type and profile, comes from a trusted issuer, is unexpired, and is intended for this API.
2. **Obtain verified scope:** read scope from verified claims or a trusted lookup result, not from arbitrary request data.
3. **Check operation:** reading an order requires `orders.read` per the endpoint contract.
4. **Check data:** determine tenant, owner, relationship to the order, and business restrictions.
5. **Allow or deny:** execute the operation only when all mandatory conditions pass.

The pseudocode below illustrates only the business evaluation portion after token verification:

```text
authorizeReadOrder(verifiedToken, order):
    require exactScopeMember(verifiedToken.scopes, "orders.read")
    require tenantPolicy.permits(verifiedToken.principal, order.tenant)
    require orderPolicy.permitsRead(verifiedToken.principal, order)
    return ALLOW
```

`verifiedToken` here is a context produced by a trusted verification component, not JSON received directly from the client. `principal` must be determined according to the appropriate issuer and subject relationship; do not use a bare `sub` value as a global identity across all issuers.

Suppose the token has `orders.read`, yet Mai may only access tenant 7 while `order-900` belongs to tenant 8. The result is still denial. The read-order scope only passes the operation-type condition; it does not grant permission to read every order across the system.

A similar bug is checking scope only at the API gateway and letting downstream services trust permission headers sent by any caller. When forwarding verified context between components, the design must protect the transport and context producer so clients cannot spoof it.

## 6. Designing Scopes for Least Privilege

A useful scope set must be clear enough to limit risk yet remain manageable. For the orders system, a design team might use this illustrative contract:

| Need | Example scope | Limits still checked at API |
|---|---|---|
| View order details | `orders.read` | Tenant and relationship to order |
| Create new order | `orders.create` | Sales channel, tenant, and input data |
| Cancel order | `orders.cancel` | Order status and cancellation deadline |
| Approve refund | `refunds.approve` | Monetary limit, approver role, and separation of duties |

All names and conditions in the table are design examples, not a standard e-commerce scope set.

If every feature shares one `full_access` scope, issuing tokens to a reporting app becomes hard to restrict. Conversely, creating a separate scope name per individual order usually makes administration overly complex; per-record relationships are better suited to API policies or dedicated authorization systems.

Separating sensitive permissions helps the IAM team review and grant access clearly. A read-only client does not need the refund-approval scope. Defaulting to full privileges when a client omits scope must also not happen accidentally; defaults must be documented and match permitted access levels.

When changing the meaning of an existing scope, review already-authorized clients. If `orders.read` initially only read shipping details but later exposes sensitive financial data, changing the implementation while keeping the name can expand permissions beyond what approvers intended. Manage changes, split scopes, or adjust approval workflows accordingly.

## 7. User Scopes and Workload Scopes

Scopes do not appear only in tokens involving interactive users. A scheduled service can also receive an access token with scopes granted to that client or workload itself.

In the example, the reporting app has two modes:

- User opens a report: issuance and access decisions evaluate an authorization context appropriate for the user.
- Nightly aggregation job: the workload is issued a set of permissions for automated tasks per separate configuration.

The API must distinguish both contexts per token contract and issuer. Never assume `sub` is always an employee ID, nor assume workload tokens can bypass tenant boundaries or sensitive privilege checks.

A scope named `reports.export` may be used in both cases, yet the data range and policy conditions can still differ. The IAM team should know which clients hold that scope, who owns each client, what task it was approved for, and when it should be reviewed.

A client's right to request a scope, user consent where applicable, and data access permission at the API are related conditions but not identical. A consent screen does not replace all business checks in the system.

## 8. Scope Changes Across the Token Lifecycle

For already-issued JWT access tokens, editing a role in the database does not automatically mutate the token's contents. Likewise, removing a scope from new issuance configuration does not prove old tokens can no longer be used.

For example, at 09:00 the reporting app receives a token with `orders.read`. At 09:10 the organization revokes read access from that client. If the API only validates an unexpired JWT and has no additional state check, determine precisely how long issued tokens will remain accepted. For changes to take effect sooner, appropriate revocation or re-evaluation design is required; one cannot merely edit claims in an admin UI and assume APIs know immediately.

Short token lifetimes, state lookups, caching, and revocation mechanisms create trade-offs between permission-change latency and availability. That is an architectural decision that must be documented. Not every API must call the authorization server on every request, but the limits of the chosen option must be understood.

When using refresh tokens, a refresh request must not add scopes not granted in the original grant; requesting additional permissions requires an appropriate authorization flow. Requesting a token with a narrower scope, when supported and permitted, also does not automatically revoke broader already-issued access tokens. Rules restricting scope in refresh requests are in [RFC 6749, Section 6](https://www.rfc-editor.org/rfc/rfc6749.html#section-6).

During incident response, operations teams must distinguish halting new token issuance, revoking refresh tokens, and invalidating existing access tokens. These three actions do not always take effect in the same way or at the same time.

## 9. Responding When Scope Is Missing

With Bearer tokens, distinguish invalid tokens from valid tokens lacking sufficient scope. RFC 6750 recommends HTTP 401 for `invalid_token` and HTTP 403 for `insufficient_scope`; the response may indicate the required scope. See [RFC 6750, Section 3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1).

Constructed example response when a client holds a read-only token and calls an order-creation endpoint:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.create"
Content-Length: 0
```

Scope errors are not solved by the client editing the JWT payload or attaching extra permission headers. The client must request the appropriate scope via the authorization server if permitted, or omit that capability.

If a token has sufficient scope but is not allowed to read a specific record, denial stems from resource policy rather than necessarily missing scope. Response design should also avoid unnecessarily disclosing the existence of data the caller is not permitted to view.

An ID token used for sign-in also does not become an access token just because it contains permission-like claims. The API must accept the right token type, audience, and validation rules under its contract; decoding a token is insufficient to trust its contents.

## 10. Scenarios to Verify

For the illustrative orders API, the following scenarios help evaluate enforcement of the scope contract:

| Scenario | Observable outcome |
|---|---|
| Valid token with `orders.read` for permitted data | Order read succeeds when all other conditions pass |
| Token with only `orders.read` calls create-order operation | Denied due to missing operation scope |
| Scope is `orders.readonly` | Does not pass exact check for `orders.read` |
| Token has right scope but wrong audience | Rejected during token validation step |
| Client requests two scopes but is granted only one | Features and API rely on the actually granted scope |
| Token has scope but data belongs to unpermitted tenant | Denied per data policy |
| Client modifies JWT to add scope | Token fails integrity verification |
| Scope claim missing per endpoint contract | Do not infer full access from token authentication alone |
| Client sends arbitrary scope parameter in business request | Does not grant additional permissions to the access token |
| Permission removed while old token still exists | Behavior matches designed revocation, caching, and lifetime |

Logs should record transaction ID, relevant issuer or client, operation, and denial reason sufficient for investigation. Do not log raw access tokens or refresh tokens. When correlation is needed, use an audit-safe identifier with controlled log access.

An operable scope contract requires specifying who defines permission names, which clients may request permissions, what tokens actually receive, and which API enforces them. Only when connected to data policy and token lifecycle does scope provide verifiable access boundaries in an IAM system.
