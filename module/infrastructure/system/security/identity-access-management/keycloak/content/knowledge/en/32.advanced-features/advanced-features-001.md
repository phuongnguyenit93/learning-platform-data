# Token Exchange and Restricting Audience or Permissions

When an API calls another API on behalf of a user, forwarding the original access token directly may expose more permissions than necessary. A token intended for the order service should not by default become a valid credential at the payment, reporting, and administration services.

Token exchange allows a client to request the authorization server to issue another token based on an existing token and an authorization policy. The security value of this mechanism depends on **who is allowed to exchange**, **under what context the input token is accepted**, **whom the output token is intended for**, and **which permissions are actually issued**.

This lesson focuses on designing audience and permission restrictions in Keycloak, independent of the programming language or framework of the services consuming the tokens.

## 1. Distinguishing Roles in an Exchange

An illustrative scenario:

```text
User → web application → Order API → Inventory API
                              │
                              │ sends token exchange request
                              ▼
                           Keycloak
                              │
                              └→ token intended for Inventory API
```

Roles to distinguish:

| Role | In the example | Responsibility |
|---|---|---|
| Represented subject | User | Holds the appropriate business permissions |
| Initial client | Web application | Obtains the token through an allowed flow |
| Requester client | Order API | Proves client identity and requests a token under policy |
| Authorization server | Keycloak | Validates the request and determines the contents of the new token |
| Target resource server | Inventory API | Verifies the token and enforces permissions on resources |

The Order API acts both as a resource server when receiving requests from the web app and as an OAuth client when requesting an exchange. Having both roles does not automatically make their permissions equivalent.

RFC 8693 defines the mechanism for requesting a new token at the token endpoint. `subject_token` represents the relevant subject; `audience` indicates the intended recipient, and `scope` specifies the requested scope. The specification defines the protocol, while trust and authorization decisions belong to the deployment policy. [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html).

## 2. Token Exchange Does Not Automatically Mean Downscoping

A dangerous assumption is that "once a token is exchanged, the new token always has fewer permissions." Token exchange is an issuance mechanism; the outcome depends on configuration and policy. The new token may have a different audience, different claims, or different permissions than the input token.

If the goal is to reduce permissions, that goal must be turned into enforced and tested conditions. For example:

```text
The output audience belongs to the approved target set for the requester client.

Output permissions serve only the operation required at the target.

If the user lacks the business permission, either the exchange or the target API must reject it.

Token exchange does not create an access path to another tenant.
```

A token with only a single audience can still carry too many permissions within that audience. A token with a scope named `read` can still contain an administrative role or be misinterpreted by an API. Reducing audiences and reducing permissions are two related but separate controls.

## 3. Distinguishing Keycloak Token Exchange Variants

Keycloak has different implementations and support capabilities depending on the version. Before configuring, determine whether you are using **Standard token exchange** or the **Legacy** mechanism, along with the supported roadmap and scope of use. Do not mix permission configuration examples from the two mechanisms.

With Standard V2 described in current documentation, the requester is a confidential client that must have exchange capability enabled and authenticate as a client; the internal flow uses an access token within the same realm. `audience` filters audiences that can be generated from the scope configuration rather than adding new targets on its own; `scope` may request optional scopes. Therefore, do not assume the output is a subset of the input. [Keycloak Token Exchange Guide](https://www.keycloak.org/securing-apps/token-exchange).

Toggle names, supported token types, conditions for accepting a subject token, and delegation-related capabilities may change. Lock the plan to the exact deployment version and check the corresponding guide before using an example in a real environment.

In particular, do not assume that internal token exchange capability also allows exchanging tokens from external issuers, exchanging into any protocol, or changing user identity arbitrarily. Each case must be evaluated as a separate trust boundary.

## 4. Audience and Permissions Answer Two Different Questions

### 4.1. Audience: Which Service Is the Token Presented To?

The `aud` claim represents the intended recipient of the token under the deployed contract. An API must verify its own audience along with other trust conditions.

Desired design example:

```text
Input token to the Order API:
  aud = order-api

Token used to call the Inventory API:
  aud = inventory-api
```

The Inventory API must reject a token intended only for the Order API. If every API only verifies the signature from the same issuer and ignores the audience, separating tokens by target will fail its security purpose.

Audience is a protocol-layer constraint; it does not replace business authorization checks. Holding a token intended for `inventory-api` does not automatically allow the user to delete inventory or view another tenant's data.

### 4.2. Scope, Roles, and Claims: What Is Allowed at the Target?

Systems may use scopes, client roles, realm roles, or other claims to represent permissions. Identify which conditions the target API enforces.

| Concept | Illustrative example | What to check |
|---|---|---|
| Audience | `inventory-api` | The API only accepts tokens intended for the right target |
| Business scope | `inventory.read` | Only the required operation is permitted |
| Client role | Inventory read role of the target client | No unexpected write or admin roles |
| Realm role | Shared business role | Not inadvertently treated as an admin permission by the API |
| Tenant claim | Contract-defined tenant identifier | Must be bound to the accessed resource |
| Profile attribute | Department or organization | Must not be trusted as a permission unless policy specifies |

OAuth `scope`, Keycloak client scopes, and role scope mappings are related concepts, not the same thing. Trace the issuance configuration all the way to the actual decision in the API, avoiding inferring permissions solely from a scope string.

### 4.3. Realm Roles or Non-Client-Scoped Data May Still Need Control

Do not treat audience filtering as a mechanism that automatically strips all unnecessary claims. After exchange, inspect all permission- and privacy-related data in the output token: shared roles, groups, tenant, and custom attributes.

If an API only needs inventory read access, carrying extra profile data or administrative groups can still be a design flaw even when the audience is correct.

## 5. Designing a Least-Privilege Policy

### 5.1. Using an Intersection Model as a Design Target

From a business perspective, you can state the requirement:

```text
Permitted rights at target
  ⊆ valid rights of the user
     ∩ rights permitted through the requester client
     ∩ rights accepted by the target
     ∩ rights needed for the current task
```

This is a design condition, not a default formula automatically enforced by every Keycloak configuration. Permission sets may be represented differently in input and output tokens; comparing them requires understanding business semantics, not just matching strings.

For example, `order-process` in one system might be mapped to `inventory.read` in another under an approved policy. Conversely, two scopes both named `read` may carry different meanings and resource scopes.

### 5.2. Applying Downscoping Policies When Needed

Keycloak includes the `downscope-assertion-grant-enforcer` policy executor in documented versions to restrict scopes during Standard token exchange. The guide also notes exceptions for certain required client scopes that do not appear in the scope string. Verify the exact version, configuration, and actual behavior before applying it. [Downscoping in the Server Administration Guide](https://www.keycloak.org/docs/26.6.4/server_admin/#_client_scopes_downscoping).

A scope-limiting mechanism still does not replace audience, effective role, tenant, and authorization checks at the resource server. After enabling the policy, include a test case that attempts to request an out-of-scope permission to prove it is rejected.

### 5.3. Restricting the Requester's Default Configuration

When building a requester client for exchange, review:

- Whether default client scopes emit unnecessary data or permissions.
- Which optional scopes are actually permitted for use.
- Whether role scope mappings are broader than required.
- Which mappers add audiences, roles, or sensitive attributes.
- Whether the client has unrelated administrative or service permissions.
- Who can modify this configuration and where change logs are retained.

A short `scope` parameter in the request does not guarantee minimal output if the default configuration remains broad.

## 6. Example Order-to-Inventory Flow

### 6.1. Business Requirements

User Lan is allowed to view inventory for tenant A, but not to modify inventory. The Order API needs to read inventory to display availability. It does not need to forward the original token to every internal service.

Desired design:

| Component | Requirement |
|---|---|
| Subject token | Valid for the Order API under the input policy |
| Requester | Client `order-api`, with restricted exchange capability |
| Target | Client representing `inventory-api` |
| Output permissions | Only the read permissions required under the contract |
| Tenant | Remains tenant A, checked by the target API against the resource |
| Lifetime | Short and appropriate for the task; verified from the actual token |
| Storage | Keep the token within required scope, do not log it |

This is a hypothetical model that must be translated into concrete configuration. A user's permission to view inventory must be proven by valid authorization data, not granted merely because the Order API sent an audience name.

### 6.2. Illustrative Request

The example below illustrates the request shape using placeholders and is not a command with directly runnable credentials:

```http
POST /realms/business/protocol/openid-connect/token HTTP/1.1
Host: login.example.test
Authorization: <AUTHENTICATION_OF_ORDER_API>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<SUBJECT_ACCESS_TOKEN>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=inventory-api&
scope=inventory.read
```

Values must be properly form-encoded; the client authentication method must match what is configured. Do not put real client secrets or subject tokens into shell history, shared files, or HTTP logs.

The parameters `grant_type`, `subject_token`, `subject_token_type`, `requested_token_type`, `audience`, and `scope` belong to the request model of RFC 8693. A parameter existing in the specification does not imply every product supports it or shares the same policy. [Token exchange request in RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html#section-2.1).

### 6.3. Output Must Be Verified

An **expected** summary for testing might look like:

```json
{
  "issuerMatchesTrustedRealm": true,
  "subjectMatchesExpectedUser": true,
  "audiences": ["inventory-api"],
  "allowedBusinessActions": ["inventory.read"],
  "unexpectedWriteOrAdminPermission": false,
  "tenantMatchesRequestedResource": true,
  "expirationWithinApprovedBound": true
}
```

This is a self-defined test report, not an actual token payload. Do not assume the request above automatically produces this exact result. Scope, mapper, role, and policy configurations must be verified to turn the expectation into reality.

If the exchange succeeds but the output contains additional audiences or permissions beyond what was requested, the test case still fails under the defined least-privilege policy.

## 7. Verification at the Target API

The Inventory API must perform at least the verification groups appropriate to its token and contract:

1. The token comes from a trusted issuer and its integrity is verified with the proper mechanism.
2. Signing algorithm and key source comply with policy.
3. Audience contains the target required by the API.
4. The token is still valid within the defined lifetime and clock skew tolerance.
5. Subject and identity context are interpreted correctly.
6. Scope/roles permit the specific operation.
7. Tenant, ownership, or resource conditions are satisfied.

A token with a valid signature does not prove the user has access to every object. For example, the `inventory.read` permission must still be combined with the constraint that the warehouse belongs to tenant A if that is the business model.

Do not use an ID token as an API access token just because it has a valid signature. Token type and intended use must match the contract.

## 8. Preventing a Client from Becoming an Unintended Privilege Bridge

### 8.1. Proving the Caller Is Authorized to Request Exchange

Client authentication and exchange authorization are two layers to evaluate. Knowing who a client is does not suffice to let it request tokens for every user and every target.

A policy should define:

- Which requesters are allowed to participate.
- Which subject tokens are accepted for that requester.
- Which audiences may be requested.
- Which scopes/permissions may be issued.
- Which token types, lifetimes, and contexts are permitted.
- Which cases must be rejected or require additional authentication.

Do not replace a hard-to-configure constraint with broad administrative rights or arbitrary impersonation capabilities. Doing so can open a much larger risk surface than the original API call problem.

### 8.2. Avoiding Confused Deputy

A service with strong privileges of its own can be abused if it accepts a user request and uses its own privileges to perform an operation the user is not permitted to perform.

Token exchange helps only if the policy and API preserve the binding among subject, requester, operation, and resource. If the Order API can exchange for a token with inventory write permission for any user merely because its service account is highly privileged, the design fails the goal of bounded delegation on behalf of the user.

Distinguish operations performed **on behalf of a user** from operations the **service performs under its own identity**. The two types have different audit and authorization models; do not pick whichever is easier to obtain a token for.

## 9. Delegation, Impersonation, and Subject Trail

In a service call chain, it is necessary to know which user is represented and which service is performing the action. Do not infer this entire chain from a single claim or solely from `sub`.

RFC 8693 distinguishes impersonation from delegation and describes `act` to represent the actor in a JWT when the corresponding model is used. Whether a specific token represents the actor depends on the implementation and policy. [Delegation and impersonation semantics](https://www.rfc-editor.org/rfc/rfc8693.html#section-1.1).

In Keycloak, confirm the capabilities of the exact mechanism and version. Do not assume parameters or claims described in the RFC will automatically appear simply by enabling token exchange.

If the application needs accountability, audit design can combine the user identity from the verified token, the service identity per contract, and an independent correlation ID. Do not log full tokens as evidence of the call chain.

## 10. Lifetime, Refresh, Caching, and Revocation

### 10.1. Setting Time Limits as a Testable Requirement

If policy requires the new token not to outlive a specific limit, document the condition explicitly and verify the actual `exp` for the version/configuration. Do not assume the output token lifetime is always capped by the subject token's expiration.

Do not invent a plausible-looking parameter name to request a lifetime if the protocol and Keycloak do not support it. Use documented mechanisms and verify the output.

### 10.2. Refresh Tokens Expand the Problem Space

A short-lived task typically only needs an appropriate access token. If refresh capability is also issued, examine storage, rotation, revocation, lifetime, and ongoing token issuance authority after the initial task.

Do not request refresh tokens out of habit when there is no clear need. Supported options must be confirmed against the exchange mechanism in use.

### 10.3. Caching Must Be Context-Bound

If caching exchanged tokens to reduce load, the cache key must distinguish every condition affecting authorization, such as subject, realm/issuer, requester, audience, scope, and tenant according to the design. Never cache a broad token and reuse it for another user.

Keep cache TTL within token validity and policy bounds, control access to cache memory/storage, and avoid logging tokens on cache hit/miss. Have a plan for when permissions or account status change.

### 10.4. Revoking the Original Token Is Not a Blanket Promise for All New Tokens

Do not assume revoking the input token or ending a session will cause all exchanged tokens to be immediately rejected at every API. Inspect the revocation chain, token types, sessions, and how resource servers verify tokens in the actual deployment.

In particular, an API verifying access tokens locally may continue accepting unexpired tokens according to its policy. If rapid access termination is required, design and rehearse the full corresponding mechanism.

## 11. Audience and Permission Test Matrix

| Case | Condition | Expected per sample policy |
|---|---|---|
| T01 | Valid requester, user has read permission, approved target | Output token has correct audience and least privilege |
| T02 | Invalid client credentials | Rejected |
| T03 | Client not permitted to exchange | Rejected |
| T04 | Subject token invalid, expired, or wrong source | Rejected by system verification |
| T05 | Subject token does not satisfy relationship with requester | Rejected |
| T06 | Requested audience out of scope | Out-of-policy access not issued |
| T07 | Requesting extra scope beyond downscoping limit | Rejected or excess not granted per defined contract; verify exact behavior |
| T08 | No audience sent | Inspect output to catch overly broad default audiences |
| T09 | Read-only permission attempting a write operation | Rejected by target API |
| T10 | Inventory-targeted token presented to another API | Other API rejects due to audience contract |
| T11 | Correct permission but wrong tenant/resource | Rejected |
| T12 | Composite role or group changes | Does not create excess out-of-policy permissions |
| T13 | Old/new token after revocation or expiration | Behavior matches verified lifecycle design |
| T14 | Sender-constrained token if used | Binding and proof of possession handled per supported capability |
| T15 | Exchange error, retry, or timeout | No token/secret logged, no fallback to broader permissions |

Do not use HTTP success status alone as a pass criterion. Inspect the verified token and the decision at the target API. A rejection case must also verify it was blocked for the right reason, or at least at the security boundary under test.

## 12. Observability Without Exposing Tokens

Useful fields when permitted by data policy:

- Timestamp, environment, realm, and requester.
- Requested audience and normalized outcome.
- Approved scope group or safe error category.
- Latency, failure rate, and retry count.
- Correlation ID independent of the token.
- Configuration change reference if rolling out changes.

Do not log the subject token, output token, refresh token, client authentication header, or raw request/response. Claims and user IDs can also be sensitive; retain only strictly needed fields with appropriate read access and retention limits.

Monitor changes to exchange permissions, scopes, mappers, and client authentication. A configuration tested safe today can gain broader permissions after a composite role or default scope change.

## 13. Pre-Production Design Checklist

- Exact version, token exchange mechanism, and supported scope are identified.
- Requester has a dedicated identity and only the capabilities it needs.
- Relationship among subject token, requester, and target is verified.
- Output audience is restricted and APIs actually validate audience.
- Scopes, roles, mappers, and tenant data yield the exact effective permissions.
- Least-privilege policy is enforced, not merely wished for in request parameters.
- Missing audience and over-privileged request cases have been tested.
- Lifetime, refresh, caching, and revocation behaviors are verified.
- API checks cover both allowed and forbidden operations.
- Logs and test artifacts contain no tokens or secrets.

Token exchange is useful when it produces a credential better suited for the next hop. Audience restricts where it can be used; authorization policies restrict actions; the target API protects specific resources. All three must work together for token exchange to genuinely reduce risk.