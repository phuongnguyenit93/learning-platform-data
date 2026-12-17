# Scopes and Application Permissions at the API

## Lesson Objectives

After this lesson, learners can explain how a service obtains an access token to call an API on its own behalf; distinguish application scopes from user permissions; design scopes according to the principle of least privilege; understand that the API must verify the token and check permissions at the resource level; and protect workload identity, credentials, and access tokens in machine-to-machine (M2M) communication.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and explores authorization code, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and defenses against attacks across web, mobile, and service applications. The content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## What is machine-to-machine?

In machine-to-machine communication, an application or workload calls another service's API without a user directly interacting in each request. For example:

- An invoicing service calls an inventory API to check stock levels.
- A sync job sends data from an HR system to a reporting system.
- A background worker calls a storage API to upload processed files.
- A payment service requests a ledger service to create journal entries.

In these cases, the principal being authorized is **the application/workload calling the API**. OAuth 2.0 typically uses the Client Credentials Grant to issue an access token to the client itself, not representing a user.

This differs from user-involved authorization flows. In the Authorization Code Flow, the user signs in and grants permission for the client to act within the delegated scope. In the Client Credentials Grant, the client authenticates itself with the authorization server and requests pre-approved application permissions. There is no user login step or interactive consent on each token acquisition.

## Client Credentials Grant and application scopes

OAuth 2.0 defines the Client Credentials Grant for confidential clients. The client authenticates at the token endpoint using a registered method, then requests an access token with grant type `client_credentials`.

Example request using HTTP Basic for client authentication:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoices.read+inventory.read
```

`BASE64_ENCODED_CLIENT_CREDENTIALS` is only a placeholder for properly encoded credentials; never place real secrets in examples, source code, or logs. The client may use another authentication method if supported by the authorization server and registered, such as `private_key_jwt` or mutual TLS.

In the request above:

- `client_id` identifies the client registered with the authorization server.
- Client authentication proves that the workload calling the token endpoint controls the client's credentials.
- `grant_type=client_credentials` requests a token for the client itself.
- `scope` lists the application permissions the client wants to request; the authorization server decides which permissions are granted.

Scopes are strings whose meaning is agreed upon by the authorization server and resource server. For example, `invoices.read`, `inventory.read`, or `inventory.reserve` can represent different capabilities. Scope names carry no inherent security meaning if the API does not define and enforce them consistently.

Example token response:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "invoices.read inventory.read"
}
```

The illustrative response contains an access token valid for 600 seconds and two granted scopes. The authorization server may grant fewer scopes than requested; the client must read the actual granted permissions from the response or according to the agreed token mechanism, and must not assume every requested scope is fully approved.

With the Client Credentials Grant, the client typically acquires a new access token by re-authenticating when the token expires. Per OAuth 2.0, the authorization server should not issue a refresh token for this grant; workloads should not assume a refresh token is present. If a provider offers a custom extension, understand its lifecycle and risks clearly.

## Application scopes are not user permissions

A scope in M2M describes capabilities that the client is allowed to request when calling an API. It does not assert that a specific user has signed in, consented, or performed an action.

| Attribute | M2M / Client Credentials | User-involved flow |
|---|---|---|
| Primary principal | Client/workload. | User, typically along with the client representing them. |
| Source of permission | Client registration, organizational policy, and authorization server configuration. | User grant/consent combined with application and organizational policy. |
| Scope meaning | API capabilities granted to the application. | Range of actions the client is permitted to perform on behalf of the user. |
| Interactive user login? | No, on each token acquisition. | Yes, during initial authentication/authorization or when re-authentication is required. |
| What the API needs to know | Which service is calling and which application permissions are granted. | Which user is acting, which client represents them, and which permissions apply. |

For example, `invoices.read` granted to `reporting-worker` allows the workload to call the invoice reading function within the defined scope. It does not mean a specific employee consented to the worker reading all of their invoices. If the API needs to perform actions on behalf of a user, an appropriate authorization model with user context must be used.

Do not spoof user identity by placing an arbitrary email, username, or `user_id` into the request body. The API must derive workload identity from the verified token and only use a user identity when backed by separate delegation evidence.

## Designing scopes under the principle of least privilege

A scope should describe a clearly bounded capability, granular enough to grant only what each client needs. Avoid overly broad scopes such as `admin`, `all`, or `system.full_access` unless there is a tightly controlled special use case.

Design examples:

| Scope | Permitted capability | Example client needing it |
|---|---|---|
| `inventory.read` | Read inventory data. | Inventory reporting worker. |
| `inventory.reserve` | Create stock reservation requests. | Order processing service. |
| `invoices.read` | Read accessible invoices. | Reporting service. |
| `invoices.issue` | Issue invoices. | Invoicing service. |
| `ledger.entries.create` | Create journal entries in the ledger. | Approved payment service. |

When designing scopes, determine:

1. Which API/resource server owns the scope and is responsible for checking it.
2. Which specific actions are permitted: read-only, create, update, or delete.
3. Which clients/workloads actually need that action.
4. Accompanying tenant, organization, resource type, or business boundary limits.
5. Which authority approves scope assignment and how it is revoked when no longer needed.

Scopes should have stable names, documentation, owners, and tests. Do not use a single scope for multiple actions with different risk levels if the API cannot distinguish them.

### Broad scopes vs. narrow scopes

Suppose a worker only needs to read inventory to generate reports. If granted `inventory.admin`, the worker could update or delete data even though it does not need to. If granted only `inventory.read`, the blast radius if credentials are leaked is smaller.

Least privilege must be enforced at both layers:

- **Token issuance:** the authorization server issues only the scopes needed by the client.
- **API enforcement:** the resource server checks scopes and policies on each request, never assuming that obtaining a token means every action is allowed.

Do not let the client decide its actual scopes. The client only requests; the authorization server grants according to policy. The API only accepts permissions that were granted and belong to that API's own resources.

## Scope, application role, and permission

Systems may use the concepts of scope, application role, and permission. They are related but not synonymous:

| Concept | Role | Example |
|---|---|---|
| OAuth scope | Limits API capabilities granted to the token/client. | `invoices.read`. |
| Application role | Group of permissions or role assigned to a workload/client. | `billing-processor`. |
| Permission | Specific action on a resource type. | `invoice.read`, `invoice.issue`. |
| Policy | Rules deciding whether an action is allowed in a specific context. | Process only invoices belonging to the configured tenant and in a valid state. |

A role may map to multiple permissions; a scope may cover one or a group of API operations by design. A resource server can check scope first, then verify internal permissions and policies to constrain resources, tenants, states, or quotas.

Claim names carrying roles/permissions in access tokens are not uniformly standardized across all providers. Some use `roles`, `groups`, `permissions`, `scope`, or `scp`. The API must rely on the token contract with the trusted issuer, rather than inferring meaning solely from a claim name.

## Which resource server is the access token for?

An access token must be issued for the right API/resource server. The API must verify that the token has the matching intended audience. A token with a valid signature whose `aud` is intended for another API must be rejected.

Architecture example:

```text
reporting-worker
      |
      | Client Credentials: inventory.read
      v
Authorization Server
      |
      | Access token for Inventory API
      v
Inventory API
      |
      | Verify issuer, audience, expiry, token, and scope
      v
Inventory data
```

If a workload calls multiple APIs, it should not default to using a single broad-permission access token for all of them. Issue separate tokens per resource/audience or follow a system-supported resource indicator / token exchange mechanism. This limits the impact if a token is exposed.

## The API must verify tokens and enforce permissions

The resource server must not trust a client simply because the client authenticated successfully at the token endpoint. Every request arriving at the API must be verified independently.

For JWT access tokens, the API must verify at a minimum:

- Signature using the appropriate key obtained from the trusted issuer, under an allowed algorithm.
- `iss` matches the configured authorization server.
- `aud` contains the exact resource server/API.
- `exp` has not expired; handle `nbf` and clock skew according to policy.
- Token type and security claims match the token profile/contract in use.
- Scopes or application permissions are sufficient for the endpoint/action being called.

Do not merely decode a JWT and trust its payload. Decoding does not verify the signature. Do not accept `alg=none`, do not allow the token to dynamically select arbitrary key sources, and do not skip audience validation.

For opaque access tokens, the API can use an introspection endpoint or a verification mechanism provided by the authorization server. When using introspection, authenticate the resource server to the endpoint and check the `active` status, audience/resource, scope, expiration, and client metadata per contract.

After verifying the token, the API continues checking business policies. For example, `invoices.read` may allow calling the read-invoices endpoint, yet the API still needs to restrict results to invoices belonging to the tenant the client is authorized for. Scopes do not replace object-level permission checks.

## Complete M2M flow

```mermaid
sequenceDiagram
    participant W as Workload A
    participant AS as Authorization Server
    participant API as Resource Server B
    W->>AS: POST /token, client authentication, grant_type=client_credentials, scope
    AS->>AS: Verify client and issuance policy
    AS-->>W: Access token with granted scopes
    W->>API: Request + Bearer access token
    API->>API: Verify token, issuer, audience, expiration
    API->>API: Check scope and resource policy
    alt Allowed
        API-->>W: API result
    else Denied
        API-->>W: Appropriate 401 or 403
    end
```

Steps:

1. Register the client/workload at the authorization server and configure its authentication method.
2. Assign minimal application scopes according to the workload's responsibilities.
3. The workload retrieves credentials from a secret manager, certificate store, or workload identity platform.
4. The workload authenticates at the token endpoint and requests the Client Credentials Grant.
5. The authorization server validates the client, status, authentication method, and issuance policy.
6. The authorization server issues an access token with the actual granted permissions and appropriate audience.
7. The workload sends the token to the API over HTTPS in the Bearer header.
8. The API verifies the token, checks scopes, client identity, and resource-level policy.
9. The API returns the result or rejects the request; the event is audited without leaking the token.

## Distinguishing 401 and 403

APIs should distinguish token verification failures from insufficient-permission errors:

| Response | Common meaning | Workload action |
|---|---|---|
| `401 Unauthorized` | Missing token or invalid, expired, wrong issuer/audience token. | Obtain a new valid token or fix configuration; do not loop indefinitely. |
| `403 Forbidden` | Token is accepted, but scope/policy does not permit the action. | Do not retry with the same token; request a permission change through an approval workflow if the need is valid. |
| `429 Too Many Requests` | API rate limit reached. | Respect `Retry-After`, apply backoff, and limit concurrency. |
| `5xx` | API encountered a server-side error. | Perform bounded retries with appropriate idempotency; do not automatically escalate scopes. |

Do not handle `403` by automatically requesting higher scopes. Granting permissions must have an owner and approval, especially for scopes that can modify data or initiate transactions.

## Client identity and workload identity

`client_id` identifies the client registered at the authorization server. However, in large systems, it is necessary to know which actual workload is using that client. If multiple services share one credential, the API and audit logs struggle to distinguish callers and revoke individual workloads.

Recommendations:

- Issue separate clients for services or workloads with different trust boundaries.
- Do not share a single secret across multiple applications, environments, or tenants.
- Bind credentials to the deployment platform's workload identity when possible.
- Audit by client/workload reference, API, action, resource, and outcome.
- Have a dedicated revocation procedure when a workload is decommissioned or compromised.

The Client Credentials Grant uses client authentication to prove the client. If supported by the environment, use credentials with stronger binding than a shared secret, such as mTLS certificates or `private_key_jwt`. Some workload identity architectures also allow workloads to obtain short-lived credentials from a trusted platform, reducing static secret distribution.

## Protecting access tokens and M2M credentials

A Bearer access token can be used by anyone holding it. If leaked, an attacker can call APIs within the token's scope while it remains valid. Protection must cover both client credentials and issued tokens.

### Client credentials

- Store secrets/private keys in a secret manager or appropriate key management system.
- Do not embed secrets in source code, container images, frontend variables, or public configuration files.
- Restrict read permissions per workload; separate dev, staging, and production.
- Rotate credentials, revoke immediately upon suspected exposure, and monitor for anomalous usage.
- For private keys, prefer hardware-backed or non-exportable key stores when supported by the platform.

### Access tokens

- Transmit only over HTTPS and use only for the intended audience/resource.
- Store in memory or an appropriate secret store; never write tokens to logs, traces, URLs, or metrics.
- Use short lifetimes suited to risk and operational load.
- Do not share tokens between services unless there is a clear requirement and well-defined constraints.
- Have a procedure for exposed tokens: revoke grants/credentials, block the client, rotate keys, and investigate impact scope.

### Reducing replay risk

TLS protects tokens in transit, but does not stop tokens from being stolen from logs, memory, or compromised hosts. For sensitive APIs, consider sender-constrained access tokens such as mTLS or DPoP if supported by both the authorization server and resource server. These mechanisms require the client to prove possession of the corresponding key/certificate, reducing the ability for another party to reuse the token.

## Revoking permissions and client lifecycle

When a workload changes responsibilities, is decommissioned, or is compromised, permissions must be revoked at the client/grant level and APIs must recognize the change in a timely manner.

Measures:

1. Revoke or disable the client credentials at the authorization server.
2. Revoke grants or application permissions no longer needed.
3. If a revocation endpoint is available, revoke related tokens via the supported mechanism.
4. For self-contained JWTs, recognize that the API may continue accepting tokens until `exp` without additional status checks; use short lifetimes, introspection, denylists, or an appropriate revocation mechanism per requirements.
5. Remove credentials and secrets from decommissioned workloads.
6. Inspect audit logs and review permissions of remaining clients.

Do not confuse revoking a client secret with immediately invalidating all issued access tokens. Validity of existing tokens depends on how the resource server checks status and on token design. A clear plan is needed for the window between revocation and when the API stops accepting tokens.

## M2M does not use ID tokens to call APIs

The Client Credentials Grant is an OAuth 2.0 flow for applications, not an OIDC user login flow. In normal cases:

- The client requests an access token with `grant_type=client_credentials`.
- The `openid` scope is not needed because no OIDC user authentication request is performed.
- No ID token exists to prove user sign-in.
- The API uses the access token to verify the client/workload's permissions.

Do not send an ID token to a resource API in place of an access token. Do not use profile claims like `email`, `name`, or `sub` from an arbitrary token to infer the user performing an action. If business logic needs to trace actions to a user, use an appropriate delegated authorization flow or a system-supported token exchange/on-behalf-of mechanism with explicitly verified user context.

## Example: invoicing service calling the inventory API

A `billing-worker` needs to read inventory to check items before issuing an invoice. The worker only needs the `inventory.read` permission, not inventory updates or system administration.

Design:

1. Register `billing-worker` as a dedicated confidential client.
2. Assign the `inventory.read` scope and the Inventory API audience.
3. Store credentials in a secret manager or use workload identity/mTLS if available.
4. The worker obtains a token via the Client Credentials Grant.
5. The worker calls `GET /inventory/items/{itemId}` with the access token.
6. The Inventory API verifies issuer, audience, signature/status, expiration, and scope.
7. The API additionally checks the tenant, item, and data scope that `billing-worker` is permitted to read.
8. The API returns the data or rejects the request if the client accesses out of bounds.

If the worker later needs to reserve stock, the permission governance team reviews granting `inventory.reserve` after business justification and approval. Never auto-grant new scopes just because the API returned `403`.

## Common design mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Using one client credential for multiple services | Hard to attribute responsibility and revoke individually; compromise of one service affects others. | Separate clients/workloads along trust boundaries. |
| Granting `admin` or `all` scope to a read-only worker | Increases blast radius if token is leaked. | Design narrow scopes per action and API. |
| Treating M2M scopes as user consent | Misattributes the principal and authorization semantics. | Distinguish application permissions from user delegated permissions. |
| API only decodes the JWT | Forged tokens or tokens meant for other APIs may be accepted. | Verify signature, issuer, audience, expiration, and permissions. |
| Skipping audience validation | Tokens valid for another service can be misused. | Accept only tokens intended for the current API. |
| Reusing one access token across unrelated APIs | Broad impact if the token is compromised. | Issue tokens per resource/audience and required permissions. |
| Treating `403` as a reason to automatically request higher scopes | Workloads could escalate privileges outside approval workflows. | Stop the request and follow controlled permission provisioning. |
| Logging tokens or client secrets | Credentials exposed via observability systems. | Redact sensitive headers/bodies and control log access. |
| Assuming revoking a secret immediately invalidates existing tokens | APIs may keep accepting JWTs until expiration. | Design clear TTLs, introspection, and revocation processes. |
| Using Client Credentials to simulate user actions | Audits and authorization do not reflect the true principal. | Use a delegated flow or appropriate on-behalf-of mechanism. |

## M2M implementation checklist

- Is the client defined as a confidential workload with its own identity?
- Is the Client Credentials Grant appropriate for the workload acting on its own behalf?
- Are scopes narrow, owned, and approved based on actual need?
- Does the authorization server issue the correct audience/resource for the target API?
- Does the API verify the signature or introspection, issuer, audience, expiration, and token status?
- Does the API check scopes and policies on specific tenants/resources?
- Are credentials stored in a secret manager or secure workload identity mechanism?
- Do tokens have appropriate lifetimes, avoid logs, and stay restricted to granted resources?
- Are rotation, revocation, and compromised-workload response procedures in place?
- Do audit logs distinguish client/workload, API, action, and outcome?
- If acting on behalf of a user is needed, does the system use delegated authorization instead of spoofing users with arbitrary data?

## Self-check questions

1. When is the Client Credentials Grant appropriate, and why does it not represent a user?
2. Whose permissions does the `inventory.read` scope represent in M2M?
3. What responsibilities do the authorization server and resource server have in issuing and enforcing scopes?
4. Why can an access token with a valid signature still be rejected by an API due to an unsuitable audience?
5. How do scopes differ from application roles, permissions, and policies?
6. Why must an API check tenant/resource after checking scopes?
7. Why does revoking a client secret not necessarily invalidate all already-issued JWT access tokens immediately?
8. When is delegated authorization needed instead of the Client Credentials Grant?

In machine-to-machine architecture, grant each workload its own identity and just-enough scopes, issue access tokens for the right API, and let the resource server verify tokens and enforce resource-level policies. Scopes describe application capabilities; they do not replace user identity, consent, or business conditions required for a specific action.
