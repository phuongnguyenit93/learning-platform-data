# Separating User Identity from Service Identity

## 1. Why must the two types of identities be separated?

In a system with multiple APIs and services, a request often traverses multiple components. For example, user Alice calls the Orders API; the Orders API needs to call the Inventory API to check stock and then call the Payments API to charge payment. As the request crosses service boundaries, the system must answer two separate questions:

- **Who is the user or principal on whose behalf the action is being performed?**
- **Which service or workload is executing the request to the next service?**

These two identities are related, but they are not the same. Alice is the subject of the business action; Orders Service is the service/client calling Inventory or Payments. Conflating them into a single identity leads to problems:

- Inability to distinguish user permissions from service operational permissions.
- A broadly privileged service inadvertently using its own authority on behalf of a user (confused deputy).
- Audit logs recording only a single name, obscuring who requested and which component executed.
- A service's token being forwarded to an API that is not the intended recipient.
- User privileges being elevated to match the broad permissions of a service account.
- A service credential being used to fabricate a user identity.

JWTs can carry a great deal of information about subject, client, actor, and recipient. However, claim names and their semantics must follow the profile/protocol. Never assume all JWTs represent users and services in the same way.

This lesson belongs to general JWT/OAuth security and service boundaries, independent of Java, Spring Security, or any implementation framework.

## 2. Distinguishing identity concepts

| Concept | Question answered | Example |
| --- | --- | --- |
| User / resource owner | Which user is being represented? | Alice |
| Subject (`sub`) | Which principal does the token speak about? | Alice in a delegated token; the client in certain client credentials tokens |
| OAuth client (`client_id`) | Which software/client requested or received the token? | `orders-service` |
| Service/workload identity | Which running workload is connecting to the service? | `spiffe://example.org/prod/orders` or a managed workload identity |
| Actor (`act`) | Which entity is acting on behalf of the subject in delegation? | Orders Service |
| Audience (`aud`) | Which resource server was the token issued for? | Payments API |
| Scope/permission | Which actions does the token permit? | `payments.write` |

### User identity

User identity represents the end user or principal affected by the business action. It is usually identified by the `sub` claim in a user-targeted access token. `sub` must be interpreted within the issuer's namespace; the same subject string from two different issuers is not necessarily the same person.

User identity does not by itself tell which service is calling the API. If a request passes through Orders Service, the resource server may need to know both Alice and Orders Service.

### OAuth client identity

`client_id` identifies an OAuth client registered with the Authorization Server. In service-to-service systems, an OAuth client usually corresponds to a logical application or workload such as `orders-service`.

However, `client_id` does not necessarily identify a single unique process, container, or instance. Multiple replicas of the same service can share a client registration. If identifying a specific workload is required, use workload identity mechanisms or per-instance certificates as suited to the architecture.

### Service/workload identity

Service identity represents the running workload, such as a service in a production environment. This identity can be authenticated via:

- OAuth client authentication, such as `private_key_jwt` or client certificates.
- Mutual TLS (mTLS) with a client certificate issued to the workload.
- Workload identity issued and verified by the infrastructure platform.
- A centrally managed service account mechanism.

Service identity answers "which workload is connecting?". It does not by itself prove that the end user has permission to perform the requested operation.

### Actor identity

In a delegation model, the actor is the entity performing the action on behalf of the subject. RFC 8693 defines the `act` claim to represent the actor in tokens issued via Token Exchange. An actor can be a service or another client.

Not every token needs an `act` claim. If a service calls an API using its own authority without user delegation, the token can simply represent the client/service under the client credentials profile.

## 3. sub, client_id, act, and aud do not replace one another

Claims commonly appearing in access tokens have distinct semantics:

| Claim | Common meaning | Should not infer |
| --- | --- | --- |
| `sub` | Subject of the token per issuer/profile | Not always the end user |
| `client_id` | OAuth client that requested the token | Not necessarily a unique instance |
| `act` | Actor acting on behalf of subject per RFC 8693 | Not standalone proof that the actor is permitted |
| `aud` | Resource server or audience permitted to receive the token | Does not represent the user or caller |
| `scope` | Permissions granted to the token per profile | Does not prove user/actor has business permissions |
| `iss` | Issuer that issued the token | Not subject or client |
| `azp` | Authorized party in some OpenID Connect contexts, especially ID Tokens | Not a universal service identity claim for all access tokens |

### sub is not always a user

For JWT access tokens per RFC 9068:

- `sub` identifies the subject of the token.
- For tokens issued via the client credentials grant, `sub` must be the client's `client_id` under this profile.
- For user-delegated flows, `sub` is typically the user identifier.

Therefore, a resource server must not simply see `sub` and assume it is a user. It must know the token profile/grant context or apply the issuer's published conventions.

### Example delegated token

An access token can represent Alice as subject and Orders Service as client and actor:

~~~json
{
  "iss": "https://identity.example",
  "sub": "alice",
  "client_id": "orders-service",
  "aud": "https://payments.example/",
  "scope": "payments.write",
  "act": {
    "sub": "orders-service"
  },
  "iat": 1893450000,
  "exp": 1893450300
}
~~~

This is an example of a JWT access token profile with delegation. Actual structure depends on the Authorization Server and profile. The resource server must verify signature, issuer, audience, expiration, and permissions before trusting any claim.

### Example client credentials token

When Orders Service calls Inventory API with the service's own authority, the token may represent the client as subject:

~~~json
{
  "iss": "https://identity.example",
  "sub": "orders-service",
  "client_id": "orders-service",
  "aud": "https://inventory.example/",
  "scope": "inventory.read",
  "iat": 1893450000,
  "exp": 1893450300
}
~~~

This token does not assert that Alice is performing the request. If the Inventory API needs to know which user initiated the operation, a service-only token like this is insufficient; a verified delegation model is required.

## 4. Two service invocation patterns: service acts as itself and on-behalf-of

### Service acting with its own authority

The Client Credentials grant is appropriate when a service needs to access a resource using permissions granted to that OAuth client/service itself, without representing a specific user.

Examples:

- Inventory Service periodically syncing warehouse data.
- Billing Service reading system payment configuration.
- Monitoring Service querying metrics it is permitted to view.

In this pattern:

- The service must authenticate to the Authorization Server.
- The AS checks the registered client, grant, and permissions.
- The new token has an audience matching the resource server and minimal scope.
- The resource server verifies the token as a machine-to-machine credential.
- Do not fabricate a fake `sub` representing a user.

### Service acting on behalf of a user

If Alice requests to view or modify her own data via Orders Service, downstream APIs may need to know that Alice is the subject and Orders Service is the actor.

The on-behalf-of/delegation pattern requires:

- An authenticated inbound token representing Alice.
- Orders Service authenticated as client/actor.
- The AS checking whether Orders Service is permitted to act on behalf of Alice.
- An outbound token restricted by required audience, scope, and lifetime.
- Downstream resource servers checking both subject and actor if business logic requires.

Not every system implements the same OAuth extension for on-behalf-of. RFC 8693 Token Exchange provides a standardized mechanism with `subject_token` and optional actor; other profiles may define equivalent workflows.

### Comparison

| Criterion | Client Credentials / service-only | Delegated / on-behalf-of |
| --- | --- | --- |
| Subject | Client/service per token profile | User or represented principal |
| Actor | No separate actor necessarily; client itself is the token principal | Service/client acting on behalf of subject |
| Permission source | Permissions granted to the service/client | Subject permissions combined with actor delegation permissions and scope |
| When to use | System tasks not tied to a specific user | Requests with user context that must persist across service boundaries |
| Main risk | Service account having overly broad permissions | Actor exceeding delegation scope or confusing subject/actor |

## 5. Why should user and service not be merged into one account?

A common anti-pattern is creating a fake user like `system-user` and assigning all service requests to that user. This loses information about who requested the action and easily creates overly broad privileges.

For example, Orders Service has permission to call Payments API to create transactions. If every request is assigned `sub=system-user` with the `administrator` role, Payments API cannot distinguish:

- Alice paying for her own order.
- Bob paying for Bob's order.
- A background task initiated by Orders Service.
- An exploited request abusing service privileges unintentionally.

Consequences:

- Authorization cannot easily check user-based ownership.
- Audit trails cannot assign proper accountability.
- Service credentials become a bypass around user permissions.
- Privileges bleed across APIs.

Instead of merging identities, keep subject and caller/actor separate, and explicitly define the delegation relationship between them.

## 6. Token propagation across multiple services

When a request traverses multiple services, do not forward the exact same access token to every downstream API by default.

~~~mermaid
flowchart LR
    U["Alice / Browser"] -->|"Token aud=orders"| O["Orders API"]
    O -->|"Token aud=inventory"| I["Inventory API"]
    O -->|"Token aud=payments"| P["Payments API"]
~~~

The Orders API can accept tokens intended for itself. When it needs to call Inventory or Payments, it needs a credential appropriate for the target resource:

- If the action falls strictly under service authority, use a client credentials token with appropriate audience and scope.
- If the action must preserve Alice's context, use token exchange/delegation to issue a downstream token with subject Alice and actor Orders Service.
- If downstream only needs a subset of permissions, downscope the token under the principle of least privilege.
- Never forward a token whose audience is strictly Orders API to Payments API.

Token exchange helps shift audience and permissions at service boundaries while retaining necessary subject/actor information. The AS must authenticate the client and subject token before issuing the new token.

### Do not blindly propagate all claims

When creating downstream tokens, do not copy every claim from the inbound token. Select only the claims genuinely needed:

- Preserve subject if downstream must make user-based decisions.
- Preserve actor/delegation context if downstream needs to verify the acting service.
- Set audience to the target downstream resource.
- Grant only enough scope for the operation.
- Retain tenant, transaction, or authorization context claims only when they have clear definitions and trusted origins.
- Do not forward sensitive authentication details or unrelated claims.

## 7. Authenticating service identity

Service identity must be authenticated independently of user identity. Common mechanisms:

### OAuth client authentication

A service can authenticate to the token endpoint using a client authentication method supported and registered with the AS, such as:

- Client secret over a TLS channel where appropriate; secrets must be securely managed and rotated.
- `private_key_jwt`, where the client signs an assertion with a registered private key.
- mTLS client authentication using a client certificate.

Do not share a single client secret across all services when per-service credentials can be issued. Credentials need independent lifecycles, permissions, and revocability.

### Mutual TLS and workload identity

mTLS allows both sides to verify certificates during TLS establishment. A client certificate can be bound to a service/workload identity. Verify the certificate chain, identity, expiration, key usage, and issuance policy.

In infrastructure with workload identity, each workload can receive a dedicated identity from a control plane or identity provider. The resource server or gateway verifies that identity via trust domain and policy. Never treat pod names, hostnames, or caller-supplied headers as proof of workload identity.

### Transport authentication does not replace authorization

Successful mTLS proves that the peer is authorized to use a trusted certificate in the connection. It does not by itself prove that:

- The user has permission to view the data.
- The service is permitted to call every endpoint.
- The request belongs to the right tenant.
- Business scope is sufficient for the operation.

The resource server must still enforce authorization based on token claims and policies.

## 8. Authorization rules combining user and service

In a delegation model, an operation should only be accepted when all relevant conditions pass:

1. The token was issued by a trusted issuer and the signature is valid.
2. Audience matches the resource server.
3. Subject is a valid and active user/principal.
4. Actor/client is a service permitted to call the API.
5. The actor is permitted to act on behalf of the subject for this type of operation.
6. The token's scope includes the required permission.
7. The user has business permission on the specific resource (ownership/tenant/relationship).
8. The service does not exceed the granted delegation bounds.

Example:

~~~text
allow =
    token.signature_valid
    AND token.iss == trusted_issuer
    AND resource_api in token.aud
    AND token.sub == resource.owner_user_id
    AND token.act.sub == "orders-service"
    AND "payments.write" in token.scope
    AND orders_service_is_allowed_to_delegate
    AND transaction_is_in_user_context
~~~

This is an illustrative policy. Not every API needs to check ownership in the exact same way; however, user permissions, service permissions, and resource permissions must be kept distinct.

### Preventing confused deputy

A service authorized to call downstream must not automatically exercise that privilege for every user request. Before calling downstream, the service must determine:

- Which user did the request come from?
- Does the user have permission to perform the action at the source API?
- Does the service have permission to perform the downstream action?
- Is the user authorized to delegate the downstream action to the service?
- Does the token sent downstream have the right audience/scope/subject/actor?

If only the service has permission while the user does not, never use the service credential to bypass user restrictions, unless it is an independent system task explicitly allowed by policy.

## 9. Designing tokens and claims per flow

### Service-only token

~~~json
{
  "iss": "https://identity.example",
  "sub": "inventory-sync-service",
  "client_id": "inventory-sync-service",
  "aud": "https://inventory.example/",
  "scope": "inventory.sync",
  "iat": 1893450000,
  "exp": 1893450300
}
~~~

This token represents the service/client per profile. Do not set `sub` to Alice without genuine user delegation.

### Delegated token

~~~json
{
  "iss": "https://identity.example",
  "sub": "alice",
  "client_id": "orders-service",
  "act": {
    "sub": "orders-service"
  },
  "aud": "https://payments.example/",
  "scope": "payments.write",
  "iat": 1893450000,
  "exp": 1893450300
}
~~~

This token expresses subject Alice and actor Orders Service under a profile supporting delegation. The resource server must verify claims and policies before processing.

### Do not confuse azp with act

In OpenID Connect, `azp` is the authorized party claim used in certain ID Token contexts to identify the party to which the token was issued/is permitted to use it. `act` in RFC 8693 represents the actor in delegation. They have different semantics and scopes; do not substitute one for the other.

For JWT access tokens, use claims and profiles published by the AS (such as `client_id` per RFC 9068 and `act` when using RFC 8693). Do not infer service identity from `azp` if the access-token profile does not specify it.

## 10. Auditing and tracing across service boundaries

Audit logs need to capture both user and service identities to answer:

- Who initiated the action?
- Which service received and processed the request?
- Which service called downstream?
- Which audience was the token issued for?
- Which permissions/scopes were used?
- Was the action performed on behalf of a subject or using the service's own authority?

A log event can contain:

~~~json
{
  "event": "payment.capture",
  "subject_id": "alice",
  "actor_client_id": "orders-service",
  "workload_id": "spiffe://example.org/prod/orders",
  "resource": "payments-api",
  "audience": "https://payments.example/",
  "scope": ["payments.write"],
  "correlation_id": "req-81a2",
  "decision": "allow"
}
~~~

This is an illustrative audit structure, not a standard JWT claim set. Never log raw access tokens, refresh tokens, client secrets, or private keys. Safe token IDs/fingerprints may be logged per policy for investigation without exposing credentials.

Correlation IDs help link requests across services, but they are not authentication evidence. Never trust a caller-supplied correlation ID as a security identifier.

## 11. Trust boundaries and operational rules

### Each service has its own identity and permissions

- Issue separate client registrations/credentials per service or workload boundary.
- Grant only the scopes needed for the service's work.
- Separate production, staging, and development credentials.
- Rotate and revoke credentials independently.
- Never share private keys or client secrets across services in different trust boundaries.

### Each API verifies recipient and caller

- Verify issuer and signature or introspection.
- Check audience matches the API.
- Identify whether the token follows a service-only or delegated profile.
- Check subject, client/actor, and scope per profile.
- Never trust headers such as `X-User`, `X-Service-Name`, or `X-Roles` sent by external requests, unless they are stripped/overwritten by a trusted gateway and sent over an authenticated channel.

### The gateway does not replace service-level checks

An API gateway can validate tokens at the perimeter, but downstream services still need to understand the request's trust boundary. If a service can be called directly or over multiple network paths, it must verify tokens or receive a protected internal assertion bound to the right origin.

Never assume that requests coming from an internal network are inherently trustworthy. Internal networks can harbor compromised workloads, misconfigurations, or unintended call paths.

## 12. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing one service account across multiple services | Hard to revoke individually, unclear audits, shared privileges | Separate identities/credentials per service boundary |
| Assigning all requests to a fake user like `system-user` | Loses real subject and prevents proper ownership checks | Keep user subject separate; represent actor/service separately |
| Assuming `sub` is always a user | Misinterprets client credentials tokens | Interpret per issuer and token profile; RFC 9068 specifies `sub` is `client_id` in client credentials |
| Treating `client_id` as a unique workload instance | Cannot distinguish multiple replicas or environments | Use dedicated workload identity if instance identification is needed |
| Using full-privilege service credentials for all user requests | Confused deputy and privilege escalation | Combine user permissions, actor delegation, and downstream scope |
| Forwarding the raw user token to all APIs | Wrong audience, broad token exposure, boundary violations | Token exchange or recipient-specific credentials |
| Using a client credentials token and manually adding a user claim | Fabricates user identity without proof | Use an AS-verified delegated flow |
| Checking only scope, ignoring subject/actor | Service can exercise scope on behalf of users unintentionally | Check principal, actor, and resource permissions |
| Trusting `X-User`/`X-Service` headers from caller | Callers can spoof identity | Verify token/workload; trust metadata only from authenticated hops |
| Treating successful mTLS as sufficient authorization | Valid services can call APIs outside their permissions | Check audience, scope, and business policies |
| Confusing `azp` with `act` | Confuses OIDC authorized party with delegation actor | Use the right claim per profile |
| Failing to log subject and actor separately | Cannot trace who requested and which service executed | Audit user, client/actor, workload, and resource |
| Using wrong-audience access tokens because "same system" | Tokens accepted outside issuance target | Exact audience validation at each resource server |

## 13. Test case suite

Suppose Alice calls Orders API; Orders Service needs to call Payments API. The AS supports JWT access tokens per RFC 9068 and delegation per RFC 8693.

| Case | Expected result |
| --- | --- |
| Service calls Inventory with client credentials token of matching audience/scope | **Accept** if service policy permits |
| Client credentials token has `sub=orders-service`, API treats it as Alice | **Reject**; token does not represent a user |
| Delegated token has `sub=alice`, `client_id=orders-service`, valid actor, and Payments API audience | **Accept** if scope and business policies pass |
| Delegated token has an unauthorized service as actor | **Reject** |
| User Alice lacks permission on order, yet Orders Service has broad service permission | **Reject** per user/resource policy |
| Token has valid signature, but `aud` is only Orders API sent to Payments API | **Reject** |
| Token has `scope=payments.read` used for a capture operation | **Reject** |
| Client sends `X-User: admin` header to alter subject | **Ignore/reject untrusted metadata** |
| Staging service credential used in production | **Reject** per trust boundary |
| Valid mTLS certificate, but service lacks required scope | **Reject** |
| Token has `azp` but lacks delegation profile's actor claim | Do not infer `azp` as actor; handle per profile |
| AS token exchange succeeds but issues scope broader than policy | **Must not issue**; test catches authorization flaw |
| Delegated token has valid subject and actor, but wrong tenant/resource ownership | **Reject** |
| Request passes through valid gateway, then calls downstream directly with wrong-audience token | Downstream **rejects** |
| Audit event records both subject, actor/client, and resource | Traceable flow; contains no raw tokens |

## 14. Takeaways

- User identity and service identity answer two different questions; never merge them into a fake user.
- `sub` is the subject per issuer/profile, not always the end user. For JWT access tokens per RFC 9068, in the client credentials grant, `sub` is `client_id`.
- `client_id` identifies the OAuth client; it does not necessarily identify a single unique workload instance.
- Workload identity authenticates the connecting service; it does not grant business permissions on behalf of a user.
- `act` per RFC 8693 represents the actor in delegation; OpenID Connect's `azp` has different semantics.
- Client credentials fit when a service acts under its own authority; delegated/on-behalf-of fits when preserving subject and actor across service boundaries is required.
- Every token must have the target resource server's audience and minimal scope.
- Never forward wrong-audience tokens; use token exchange or appropriate credentials for downstream.
- Authorization needs to combine subject, actor/service, scope, and resource permissions; having service permission alone does not imply the user is permitted.
- mTLS/OAuth client authentication authenticates the service; the resource server must still check authorization.
- Audits must separately record subject, actor/client, workload, and resource without logging raw credentials.

### Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework, section 4.4](https://www.rfc-editor.org/rfc/rfc6749): Client Credentials Grant for clients accessing under their own authority.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject token, actor token, delegation, and `act` claim.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `sub`, `client_id`, audience claims, and JWT access token profile.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): authenticating clients via mTLS and binding access tokens to certificates.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices, token restriction, and credential protection.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): end-user identity, ID Tokens, and `azp` claim.
