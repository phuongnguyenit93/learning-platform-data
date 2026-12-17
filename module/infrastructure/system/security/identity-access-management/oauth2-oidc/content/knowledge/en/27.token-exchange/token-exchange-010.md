# Distinguishing Token Exchange from Login, Account Linking, and Session Issuance

OAuth 2.0 Token Exchange, standardized in RFC 8693, allows a client to send an existing token to an authorization server (AS) to receive another token suitable for a downstream resource, audience, or usage context. This mechanism is commonly used when a service needs to call a backend service on behalf of a user, or when the initial token is not intended for the target API. Token Exchange changes the form or scope of a token according to AS policy; it does not by itself interactively authenticate a user, link two accounts, or create an application login session.

Three concepts frequently confused with it are authentication (login), account linking, and session issuance. Login verifies the user; account linking associates an external identity with an internal account after proving control; session issuance creates local login state for the application. Token Exchange handles converting tokens within a trust boundary authorized by the AS. A system may use these mechanisms together, but they must never be treated as a single operation.

## 1. Four Operations with Different Purposes

| Operation | Primary question | Typical input | Result | Does it interactively authenticate a user? |
|---|---|---|---|---|
| Token Exchange | Can an existing token be exchanged for one suited to another resource/context? | Subject token, optionally actor token, requested resource/audience and scope. | New token issued by AS per policy. | No. AS evaluates incoming tokens and exchange permissions; does not inherently perform interactive login. |
| Login/authentication | Who is logging in and to what assurance level did they prove identity? | Authorization Code Flow, OIDC Authentication Request, credentials, or other authentication method. | Authentication result; with OIDC, typically an ID token. | Yes, depending on the flow and OP SSO state. |
| Account linking | Which external identity belongs to which internal account? | Verified identities, proof of control over both accounts, and linking decision. | Link record between internal account and external `(iss, sub)`. | Usually requires explicit authentication/authorization for both sides. |
| Session issuance | Should the app create a local login session for the user? | Verified authentication result, internal identity, and session policy. | Cookie/session ID or server-side session state. | Does not necessarily re-authenticate; must rely on a valid authentication result and session policy. |

Token Exchange can occur while a user is already logged in with an active application session. A successful token exchange does not mean the user just logged in again, consented to link accounts, or was issued a new session.

## 2. What Problem Does Token Exchange Solve?

Suppose a user logs in to an application and receives an access token with audience `orders-api`. The orders API needs to call `shipping-api` to create a shipment. If `shipping-api` does not accept tokens intended for `orders-api`, the orders API should not forward the original token unchanged and expect the downstream service to interpret it.

Instead, the orders API can ask the AS to exchange the incoming token for a token targeting `shipping-api`, with a minimal scope such as `shipment.create`. The AS verifies the incoming token, the requesting client, the actor if any, the resource/audience, and the delegation policy. If permitted, the AS issues a new token to call the exact target API.

The new token may:

- Have a different audience/resource than the incoming token.
- Have a narrower scope matched to the downstream service's exact operation.
- Retain the original user subject while representing the service acting on their behalf.
- Have a shorter lifetime or other constraints per AS policy.
- Use a format or token type supported by the target system.

Token Exchange is not a tool to bypass audience validation, self-escalate privileges, or turn an untrusted token into a valid one. The AS must issue a new token only when the incoming tokens and exchange request satisfy configured policies.

## 3. Subject Token, Actor Token, and Requested Token Type

RFC 8693 distinguishes the core components:

| Component | Meaning | Question to answer |
|---|---|---|
| `subject_token` | Token representing the subject toward whom the exchange request is directed, typically a user or workload. | Who is the token about? |
| `subject_token_type` | URI identifying the token type of `subject_token`. | What format/type is the incoming token? |
| `actor_token` | Token representing the actor acting on behalf of the subject, if any. | Who is acting on behalf of the subject? |
| `actor_token_type` | URI identifying the token type of the actor token; required when `actor_token` is present. | What type is the actor token? |
| `requested_token_type` | Type of token the client wants the AS to issue. | Which output token type does the client need? |
| `resource` / `audience` | Resource or audience the output token is directed to, if supported by the AS. | Where will the new token be used? |
| `scope` | Permission scope the client requests for the output token. | Which permissions does the new token need? |

Token types are represented by URIs from the OAuth Token Exchange registry. For example, access tokens commonly use `urn:ietf:params:oauth:token-type:access_token`; JWTs can use `urn:ietf:params:oauth:token-type:jwt`; ID tokens have their own token type. The AS determines which input types are accepted and which output types can be issued.

`subject_token` and `actor_token` are not two names for the same token. The subject is the entity on whose behalf access is exercised; the actor is the component performing the action. A request might not need an actor token if policy does not require representing a separate actor, but if `actor_token` is sent, the corresponding `actor_token_type` must be declared.

## 4. Token Exchange Request and Response

The client sends a request to the token endpoint using the grant type defined in RFC 8693:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_CREDENTIALS

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=SUBJECT_ACCESS_TOKEN&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
actor_token=SERVICE_A_TOKEN&
actor_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https%3A%2F%2Fshipping.example.com%2F&
scope=shipment.create
```

This is an illustrative example. Confidential clients must authenticate using their registered method. Sending `actor_token` does not replace client authentication: client authentication identifies the application calling the token endpoint; the actor token provides information about the actor within the authorization context. Public clients must never embed shared secrets in the application to masquerade as confidential clients.

The AS verifies the incoming tokens, token types, issuer, audience, expiration, status, client, exchange permissions, actor, and requested resource/scope. If approved, the AS returns a new token per the RFC 8693 token response, where `issued_token_type` indicates the type of token issued.

Example response:

```json
{
  "access_token": "EXCHANGED_ACCESS_TOKEN",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "shipment.create"
}
```

The client must use the new token according to its actual issued token type, audience, and scope. Do not assume the output token is always a JWT, always carries the same subject, or is permitted to be sent to any API. If the AS omits `scope` or applies specific rules, the client must interpret them per the contract and applicable specifications; resource servers still verify tokens independently.

## 5. Subject, Actor, and Delegation vs. Impersonation

Token Exchange can support two common contexts:

- **Delegation:** a service performs an action on behalf of a user while preserving information distinguishing the user (subject) and the service (actor). Policy can restrict the actor to performing only certain actions for the subject.
- **Impersonation:** the output token represents the entity as if the request came directly from the subject, while actor information may not be fully represented in the output token. This mechanism carries higher risk because downstream systems may struggle to tell a direct user apart from a service simulating the user's permissions.

Example: user `user-42` asks the orders API to create a shipment. `orders-api` is the actor; the user remains the subject. The AS can issue a token for `shipping-api` carrying subject `user-42` and an actor claim for `orders-api`, per the agreed profile and policy.

Some JWT profiles include the `act` claim to represent the actor and the `may_act` claim to express an actor permitted to act on behalf of a subject per AS conventions. These claims are meaningful only when issuer, format, and policy are agreed upon; the RS must not infer permissions merely from the appearance of a claim named `act` or `may_act`.

To avoid confusion:

| Attribute | Subject | Actor |
|---|---|---|
| Role | User/workload on whose behalf permissions are exercised. | Service/client performing the action. |
| Example | `user-42` | `orders-api` |
| Policy concern | Does the subject have permission on the resource and action? | Is the actor allowed to act on behalf of the subject and within what scope? |
| Audit | Who is the principal holding/represented by the permissions? | Which component actually called the service? |

Do not use Token Exchange to conceal the actor or lose audit trails. For sensitive actions, downstream services need to know both subject and actor and verify the delegation relationship per policy.

## 6. Token Exchange Is Not OIDC Login

An OIDC Authentication Flow answers who the user is and whether they were authenticated as required. In the Authorization Code Flow, the client redirects the user to the OP, the user authenticates or uses an SSO session, the OP returns an authorization code, and the client exchanges the code for tokens. The ID token is an authentication result intended for the OIDC client; the client must verify its signature, issuer, audience, expiration, and claims such as `nonce`/`auth_time` when applicable.

Token Exchange starts from an already-obtained token. The client sends a subject token to the AS to request a new token per policy. It does not open a login screen, require the user to enter credentials, or produce proof that the user just performed interactive authentication.

Examples of the distinction:

| Scenario | Suitable mechanism |
|---|---|
| User opens the app for the first time and needs to log in. | OIDC Authorization Code Flow with PKCE; SSO may apply if an OP session is active. |
| API A needs to call API B with limited permissions of a logged-in user. | Token Exchange if supported by AS and permitted by delegation policy. |
| User needs to re-authenticate before changing email or approving a transaction. | OIDC reauthentication/step-up per policy, e.g., `max_age`, `auth_time`, `acr`, or `amr`; not just refreshing/exchanging tokens. |
| API needs a token tailored to the downstream service's audience. | Token Exchange or an appropriate token issuance mechanism supported by AS. |

A valid incoming token does not prove the user authenticated recently. If business logic requires high assurance or recent authentication at the time of an operation, the AS/RP must check authentication context per OIDC and separate policies.

## 7. Token Exchange Is Not Account Linking

Account linking is the process of associating an identity from an external OP/IdP with an internal account. For example, a user already has an account in the application and wants to link an additional login identity from another provider.

An account linking workflow requires:

1. The user is logged in and proves control over the existing internal account.
2. The application initiates a separate authorization flow with the external OP.
3. The application verifies the external OP's OIDC result, including issuer, audience, signature, expiration, and required claims.
4. The application extracts the external identifier using the verified `(iss, sub)` pair.
5. The user explicitly confirms linking, and the application checks that the identity is not already attached to another account per policy.
6. The application writes an audited link record and supports unlinking through a secure workflow.

Token Exchange does not prove two identities belong to the same person and does not create an account link record. An AS can exchange a token from one issuer for a token targeting another resource, but that does not mean the application is permitted to merge internal accounts based on the new token.

Do not link accounts merely because two tokens share the same email or username. Emails can change, be unverified, be reused, or carry different semantics across issuers. Use `(iss, sub)` as the external identity key and require the user to prove control over both the current account and the new identity. For high-risk linking operations, require re-authentication and notify the user.

## 8. Token Exchange Does Not Automatically Issue an Application Session

An application session is login state managed by the RP/backend, typically backed by a session cookie or session ID. It has its own lifecycle including idle timeout, absolute timeout, logout, and re-authentication.

Token Exchange returns tokens to a client or service per AS policy. It does not create browser session cookies, rotate session IDs, or update user activity timestamps. If a backend receives a token exchange response, it can store the token to call the target API; that does not mean creating a new login session for the user interface.

If the application needs to create a session, it must rely on a separate authentication flow and session policy. For instance, after an OIDC client verifies a valid ID token and maps the subject to an internal account, the application can create a local session. A session should not be created merely because a token exchange request succeeded, especially if the subject token is a service token or does not represent an interactive user.

Similarly, both the refresh token grant and Token Exchange can issue new tokens without proving the user is active. Do not use background refreshes/exchanges to reset idle timeouts or extend application sessions outside policy.

## 9. Usage Scenarios and Trust Boundaries

### API Calling API on Behalf of a User

```mermaid
sequenceDiagram
    participant U as User
    participant C as Web/Mobile Client
    participant AS as Authorization Server
    participant A as Orders API
    participant B as Shipping API
    U->>C: OIDC Login
    C->>AS: Authorization Code + PKCE
    AS-->>C: ID token and access token for Orders API
    C->>A: Request with access token audience=orders-api
    A->>AS: Token Exchange (subject token, actor context, audience=shipping-api)
    AS->>AS: Check grant, actor, scope, and resource policy
    AS-->>A: New token audience=shipping-api, scope=shipment.create
    A->>B: Call API with new token
    B->>B: Verify token and policy
    B-->>A: Shipment creation result
    A-->>C: Business result
```

In the diagram, OIDC login happens first; Token Exchange occurs only when Orders API needs a token intended for Shipping API. Shipping API must still verify the new token, audience, scope, lifetime, and actor/subject per contract.

### Converting Tokens Across Trust Domains

Token Exchange can be used to convert a token from an AS-trusted issuer or format into an internal token. The AS must verify the incoming issuer, token type, audience, subject, and federation policy. Never accept tokens from arbitrary issuers or tokens sent over untrusted channels merely because they can be parsed.

### Workloads and Background Services

A workload can use Token Exchange to obtain a token for a downstream resource without carrying a user token when the business logic is not acting on behalf of a user. If the task is machine-to-machine, client credentials or workload identity may be more appropriate. Do not attach a fake user subject to a service token just to pass API checks.

### Constraining Resource and Scope

The AS must restrict output resource/audience and scope. The new token should carry only the permissions needed for the target service. If the client requests scopes outside the grant or the actor is not allowed to represent the subject, the AS must reject it. Never use Token Exchange as a privilege escalation mechanism or to turn a token for API A into an administrative token for API B.

## 10. Security, Errors, and Implementation Checklist

Token Exchange introduces an additional token issuance path, requiring strict controls:

- **Incoming token verification:** check signature or introspection, issuer, audience, expiration, status, and token type per contract.
- **Client authentication:** accurately identify the client calling the token endpoint; never confuse client authentication with actor token.
- **Subject/actor constraints:** determine whether the actor is permitted to act on behalf of the subject; never trust an actor self-declared in the request body.
- **Audience/resource:** issue tokens only for the target API; never issue tokens with broader audiences than needed.
- **Scope:** grant only permissions permitted by grant and policy; prefer minimum scope.
- **Delegation chain:** limit depth, origin, and lifetime of actor/delegation chains; never let a service forward permissions indefinitely.
- **Token lifetime:** exchanged tokens should have lifetimes suited to the task; avoid long-lived downstream tokens.
- **Replay and leakage:** protect subject/actor tokens; never write tokens to logs, URLs, traces, or telemetry.
- **Auditing:** record client, subject, actor, resource, scope, outcome, and correlation ID; never store raw tokens.
- **Revocation:** define how output tokens are invalidated when the associated grant, subject, actor, or session is revoked.

Common errors include `invalid_request` when required parameters are missing or the request is malformed; `invalid_client` when client authentication fails; `invalid_grant` when subject/actor tokens are invalid or disallowed; `invalid_scope` when requested scopes are not permitted; and AS-specific resource/policy errors. Clients must distinguish configuration errors, expired tokens, policy denials, and transient failures; never retry indefinitely or weaken checks to make requests succeed.

Pre-deployment checklist:

1. Clearly confirm the use case is exchanging tokens for a downstream resource, not login, account linking, or session issuance.
2. AS supports RFC 8693 or the corresponding Token Exchange profile; clients and resource servers understand the exact token types.
3. `subject_token` and `subject_token_type` come from trusted sources; incoming tokens are fully verified.
4. If `actor_token` is present, `actor_token_type` is sent accurately and the actor is allowed by policy.
5. Client authentication at the token endpoint is performed independently of actor assertions.
6. Output `resource`/`audience` and scope are restricted strictly to the target API and required operations.
7. Subject, actor, delegation, or impersonation are clearly distinguished; downstream knows which identity is the user and which is the service.
8. Do not treat a successful token exchange as proof that the user just logged in or re-authenticated.
9. Account linking requires separate verification of both identities, uses `(iss, sub)`, and requires explicit consent; never auto-merge by email.
10. Application sessions have their own lifecycle; background token exchange/refresh does not reset idle timeout.
11. Output tokens have appropriate lifetime, revocation, and sender constraints; never log tokens.
12. Audits and tests cover wrong issuer/audience/type tokens, unauthorized actors, over-privileged scopes, delegation chains, and replay.

Token Exchange is a mechanism to convert tokens under authorization server policy so a client or service obtains a token suited to the next resource. Login verifies the user; account linking associates identities after proving control; session issuance creates local login state. Keeping clear boundaries among these four operations lets systems delegate across services without inadvertently turning token exchange into login, account merging, or unintended session issuance.
