# Preserving User, Application, and Intermediary Actor Trails

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and examine authorization code, PKCE, scope, access tokens, ID tokens, token verification, session management, consent, refresh, and revocation for web, mobile, and service applications. This lesson focuses on a scenario in multi-service systems: a user initiates an action, an application sends a request on the user's behalf, and one or more intermediary services call downstream APIs. When exchanging tokens for each hop, the system must preserve who the subject is, which client initiated the request, and which service is acting.

OAuth 2.0 Token Exchange is described in RFC 8693. This mechanism allows a client to send a token representing the subject and, when appropriate, a token representing the acting actor so that the authorization server issues a new token tailored to the target resource, audience, scope, and policy. The new token can carry information about the subject and actor so the resource server can make accurate decisions and write accurate audit logs.

The concepts in this lesson apply across all languages, frameworks, and platforms. Specific claim structures and trust policies must be agreed upon among the authorization server, client, and resource server.

## Why Preserve Both User and Service Identities?

Suppose user Alice chooses to view an order in an application. The app calls the Orders Service; this service in turn calls the Billing Service to retrieve payment status. At least three identities must be distinguished:

- **Subject:** Alice, on whose behalf the action or access is being performed.
- **Client:** the application that requested the token or interacts with the authorization server, such as `mobile-app`.
- **Actor:** the service or component currently making the call on behalf of the subject, such as `orders-service`.

If the Orders Service forwards Alice's original access token to every service, that token might have an overly broad audience, inappropriate scopes, and fail to identify the calling intermediary service. If the Orders Service uses its own client credentials, the Billing Service might see only the service identity and lose the user context that initiated the operation. Both approaches undermine least privilege and incident investigation.

Token Exchange lets the Orders Service request a new access token tailored specifically for the Billing Service, with appropriate permissions and subject/actor trails validated by the authorization server. The Billing Service can check both Alice's permissions and the calling service's identity.

## Distinguishing Subject, Client, and Actor

These three concepts are related but not interchangeable:

| Identity | Meaning | Example |
|---|---|---|
| `sub` (subject) | Entity the token represents or on whose behalf access is performed. | `alice` within a specified issuer scope. |
| OAuth `client_id` | Application registered with the authorization server requesting tokens. | `mobile-app` or `orders-service`. |
| Actor | Component currently acting on behalf of the subject. | `orders-service` calling Billing API for Alice. |

`sub` is not always an end user. In machine-to-machine flows, the subject can be a workload or service account depending on the authorization model. When an end user is involved, keep the user's identity separate from the client/service identity.

`client_id` indicates which client the authorization server authenticated at the token endpoint. It does not by itself prove which user is represented or which service is making a call at a subsequent hop. `azp` in an OIDC ID token refers to the authorized party in an OIDC context; do not use it as a generic replacement for the actor of an access token.

When matching subjects, you must evaluate the `(issuer, subject)` pair. A value `sub=12345` from two different issuers may denote two different identities. Never merge subjects across issuers or tenants based solely on the `sub` string.

## How Does Token Exchange Work?

In RFC 8693, a client sends a request to the token endpoint using the grant type:

```text
urn:ietf:params:oauth:grant-type:token-exchange
```

Core parameters include:

| Parameter | Role |
|---|---|
| `grant_type` | Specifies the Token Exchange grant. |
| `subject_token` | Token representing the subject on whose behalf the client wants to act. |
| `subject_token_type` | URI identifying the type of subject token. |
| `actor_token` | Token representing the actor acting on behalf of the subject; optional per protocol. |
| `actor_token_type` | URI identifying the actor token type; required when `actor_token` is sent. |
| `requested_token_type` | Token type the client wishes to receive; if omitted, the authorization server applies the default per RFC/policy. |
| `resource` | Protected resource for which the new token is requested. Repeatable per protocol syntax and policy. |
| `audience` | Intended recipient of the new token; repeatable per protocol syntax and policy. |
| `scope` | Permissions the client requests for the new token. |

`subject_token_type` and `actor_token_type` use standardized or system-supported token type URIs. Common examples include access tokens, JWTs, ID tokens, or SAML 2.0 assertions with their respective type URIs. Do not assume the authorization server accepts every token type; send only types the server advertises and is configured to support.

The client must also authenticate at the token endpoint using its registered method. Having a subject token does not remove the client authentication requirement. If an actor token is used, the authorization server must verify its issuer, signature/state, lifetime, and the relationship between actor and subject under trust policy.

## Example: A Service Exchanging a Token for the Next API

Alice logs in to the application and receives an access token intended for the Orders API. The Orders Service verifies the incoming token, identifies Alice as the subject, and uses its own workload identity to request a new token intended for the Billing API.

Illustrative request:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <orders-service-client-credentials>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<alice-access-token>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
actor_token=<orders-service-identity-token>&
actor_token_type=urn:ietf:params:oauth:token-type:jwt&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https%3A%2F%2Fapi.example.test%2Fbilling&
scope=billing.read
```

This is a conceptual example. How an actor token is obtained and verified depends on the architecture; some systems use workload tokens, while others use client authentication or another trust mechanism to identify the actor. If `actor_token` is sent, `actor_token_type` must accurately describe the token type. Never use a self-declared identifier string in the request as proof of actor identity.

The authorization server verifies the subject token, the actor token if present, the authenticated client, delegated permissions, and policies for the Billing API. If permitted, the server issues a new token. The token response typically includes `access_token`, `issued_token_type`, `token_type`, and lifetime/scope fields per the specification.

The Billing Service verifies the new token, checking issuer, audience/resource, expiration, scope, and the actor/subject information it requires. For instance, the API accepts `billing.read` only if the token is intended for the Billing API and the actor is permitted to perform that action on Alice's behalf.

## Impersonation and Delegation

Two common models must be clearly distinguished:

**Impersonation:** a service is allowed to act under the subject's identity as if it were the subject. The receiving system may see only the subject and not necessarily distinguish the actor in business decisions. This model can obscure the intermediary service trail if the actor is not preserved separately in the token or audit logs. Use it only when the authorization server and resource server have explicit policies, impersonation rights are tightly scoped, and audits still record the executing service.

**Delegation:** the subject remains the entity being represented, while the token additionally expresses the actor acting on behalf of the subject. The resource server can enforce combined policies: what Alice is allowed to do, what the Orders Service is allowed to do on Alice's behalf, and which operations are allowed at the Billing API.

RFC 8693 provides building blocks to represent subject and actor, but does not define business policies for every system. An organization must specify when impersonation is permitted, when delegation is required, which actors are allowed, which permissions can be forwarded, and how audits are recorded.

Examples:

| Scenario | Subject | Actor | Decisions to evaluate |
|---|---|---|---|
| Alice views her own order through the app | Alice | App or backend making the call | Alice has `orders.read`; client is allowed to request this permission. |
| Orders Service fetches payment status on Alice's behalf | Alice | Orders Service | Alice has permission to view status; Orders Service is allowed to call Billing API for that purpose. |
| Background task initiated by a scheduler | Service account or authorized user per design | Scheduler/worker | Check workload permissions and relevant principal; do not fabricate a user if none exists. |

Do not use impersonation simply because it is simpler. When tracing intermediary actors or distinguishing service permissions from user permissions is necessary, delegation typically expresses the context better.

## Preserving Trails in JWTs: `sub` and `act`

RFC 8693 defines the `act` claim to represent the actor in a JWT. `sub` continues to represent the subject. The `act` claim is a JSON object; the `sub` field inside that object identifies the actor. For example, a new access token might contain:

```json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": "https://api.example.test/billing",
  "scope": "billing.read",
  "act": {
    "sub": "orders-service"
  }
}
```

In this example, `sub` is Alice, while `act.sub` is Orders Service acting on Alice's behalf. The resource server must interpret claims according to trusted issuers and agreed policies; never treat a self-asserted `act` claim in an unverified token as proof.

The `act` claim can be nested to represent a chain of actors. For example, an aggregator service calls Orders Service, and Orders Service calls Billing Service. The token at the last hop can represent the current actor and prior actors using a nested `act` structure issued by the authorization server. Services must agree on how to read this chain; never assemble or modify actor claims on the client side.

RFC 8693 also describes the `may_act` claim to indicate an actor allowed to act on behalf of a subject per policy. If this claim is used, the authorization server must verify the authorized relationship before issuing tokens. The presence of `may_act` is not a license for any client to claim the corresponding actor role.

Not every access token is a JWT or contains `act`. With opaque tokens, the resource server can obtain equivalent information via introspection if supported by the authorization server. If a token lacks actor context required by the API to make a decision, the API should not infer the actor from arbitrary headers or a service name in the request; instead, establish workload authentication and an explicit claim contract.

## Preserving Trails Across Multiple Service Hops

In a multi-service system, each hop should receive a token with an audience matching itself. Example:

```text
Alice
  |
  | access token: sub=alice, aud=Orders API
  v
Orders Service
  |
  | token exchange: subject=Alice, actor=Orders Service
  | resource=Billing API, scope=billing.read
  v
Billing Service
  |
  | further token exchange if needed, with subject and actor chain preserved
  v
Invoice Service
```

Each token exchange must answer these questions:

1. Who is the original subject and which issuer identifies them?
2. Which client is requesting the token exchange and how did it authenticate?
3. Which service is currently acting on behalf of the subject?
4. Is the actor permitted to act on behalf of the subject in this flow?
5. What is the target resource and what is the minimum scope to grant?
6. When does the new token expire and is a sender constraint needed?

When transitioning from Orders Service to Billing Service, do not replace `sub` with `orders-service` just to record the caller. Keep Alice as the subject and represent Orders Service in the actor context. If the API also needs client info, carry client details in the claim or audit field suited to the token contract; do not cram every identity into a single field.

If a subsequent hop performs another token exchange, the authorization server must build the actor chain from verified evidence and trust policy. Intermediary services must not inject fake `act` claims into JWTs, tamper with signed tokens, or copy actor claims from untrusted inputs.

## Trust Principles and Restricting Permissions

Token Exchange is a critical security decision point. The authorization server must:

- Verify the subject token using a trusted issuer and token type; check signature or introspection, audience, lifetime, status, and necessary constraints.
- Authenticate the client calling the token endpoint and apply client-specific policy.
- If an actor token is present, verify the actor token and confirm whether the actor has permission to represent the subject.
- Check `may_act` or delegation relationships per policy if the system uses this mechanism.
- Grant only resources/audiences that both the client and subject are allowed to access.
- Constrain the new token's scope to previously granted permissions and the purpose of the next hop; never escalate permissions just because a token was exchanged.
- Choose a short lifetime appropriate to the task and consider sender-constrained tokens when needed.
- Never issue tokens based solely on a client-declared `sub`, `actor`, or resource URI without trusted proof.

Token Exchange is not a way to turn an incoming token into a broader-privileged token. The new token should be narrowed to the target API, scope, and lifetime. If additional permissions are needed, an appropriate authorization/consent workflow is required; never treat token exchange as a bypass around consent or authorization policy.

## What Does the Resource Server Check?

The resource server must verify the new token before processing a request:

| Check | Purpose |
|---|---|
| Issuer and signature/status | Confirm the token came from a trusted authorization server and remains valid. |
| Audience/resource | Ensure the token is intended for the current API. |
| Expiration and time claims | Prevent use of expired or not-yet-valid tokens. |
| Scope/permission | Check permission for the specific operation. |
| Subject (`sub`) | Identify the user or workload whose permissions are represented, within issuer scope. |
| Actor (`act`), if used | Verify which service is acting on behalf of the subject and whether that actor is allowed. |
| Client context, if required by policy | Distinguish the application that requested the token from subject and actor. |
| Sender constraint, if present | Confirm the token is presented by the bound client/key, such as mTLS or DPoP. |

Not every API needs to enforce the entire delegation policy itself. However, if the actor affects access decisions, the API must require trusted actor context and reject requests when it is missing or invalid. Do not assume that because the subject has permission, every intermediary service is also authorized to perform every operation.

## Auditing: Recording Who Did What on Whose Behalf

Audit logs must allow investigating both the subject and the chain of actors. Depending on the system, a record may include:

- Timestamp, request/correlation ID, and target API.
- Verified issuer and subject identifier.
- Client ID authenticated at the relevant hop.
- Current actor and verified actor chain, if present.
- Audience/resource and scopes/permissions used.
- Access decision outcome and business action.
- `jti` or token identifier when available and useful for correlation.

Never write raw access tokens, refresh tokens, subject tokens, actor tokens, client secrets, or private keys to logs. If events need to be linked to a token, use an identifier or fingerprint designed for auditing, restrict log read access, and enforce appropriate retention periods.

Audits must distinguish the requester from the executing service. For example, logging only `orders-service updated invoice` omits the context that Alice initiated the request. Logging only `alice updated invoice` hides the intermediary service that performed the action. When delegation occurs, store both in separate fields.

## Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using client ID instead of subject | Loss of the represented user's identity. | Preserve subject using verified issuer and subject identifier. |
| Using `sub` to record intermediary service name | Overwrites original user or workload identity. | Use separate actor context such as `act` per RFC 8693. |
| Only forwarding the initial access token | Audience/scope may be too broad and fail to reflect the new service hop. | Exchange tokens for the target resource with minimum permissions. |
| Using client credentials while dropping user context | Downstream APIs see only the service account, making per-user authorization difficult. | Use Token Exchange with subject and actor context when business logic requires delegation. |
| Trusting client-declared actor | Client can spoof another service. | Authenticate client/actor token and verify delegation relationship at the authorization server. |
| Manually injecting `act` claims into tokens | Actor chain becomes untrustworthy or signature breaks. | Have the authorization server issue actor claims from verified proof. |
| Issuing new tokens with broader scopes | Token exchange becomes a privilege escalation path. | Constrain new tokens by grant, scope, audience, and policy. |
| Not checking audience at the target API | Tokens for another API may be accepted. | Every resource server verifies its own audience/resource. |
| Logging only actor or only subject in audits | Impossible to reconstruct who initiated and who executed the action. | Record subject, client, actor, and request context as separate fields. |
| Logging raw tokens | Credentials can be stolen via observability systems. | Redact tokens; use safe audit identifiers. |

## Token Exchange Implementation Checklist

- [ ] Clearly identify subject, client, and actor in each business flow.
- [ ] Use RFC 8693 only when the authorization server and resource servers support the required token types and policies.
- [ ] Authenticate the client at the token endpoint; verify subject token and actor token if present.
- [ ] Use exact `subject_token_type` and `actor_token_type`; do not assume every token format is accepted.
- [ ] Verify the actor is authorized to act on behalf of the subject; never trust an actor self-declared in the request.
- [ ] Preserve the subject's `sub` and represent the actor separately; clearly define how actor chains are handled.
- [ ] Issue new tokens for the target resource/audience with minimum scope and lifetime.
- [ ] Resource servers verify issuer, audience, lifetime, scope, subject, and actor per policy.
- [ ] Do not arbitrarily convert ID tokens into access tokens; use only token types supported by the authorization server under explicit policy.
- [ ] Do not let token exchange bypass consent, grants, or authorization policies.
- [ ] Log complete audits with subject, client, actor, resource, permissions, and outcome without logging raw tokens.
- [ ] Test unauthorized actors, wrong-audience subject tokens, expired tokens, over-privileged scopes, and multi-hop service chains.

Token Exchange helps preserve user and service context in multi-tier architectures. When subject, client, and actor are verified and represented separately, systems can issue tokens tailored to each API, limit permissions per hop, and accurately record who performed an action on whose behalf.
