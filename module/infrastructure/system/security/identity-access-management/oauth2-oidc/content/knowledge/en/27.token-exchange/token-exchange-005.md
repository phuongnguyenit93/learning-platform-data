# Restricting Permissions Across Service Tiers

In a multi-service system, requests typically pass through multiple tiers: an application calls an API gateway, the gateway calls the Order service, Order calls the Billing service, and Billing calls Ledger or a payment service. If every tier forwards the original access token unchanged, downstream services may receive credentials issued for an earlier tier, carrying an overly broad audience or containing scopes larger than actually needed. This increases the risk of token misuse and allows a compromised service to reach deeper into the system.

**Restricting permissions across service tiers** means that each time one service calls the next, the credential used must accurately reflect the identity, role, target resource, and minimum permissions needed for that hop. OAuth 2.0 Token Exchange (RFC 8693) provides a mechanism for an authorization server to exchange an incoming token for a new token per policy. The new token can restrict audience, scope, lifetime, and delegation context for the next service.

Token exchange does not automatically make a token safer. The authorization server must authenticate the client requesting the exchange, verify the incoming token, identify the subject/actor, enforce policy, and issue only permissions the actor is authorized to forward. Each resource server must still verify the new token before processing a request.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this content applies to OAuth 2.0 and OIDC in distributed systems, including web, mobile, workloads, and service-to-service communication. The scope is general protocol and security architecture, independent of Java, Spring, or Spring Security.

## Why Restrict Permissions Per Hop?

An access token is issued for a specific resource server. If the Order service receives a token intended for the Order API and forwards that same token to the Billing API, the token may lack the right audience. If multiple APIs accept a generic audience like **all-services**, a token stolen at one tier can be used to call other tiers.

Forwarding broad tokens also causes these issues:

- **Audience mismatch:** a token issued for service A is sent to service B.
- **Excessive privilege:** the token's scope includes more actions than service B requires.
- **Confused deputy:** service B uses its own broad permissions to carry out a request on a caller's behalf without checking whether the caller is permitted to request that action.
- **Privilege propagation:** a highly privileged service forwards those permissions across multiple hops, causing the final tier to receive more permissions than initially requested.
- **Poor attribution:** audits struggle to distinguish the original user, the direct-calling workload, and intermediate actors.
- **Lateral movement:** when one service is compromised, a broad bearer token can help an attacker move to other APIs.

The goal is to restrict each token according to three questions:

1. **Who is the subject?** Which user or workload is the action ultimately being performed for?
2. **Who is the actor?** Which component is directly calling the resource server?
3. **Where and what can the permissions be used for?** Which audience/resource is the token for, and which scopes alone are permitted?

Audience restricts where a token is accepted; scope restricts actions; subject/actor describe identity and delegation context. No single element can replace the others.

## A Multi-Tier Service Example

Suppose a user requests to create an order. The processing flow consists of:

- Mobile/Web client calls Order API.
- Order service checks the order and calls Billing API.
- Billing service asks Ledger API to record a receivable entry.
- Ledger API writes data to the ledger store.

The user only has permission to create an order. Order service is allowed to ask Billing to process payment for that order. Billing is allowed to create ledger entries in Ledger per business policy. Each tier has different permissions and should not be merged into a single token with system-wide admin privileges.

| Hop | Direct caller | Target resource | Example minimum permission |
| --- | --- | --- | --- |
| 1 | Mobile/Web client | Order API | **order.create** |
| 2 | Order service | Billing API | **payment.initiate** |
| 3 | Billing service | Ledger API | **ledger.entry.create** |
| 4 | Ledger API | Database/ledger store | Internal transaction write permission |

A token intended for Order API should not be used directly at Billing API. Nor should a token intended for Billing API be forwarded unchanged to Ledger API. Each hop needs a token with the corresponding audience and scope.

~~~mermaid
flowchart LR
    U[Mobile / Web client] -->|Token aud=Order, scope=order.create| O[Order API]
    O -->|Token exchange: aud=Billing, scope=payment.initiate| B[Billing API]
    B -->|Token exchange: aud=Ledger, scope=ledger.entry.create| L[Ledger API]
    L --> D[(Ledger store)]
~~~

The diagram illustrates the permission flow. Token exchange occurs between the workload and the authorization server; the final request to each API carries the token issued for that API. Never forward an access token meant for an earlier tier to a subsequent tier.

## Token Exchange under RFC 8693

RFC 8693 defines OAuth 2.0 Token Exchange. A client sends an existing token to the token endpoint and asks the authorization server to issue a different token suited to a new context. Incoming tokens may be a subject token or an actor token; the output token may differ in audience, scope, lifetime, or actor context.

Common parameters:

| Parameter | Role |
| --- | --- |
| grant_type | Value **urn:ietf:params:oauth:grant-type:token-exchange** to select the Token Exchange grant type. |
| subject_token | Token representing the subject on whose behalf permissions are exercised. |
| subject_token_type | URI describing the subject token type, typically an access token. |
| actor_token | Token representing the actor performing the delegation, if any. |
| actor_token_type | URI describing the actor token type. |
| requested_token_type | Type of token the client wants to receive, typically an access token. |
| audience | Identifier of the target resource server or requested audience. |
| scope | Set of permissions the client requests for the new token. |
| resource | URI of the target resource, when the authorization server supports Resource Indicators per RFC 8707. |

Common token type URIs:

~~~text
urn:ietf:params:oauth:token-type:access_token
urn:ietf:params:oauth:token-type:refresh_token
urn:ietf:params:oauth:token-type:id_token
~~~

The client must not assume the authorization server supports every token type or every parameter. Provider capabilities, client registration, and deployment policy must be checked. The `resource` parameter belongs to Resource Indicators; use it only when the authorization server supports that profile.

### Illustrative Request

Order service has received a valid subject token from the previous flow. It authenticates itself with the authorization server and requests a token intended for the Billing API:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic ORDER_SERVICE_CLIENT_AUTH

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=SUBJECT_ACCESS_TOKEN&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=https%3A%2F%2Fbilling.example.com&
scope=payment.initiate
~~~

This is an illustrative example. Client authentication must follow the registered method; confidential clients may use `private_key_jwt` or mTLS. Never place raw tokens in logs, URLs, or command-line arguments.

The authorization server must verify:

- Order service is a registered client authorized to use Token Exchange.
- Subject token is valid, unexpired, from the right issuer, and has an audience suited to the input policy.
- Order service is permitted to perform this delegation action for the subject.
- Billing API is a valid resource that Order service is permitted to request.
- Scope `payment.initiate` falls within the delegable permissions of the subject and actor.
- The new token has an appropriate lifetime and security constraints.

### Illustrative Response

~~~json
{
  "access_token": "EXCHANGED_ACCESS_TOKEN",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "payment.initiate"
}
~~~

This response indicates the new token was issued with the requested type and actual scope. The token may be a JWT or an opaque token. The client must not assume a JWT payload or decide permissions from the response; Billing API must verify the token per the agreed contract.

## Subject and Actor: Whose Permissions, Who Is Acting?

In delegation, the subject is the identity on whose behalf the action is performed; the actor is the component directly performing the action. The two roles may differ.

Example:

- Subject: user **user-42** requests order payment.
- Actor: Order service **order-service** calls Billing API.
- Resource: Billing API.
- Scope: **payment.initiate**.

The authorization server can issue a new token carrying subject and actor details per the supported profile. For JWTs, RFC 8693 describes the **act** claim to represent the actor in a delegation chain. The exact claim structure must follow the RFC/profile and system policy.

Illustrative payload example:

~~~json
{
  "iss": "https://id.example.com/",
  "sub": "user-42",
  "aud": "https://billing.example.com",
  "scope": "payment.initiate",
  "act": {
    "sub": "order-service"
  },
  "exp": 1796385180
}
~~~

This is an illustrative payload, not a mandatory structure for all providers. The resource server must know which claims are issued and trusted by the issuer; do not blindly trust an `act` field arbitrarily added to a token by a client.

If Billing API needs to know which user requested payment and which service is making the direct call, it can inspect `sub` and `act` per policy. If only workload identity is needed, the model may use dedicated client credentials for the service. The choice depends on business requirements; never misassign actor as subject or vice versa.

### Delegation and Impersonation

Two models must be distinguished:

- **Delegation:** the actor performs the action on behalf of the subject. The system retains both subject and actor contexts for policy checks and auditing.
- **Impersonation:** the system allows a component to act with the subject's identity without clearly representing the actor in how the resource server sees the request. This is a powerful privilege and easily misused if not tightly controlled.

Token exchange may be implemented with different semantics depending on the authorization server and policy. Not every token exchange is delegation, and not every new token preserves the subject. The client must know whom the new token represents, who the actor is, which resource receives the token, and what permissions are granted.

## Narrowing Permissions Across Tiers

An incoming token may have a broad scope, yet each hop's output token should only contain the permissions necessary and permitted by policy. One way to model this is:

~~~text
effective_scopes =
    requested_scopes
    ∩ subject_granted_scopes
    ∩ actor_delegable_scopes
    ∩ resource_allowed_scopes
    ∩ tenant_policy_scopes
~~~

This formula is a mental model, not a standard algorithm prescribed by the RFC. The authorization server must enforce an equivalent or stricter policy. If the requested scope is not within the intersection of allowed permissions, the server must reject or grant only the valid portion per published semantics. The client must read the actual granted scope and not assume the request was accepted in full.

Example:

| Context | Possible scopes |
| --- | --- |
| Granted to subject | order.read, order.create, payment.initiate |
| Order service allowed to delegate | order.read, payment.initiate |
| Billing API permits | payment.initiate, payment.status.read |
| Tenant policy permits | payment.initiate |
| Client requests | payment.initiate, payment.refund, ledger.admin |
| Appropriate output token | payment.initiate |

`payment.refund` and `ledger.admin` are excluded because they are not allowed by all policies. If the client requires these permissions as mandatory conditions, the authorization server should reject the entire request rather than silently issuing a token missing permissions the client needs to operate safely. How partial scopes are handled must be clear in the API contract.

### No Privilege Escalation at Each Hop

Each hop may only maintain or narrow permissions within the authorized delegation scope. An intermediary service cannot use Token Exchange to turn `order.read` into `ledger.admin` merely because it holds strong client credentials. Client authentication proves who the actor is; it does not by itself grant permission to act on behalf of the subject.

The authorization server should evaluate relationships among:

- Subject token and original permissions.
- Actor token/client identity and delegation permissions.
- Target audience/resource.
- Requested scope.
- Tenant and resource ownership.
- Policies on operation type, data, and risk.

If a hop needs to perform a system action independent of a user, use separately authorized workload identity/client credentials rather than implicitly escalating the subject token's scope.

## Token Exchange for a Multi-Service Chain

Full example:

1. Mobile client calls Order API with an access token intended for Order API.
2. Order service verifies issuer, audience, lifetime, scope, and order policy.
3. Order service authenticates as a client with the authorization server.
4. Order service sends the incoming subject token, requesting audience Billing and scope `payment.initiate`.
5. Authorization server checks subject, actor, resource, tenant, and delegation policy.
6. Authorization server issues a new token for Billing API with restricted scope.
7. Billing API verifies the token and checks subject/actor per payment policy.
8. If it needs to call Ledger API, Billing service performs another token exchange to request a token with audience Ledger and scope `ledger.entry.create`.
9. Ledger API verifies the token issued specifically for it, checks permissions on the transaction, and records an audit entry.

~~~mermaid
sequenceDiagram
    participant U as Mobile client
    participant O as Order service
    participant AS as Authorization server
    participant B as Billing service
    participant L as Ledger API
    U->>O: Request + token aud=Order
    O->>O: Validate token and order.create
    O->>AS: Authenticate client, exchange subject token
    AS->>AS: Check subject + actor + policy
    AS-->>O: Token aud=Billing, scope=payment.initiate
    O->>B: Request + token aud=Billing
    B->>B: Validate token and payment policy
    B->>AS: Authenticate client, exchange token
    AS->>AS: Check delegation to Ledger
    AS-->>B: Token aud=Ledger, scope=ledger.entry.create
    B->>L: Request + token aud=Ledger
    L->>L: Validate audience, scope, subject/actor
    L-->>B: Result
    B-->>O: Payment result
    O-->>U: Order result
~~~

Each token is used at its corresponding resource server. Never send a token with `aud=Order` to Billing or a token with `aud=Billing` to Ledger. When the next service needs subject context, token exchange must preserve or represent the subject per policy; if only workload identity is needed, a separate workload identity model can be used.

## Subject Token, Actor Token, and Delegation Chain

RFC 8693 allows a client to send `subject_token` and, depending on the case, `actor_token`. The subject token represents the subject; the actor token represents the actor. The authorization server decides whether to accept them and may issue a new token with actor or delegation chain information.

Do not assume an actor token is mandatory in every token exchange. Some implementations determine the actor from client authentication; others require a separate actor token. What matters is that the authorization server has a way to authenticate the actor and bind it to the client making the request.

When multiple services delegate sequentially, you must limit depth and control transitive delegation. If Order delegates to Billing, Billing is not automatically permitted to delegate to any other API. Each token exchange requires an independent policy check based on the subject, current actor, target resource, and permissions allowed to be forwarded.

With JWTs, the actor claim can represent the current actor and previous actors per RFC 8693 rules. Do not construct an arbitrary claim chain and assume resource servers understand it. Choose a consistent profile and define how to validate the actor chain, limit tier count, verify trusted issuers, and constrain delegated actions.

## Audience, Resource, and Scope Must Work Together

A token intended for service B needs an audience matching B. Scope must restrict the actions B needs to perform. Resource indicators can help a client request a token for a specific resource when the authorization server supports RFC 8707.

| Attribute | Question | Example |
| --- | --- | --- |
| Audience | Which API is the token for? | https://billing.example.com |
| Resource | Which resource is the client requesting a token for? | Billing API |
| Scope | What actions is the API permitted to perform? | payment.initiate |
| Subject | On whose behalf is the action performed? | user-42 |
| Actor | Which component is directly calling the API? | order-service |
| Expiration | Until when is the token valid? | 180 seconds |

Do not use scope as a substitute for audience or audience as a substitute for scope. If Billing API receives a token with scope `payment.initiate` but the audience is Order API, Billing must reject it. If the audience is correct but the required scope is missing, Billing must also reject the action.

## Limiting Lifetime and Further Delegation Capability

Token exchange typically issues a new token with a short lifetime suited to the next task. Each hop should not extend permission lifetimes by issuing new tokens with TTLs longer than the incoming token without explicit policy.

The authorization server must decide:

- Maximum TTL per resource.
- Whether the new token is capped by the remaining lifetime of the subject token.
- Whether an actor may request a longer token in certain approved workflows.
- Whether a refresh token is issued for an exchanged token.
- Whether subsequent exchanges from the output token are permitted.
- Which token family or grant governs the new token's lifecycle.
- Revocation conditions when the subject, actor, grant, or client is disabled.

A prudent policy is for the output token to have a short TTL, not to issue a refresh token unless needed, and to disallow subsequent token exchanges unless the resource/client is allowlisted. Short lifetimes reduce the abuse window but do not replace audience/scope validation.

## Token Exchange Is Neither Token Forwarding Nor Client Credentials

Three ways of calling services are often confused:

| Approach | Primary identity | When appropriate |
| --- | --- | --- |
| Bearer token forwarding | Keeps the subject/client context of the original token unchanged. | Only when the token was explicitly issued for the target resource or a gateway mechanism is designed to accept it. Do not forward arbitrarily. |
| Client Credentials | Workload/client calls an API using its own permissions. | Machine-to-machine tasks that do not need user context; policy grants permissions directly to the workload. |
| Token Exchange | Exchanges an incoming token for a new token per subject/actor/resource/scope policy. | A service needs to call the next service with restricted audience/permissions while preserving delegation context. |

If Billing only needs to run a user-independent system task, Billing's own client credentials may be more suitable. If Billing needs to know on whose behalf the payment is requested and verify that user's permissions, token exchange can preserve the subject/actor context. Decisions should be based on the authorization model, not simply because a grant type is convenient to implement.

## Protecting Against Confused Deputy and Privilege Escalation

A confused deputy occurs when a highly privileged service uses its own permissions to execute a caller's request without verifying whether the caller is allowed to request that action. Token exchange does not prevent this automatically; the authorization server and resource server must bind subject, actor, resource, and scope.

Measures:

- Authenticate the client/actor separately at the token endpoint.
- Verify the subject token and trusted issuer source.
- Allow only audiences/resources registered for the actor.
- Compute the output scope from subject permissions, actor delegable permissions, and resource policy.
- Do not allow clients to request scopes higher than input permissions.
- Restrict which subject token types are permitted for exchange.
- Limit delegation chains and prevent actors from adding permissions.
- Resource server verifies whether the actor is permitted to perform the operation on behalf of the subject.
- Check tenant, ownership, and business objects at the business layer.
- Audit subject, actor, audience, scope, and correlation ID; do not log raw tokens.

For example, Order service is permitted to call Billing to initiate payment for an order the user is authorized to create. It must not use its client credentials to ask Billing to refund any transaction. Billing must verify `payment.initiate`, subject, actor, and order relationship; refund endpoints require their own policy.

## Trust Boundaries and Protecting Tokens

Token exchange sends an incoming token to the authorization server and an output token to the resource server. Both legs require protection.

- Send tokens only over TLS.
- Authenticate clients at the token endpoint using registered methods.
- Do not log tokens, authorization headers, or request bodies containing credentials.
- Do not cache output tokens under a shared key across all resources.
- Cache keys must include client, subject context, actor, audience/resource, scope, and sender constraint.
- Keep tokens in appropriate memory/secret storage, set short TTLs, and purge when no longer needed.
- Prefer sender-constrained access tokens such as mTLS or DPoP if supported by the provider and resource server.
- Resource server verifies signature/introspection, issuer, audience, lifetime, scope, and delegation claims per profile.
- Do not trust caller-supplied headers like `X-Subject`, `X-Actor`, or `X-Scopes` unless re-established over a trusted internal channel.

If the incoming token is opaque, the authorization server must introspect or verify it via a trusted internal mechanism before exchange. If the incoming token is a JWT, still verify signature, issuer, audience, lifetime, and policy; never merely decode the payload and trust its claims.

## Caching Token Exchanges by Context

Services may cache exchanged tokens to reduce calls to the token endpoint. However, caching must never cause one subject's or resource's token to be used in another context.

A reference cache key:

~~~text
(client_id, subject_id, actor_id, issuer,
 audience_or_resource, normalized_scopes,
 tenant_id, sender_constraint)
~~~

Principles:

- Do not cache solely by audience or scope.
- Separate tokens per subject and tenant when policy requires.
- Do not return a token with broader scope than requested if the caller expects least privilege; store the actual granted scope.
- Nearly expired tokens must be refreshed through a valid exchange policy.
- When a grant, subject, actor, or client is revoked/disabled, purge the cache and notify resource servers within SLA.
- Do not use a token exchange cache to bypass the authorization server when policy state has changed.
- If the provider returns a token for a different audience/resource than requested, refuse to cache it and treat it as a configuration/policy error.

## Revocation and Change Propagation

When a subject's grant is revoked or an actor is disabled, exchanged tokens may still be valid. A strategy is needed so resource servers do not continue accepting tokens beyond the allowed window.

Options include:

- Short per-hop access token TTLs.
- Opaque tokens and introspection to check status.
- Denylist by token ID, grant ID, or family ID.
- Revocation events to evict caches at resource servers.
- Version/epoch tied to subject, grant, or actor.
- Sender constraints to reduce the risk of stolen tokens being used elsewhere.

If tokens are self-verifying JWTs, revoking the original subject token does not automatically invalidate exchanged tokens unless resource servers check related status or token lifetimes are sufficiently short. The authorization server should store the relationship among incoming token, grant, family, and output token as needed to enforce revocation policies.

## Error Handling in Token Exchange

| Scenario | Expected behavior |
| --- | --- |
| Subject token has invalid signature/expired/untrusted issuer | Reject exchange. |
| Client not permitted to use Token Exchange | Reject per client registration policy. |
| Audience/resource not allowlisted | Reject; do not issue tokens for arbitrary resources. |
| Requested scope exceeds subject or actor permissions | Reject or grant only permitted subset per defined contract. |
| Actor token does not match authenticated client | Reject or handle per explicit delegation policy. |
| Subject token lacks delegable permissions | Reject exchange. |
| Output token has audience not matching requested resource | Client does not use token; log provider/policy error. |
| Token endpoint timeout | Do not log token; retry with backoff per provider semantics, avoiding unnecessary duplicate exchanges. |
| Resource server receives token with wrong audience | Reject request. |
| Resource server receives right audience but missing scope | Reject action. |
| Actor disabled after token issuance | Apply revocation/introspection/TTL policy to limit remaining validity. |
| Delegation chain too deep | Reject per depth limit. |

Token exchange is not a mechanism to fix an invalid incoming token. If the subject token has the wrong issuer, audience, or signature, the authorization server must reject it. Do not exchange a faulty token for a new token merely because the client called the token endpoint with valid credentials.

## Per-Tier Policy Example

An illustrative policy can be described as follows:

| Actor | Subject | Target resource | Permitted scope | Condition |
| --- | --- | --- | --- | --- |
| mobile-client | user-42 | Order API | order.create, order.read | User is permitted to operate on the tenant. |
| order-service | user-42 | Billing API | payment.initiate | Order belongs to user/tenant and is in a payable state. |
| billing-service | user-42 | Ledger API | ledger.entry.create | Payment is verified and has a valid transaction ID. |
| billing-service | user-42 | Refund API | Not granted by default | Requires separate refund workflow and policy. |
| order-service | user-42 | Admin API | Not granted | Actor lacks delegation permission to Admin API. |

Policy does not rely solely on scope. Business conditions such as ownership, transaction state, amount limits, tenant, and risk score can determine whether token exchange is allowed. Scope governs API/action-level permission; the resource server still requires authorization on individual data objects.

## Testing Permission Restrictions Across Tiers

Testing must demonstrate that tokens are properly narrowed while bypass paths are rejected.

| Test case | Expected result |
| --- | --- |
| Token with Order audience sent to Billing | Billing rejects audience mismatch. |
| Order exchanges for Billing with permitted scope | Authorization server issues token with Billing audience and minimum scope. |
| Order requests `ledger.admin` | Rejected because actor/subject lacks delegation rights. |
| Subject token is expired | Reject exchange. |
| Actor is disabled | Reject new exchanges; old tokens handled per revoke/TTL policy. |
| Requested scope contains excess permissions | Out-of-policy permissions not granted; actual response scope verified. |
| Billing token sent to Ledger | Ledger rejects audience mismatch. |
| Billing exchanges for Ledger with right scope | Issues token with Ledger audience and `ledger.entry.create` if policy allows. |
| Actor chain exceeds depth | Rejected per delegation limit. |
| Token missing actor context when policy requires it | Rejected. |
| Tenant in subject token mismatches resource | Rejected. |
| Output token claims tampered with | Resource server rejects signature. |
| Grant revoked after exchange | Resource server blocks within designed introspection/event/denylist/TTL SLA. |
| Token cache for different subject with same audience/scope | Do not share tokens between two subjects. |
| Client sends forged actor header | Resource server ignores or rejects untrusted header. |

Test both requests passing through the gateway and direct requests to backends. Backends must verify tokens themselves if they can be called via another path. Test concurrency, token caching, refresh, and revocation events to ensure permissions are not restored from stale state.

## Implementation Checklist

| Group | Questions to verify |
| --- | --- |
| Client identity | Does each service have its own client identity and authenticate at the token endpoint? |
| Subject | Is the subject token valid and does it represent the right user/workload? |
| Actor | Is the actor authenticated independently and tied to the exchanging client? |
| Token exchange | Does the authorization server support RFC 8693 and specific client/resource policies? |
| Audience | Does each output token have the exact audience of the next service? |
| Resource | Are resource URIs allowlisted and bound per client? |
| Scope | Is scope narrowed according to subject, actor, resource, tenant, and business policy? |
| Delegation | Are delegation/impersonation distinguished and actor chains controlled? |
| Lifetime | Does the output token have an appropriate TTL without indefinitely extending permissions across hops? |
| Token type | Are access/opaque tokens verified per the right profile, and are ID tokens prevented from calling APIs? |
| Cache | Are cache keys partitioned by subject, actor, issuer, resource, scope, and tenant? |
| Revocation | Are exchanged tokens handled when subject/grant/actor is revoked? |
| Resource server | Does each API independently verify issuer, audience, scope, and data permissions? |
| Audit | Do logs contain subject, actor, audience, scope, and correlation ID without storing tokens? |
| Failure mode | Are invalid incoming tokens/actors/audiences explicitly rejected? |

## Common Design Mistakes

- **Forwarding the same token through every tier.** Use token exchange or an appropriate workload identity so tokens have the right audience for each resource.
- **Assuming token exchange automatically downscopes.** The authorization server must enforce policy; a client requesting a small scope does not prove the token was narrowed.
- **Checking only client authentication.** A valid client can still request resources or scopes outside delegation rights; check subject, actor, and policy.
- **Confusing subject with actor.** Preserve both original user/workload context and direct-calling service for accurate authorization and auditing.
- **Allowing the actor to escalate scope.** Output permissions must fall within those permitted by subject, actor, and resource policies.
- **Using client credentials when user delegation is required.** Client credentials represent a workload; token exchange is appropriate when subject context must be preserved.
- **Using token exchange for system tasks not needing a subject.** Consider dedicated, narrowly scoped client credentials for the workload.
- **Failing to bind audience.** Resource servers must reject tokens issued for other services.
- **Skipping business permission checks.** Scope does not replace ownership, tenant, transaction state, and data boundaries.
- **Unbounded delegation chains.** Set depth limits, actor allowlists, and per-hop policies.
- **Overly broad token caching.** Partition caches by subject, actor, resource, scope, and tenant.
- **Failing to handle revocation of exchanged tokens.** Use TTLs, introspection, denylists, or revocation events to limit how long tokens remain valid.
- **Trusting actor/subject headers from callers.** Obtain identities from verified tokens or protected internal channels.
- **Logging raw tokens in audits.** Log only safe metadata and identifiers.

Restricting permissions across service tiers requires each hop to hold a token matched to the target resource and minimum operation. Token Exchange under RFC 8693 enables the authorization server to issue new tokens based on subject, actor, audience/resource, and scope per policy. To prevent confused deputy and privilege escalation, the authorization server must verify both the client and incoming tokens and restrict delegation; resource servers must check issuer, audience, scope, and business permissions. When each service receives only credentials meant for itself, the system reduces token misforwarding and preserves a clear trail of who is acting on whose behalf.
