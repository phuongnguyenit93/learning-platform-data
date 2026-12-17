# Preventing Confused Deputy When Calling Downstream Services

A **confused deputy** is a situation where a higher-privileged component is tricked into performing an action on behalf of a party lacking sufficient permissions. In multi-service architectures, this flaw commonly arises when Service A receives a request from a user or client, then calls Service B using Service A's own broad credentials without propagating or checking the original authorization context. Service B sees a trusted service principal and executes the action, even though the initiating user lacks that permission.

OAuth 2.0 mitigates this risk by binding access tokens to the appropriate resource/audience, scope, and subject/actor. When a service must call a downstream service on behalf of a user, the architecture can use token exchange/delegation to obtain a new token with the right audience and narrower permissions. If only the workload's identity is needed, a service token may be appropriate, but Service A must still verify the caller's permissions and Service B must constrain the actions that the service principal is allowed to perform.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, this lesson connects API authorization with audience, scope, access tokens, client identity, token exchange, and per-resource-server permission checks. Examples apply broadly to web, mobile, API gateways, and microservices; they do not depend on Java, Spring, or Spring Security.

## 1. What Is a Confused Deputy in Service Architectures?

A deputy is a component holding legitimate authority to access resources. It becomes "confused" when it fails to distinguish correctly who is requesting the action, which permissions were delegated, and which resources may be affected. A caller can cause the deputy to exercise its own permissions to bypass restrictions imposed on the caller.

Suppose there are three components:

- User Alice is only allowed to view her own records.
- Service A is a profile API holding credentials to call Service B.
- Service B is a document store allowing Service A to read many documents for business workflows.

Alice sends a request to Service A to fetch a record. If Service A calls Service B using a service token authorized to read all records without checking which documents Alice is permitted to view, Service B sees a trusted client and returns the data. Service A has used its broad authority to fulfill a request Alice was not permitted to make.

```mermaid
flowchart LR
    U[User Alice] -->|Requests to read document X| A[Service A: Profile API]
    A -->|Broad-privilege service token| B[Service B: Document Store]
    B -->|Returns document X| A
    A -->|Returns data| U
    R[Missing Alice permission check] -.-> A
    R -.-> B
```

The issue does not necessarily lie in whether Service A has valid credentials or Service B validates tokens properly. Both may be functioning correctly according to the credentials they received, yet the design lost the context of the original requester.

## 2. Why Can a Service's Credentials Become a Deputy?

A service often needs its own permissions to perform background jobs or access shared data. For example, Service A holds `documents.read` over a wide document set for aggregation workflows. This permission is valid for Service A's responsibilities, but does not automatically mean every user calling A inherits all of those permissions.

Common root causes:

- Service A reuses the same service token for all user requests.
- Service A does not verify the subject's permissions before calling downstream.
- Service B checks only the client/service identity without checking the required delegated context.
- An API gateway strips or replaces subject/tenant details while downstream still trusts the request.
- Clients can self-assert `user_id`, `role`, `tenant_id`, or permission headers that Service A forwards.
- Tokens have overly broad audiences so multiple APIs accept the same bearer token.
- Service A uses its own administrative permissions to perform actions on unauthorized requests.
- Service B treats a service principal as proof that the end user consented or is authorized.

Key rule: **service permissions and user permissions are two distinct contexts**. A service being permitted to call an API does not mean every caller of that service is permitted to request every operation the service can perform.

## 3. Distinguishing Subject, Actor, Client, and Resource

When a request traverses multiple services, distinguish the identities and targets:

| Component | Meaning | Example |
|---|---|---|
| Subject | Principal whose permissions or data are being evaluated | Alice, requesting to read a document |
| Actor | Component actually performing the current call | Service A |
| Client | OAuth client that requested the token | `profile-api` or `report-worker` |
| Resource / audience | API permitted to receive the access token | Service B: `https://api.example.org/documents` |
| Scope | Permissions granted to the token within the resource scope | `documents.read` |
| Resource owner | Principal holding authority over the resource per the model | Alice or the organization owning the document |

Subject and actor may be the same entity in a simple call, but differ in delegation. In the example above, Alice is the subject and Service A is the actor. Service B needs to know both who is being represented and which service is performing the action if policies require both.

Some token profiles represent the actor using the `act` claim or related contract claims. Never assume `sub` is always a user or always a client; meaning must follow the token profile published by the issuer. Resource servers must validate issuer, audience, token type, and claims before use.

## 4. Audience Restriction: Tokens Only for the Intended API

Audience is a critical boundary preventing a token from being used at an unintended service. If Service A receives a token whose `aud` targets A itself, A should not forward that exact token to Service B expecting B to accept it. Service B must reject tokens whose audience does not target B.

Example:

| Token | Audience | Valid recipient |
|---|---|---|
| User token sent to Service A | `https://api.example.org/profile` | Service A |
| Token intended for Service B | `https://api.example.org/documents` | Service B |
| Service token used for reporting API | `https://api.example.org/reports` | Reporting API |

Service A must not alter the `aud` claim in a JWT or forward the token to another API by changing headers. The token signature binds the payload; modifying the audience invalidates the signature. To obtain a token for Service B, A must request a new token from the AS via a supported flow, such as token exchange or separate client credentials scoped to that specific resource.

### One Token for Multiple APIs Increases Risk

If an access token carries multiple audiences, any resource server listed in the audience per the profile may be a valid recipient. This may be necessary in some systems, but expands where a leaked token can be used. Prefer per-resource tokens; use multi-audience tokens only when APIs share the same trust boundary, policies, and impact assessment.

## 5. Scope Does Not Replace Resource-Level Permission Checks

Scope typically describes the permission group granted to an access token, such as `documents.read`. Scope does not necessarily express fully which specific documents a user is allowed to read.

For example, a token has:

```json
{
  "iss": "https://id.example.org",
  "sub": "alice-123",
  "aud": "https://api.example.org/documents",
  "scope": "documents.read",
  "exp": 1796375700
}
```

The token may permit calling the document-reading API group, yet Service B must still verify whether Alice is permitted to read document `doc-77`, whether the document belongs to the right tenant, and whether the resource state permits access. Scope is a prerequisite per policy, not a blanket license to access every object.

With delegated tokens, the AS can issue scopes narrower than the permissions Service A possesses. For example, Service A holds permissions to read many documents, while the token exchanged for Alice carries only `documents.read` within Alice's permitted scope. If scopes cannot express per-resource bounds completely, Service B needs supplementary policies/ACLs.

## 6. Downstream Call Patterns and Risks

Not every service-to-service call needs to represent a user. Before choosing a token, clarify the request's purpose.

| Call pattern | Appropriate token/identity | Risks to control |
|---|---|---|
| Pure service background work | Workload's Client Credentials token | Service scopes/resources must be minimal; do not attach fake user identities |
| API acting on behalf of a user | Delegated token or policy-governed token exchange | Preserve exact subject, actor, audience, and delegated permissions |
| Service calling internal API with ops permissions | Service token with dedicated audience | Do not let arbitrary user requests trigger ops permissions exceeding policy |
| Gateway forwarding requests | Downstream-targeted token or protected context | Do not trust client-supplied headers; authenticate gateway and context integrity |
| Service needing broad data aggregation | Dedicated service principal and strict business policy | Do not use broad permissions in place of caller authorization |

## 7. Token Exchange for Calling Downstream on Behalf of a User

OAuth 2.0 Token Exchange (RFC 8693) provides a protocol for a client to exchange an existing security token for another token. In a multi-service architecture, Service A can send the subject token representing Alice and Service A's own actor identity to the AS. The AS evaluates policy and issues a new token targeted at Service B with restricted scopes/audience.

Common concepts in token exchange:

- `subject_token`: token representing the subject the client wants to represent.
- `subject_token_type`: token type of the subject token.
- `actor_token`: token representing the actor performing the exchange, if used by the flow/policy.
- `actor_token_type`: token type of the actor token.
- `requested_token_type`: output token type requested by the client.
- `audience` or `resource`: resource server the output token is intended for, per AS profile/capabilities.
- `scope`: permissions requested for the new token, always bounded by AS policy.

Illustrative token request example:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Authorization: Basic SERVICE_A_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=USER_ACCESS_TOKEN_FOR_SERVICE_A&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
actor_token=SERVICE_A_IDENTITY_TOKEN&
actor_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https%3A%2F%2Fapi.example.org%2Fdocuments&
scope=documents.read
```

This is a conceptual example. The AS may or may not require an actor token, may support `audience` instead of `resource`, and may enforce specific rules on token types. Clients must follow the AS contract; never assume every authorization server supports all parameters or all subject token types.

### Output Tokens Must Preserve Delegation Context

Output tokens should accurately represent subject, actor, and audience per the agreed profile. Conceptual example:

```json
{
  "iss": "https://id.example.org",
  "sub": "alice-123",
  "aud": "https://api.example.org/documents",
  "scope": "documents.read",
  "act": {
    "sub": "service-a"
  },
  "exp": 1796375100
}
```

In this example, Alice is the subject and Service A is the actor. The `act` claim is used per the token profile/AS semantics; the resource server must only trust it once the token is verified and the issuance contract defines its meaning clearly. Never inject `act` into a JWT on your own and treat it as valid delegation.

## 8. What Must the AS Check During Token Exchange?

Token exchange is not a mechanical token-swapping operation. The AS must decide whether the actor is authorized to represent the subject in accessing the requested resource.

Key checks:

1. Authenticate the client/actor calling the token endpoint.
2. Validate the subject token: issuer, signature or status, audience, expiration, and token type.
3. If an actor token is present, validate it and bind the actor to the client performing the exchange.
4. Check that the client/actor is permitted to exchange that subject token type.
5. Check that the subject holds appropriate permissions or consent for the action/resource.
6. Check that the requested audience/resource is within allowed policy.
7. Issue only scopes representing the intersection of subject permissions, actor/client permissions, and resource policy.
8. Apply appropriate token lifetimes; downstream tokens generally should not live longer than necessary.
9. Preserve subject/actor details needed for auditing and policy without losing delegation context.
10. Log an audit event without storing raw tokens.

The AS must not issue an output token broader than the subject token or permitted delegation rights merely because Service A holds strong client credentials. Client authentication proves who Service A is; it does not prove Alice consented or is allowed to access every resource.

## 9. Checking Permissions at Both Service A and Service B

Token exchange does not replace authorization at each service. Service A is the initial entry point and must check whether the caller is authorized to request the action. Service B is the resource server for downstream resources and must independently validate tokens and enforce its own policies.

### What Service A Must Check

- Input access token is intended for Service A: issuer, audience, expiration, signature/status, and token type.
- Subject/user is authorized to invoke this function.
- Requested resource belongs within the subject/tenant's scope.
- Service A is allowed to call Service B for this purpose.
- Output scope/audience is downscoped to the minimum necessary.
- Sensitive parameters such as tenant, owner, and record ID come from trusted sources and are validated.

### What Service B Must Check

- Input token was issued by a trusted AS and is intended for Service B itself.
- Signature/introspection, issuer, audience, expiration, and token type are valid.
- Scope suffices for the endpoint/action.
- Subject and actor are interpreted per the agreed profile.
- Actor is authorized to perform the action on behalf of the subject.
- Subject holds permission on the specific resource.
- Tenant/resource ownership and business state are valid.

Never assume Service A checked everything so Service B can skip authorization. Service B is the final defense boundary for the data it manages.

## 10. Service Permissions and Delegated Permissions Must Intersect

A safe policy model treats effective permission as the intersection of multiple bounds:

```text
Effective permission =
    subject permission
  ∩ actor/client delegation permission
  ∩ target resource policy
  ∩ requested scope
  ∩ tenant/resource constraints
```

This is a conceptual model, not a mandatory protocol formula. It means no single component may expand permissions beyond the remaining bounds. If Alice is only permitted to read documents in tenant A, Service A has system-wide read access, and Service B supports `documents.read`, the downstream token should still only permit reading within tenant A per policy.

If a mandatory condition cannot be proven, deny the operation or require an explicit authorization flow. Never fall back to broad defaults when subject, actor, or tenant is missing.

## 11. When to Use Client Credentials vs. Delegation?

### Client Credentials Fits When

- The task is performed by the workload itself, not representing a user.
- The API needs to know which service is calling and grants permissions to that service alone.
- A background process holds pre-administered permissions, such as a worker aggregating internal public metrics.
- Decisions do not depend on individual user permissions.

Example: a midnight worker aggregates system metrics and writes results to a reporting API. The token carries the worker's `sub`/client identity and the reporting API's audience.

### Delegated Token / Token Exchange Fits When

- A user initiates an action and their permissions must be preserved across services.
- Downstream needs to check the actual subject, not merely the calling service.
- Service A needs a token with a dedicated audience for Service B.
- Scopes must be narrowed to the requested operation or resource.
- Audits must record both the user and the executing service.

Example: Alice chooses to download her document. Service A checks Alice's permissions and exchanges the token so Service B reads only documents within permitted bounds. Service B re-checks subject/actor, scope, audience, and document ACLs.

Do not use token exchange merely because an architecture has multiple hops. If a task belongs entirely to service authority without user context, Client Credentials with narrow scopes/resources can be simpler and more appropriate.

## 12. Do Not Trust Caller-Asserted Headers

A common mistake is Service A receiving headers such as:

```http
X-User-Id: alice-123
X-Role: administrator
X-Tenant-Id: tenant-42
```

If external callers can set these headers themselves and Service A forwards them to Service B, an attacker can spoof subject, role, or tenant. A header does not become proof of identity merely because it travels inside an internal request.

Controls:

- Strip or overwrite caller-sent identity headers at the trust boundary.
- Construct context only from verified tokens or authenticated internal sources.
- If forwarding context outside a token, use an authenticated, integrity-protected service-to-service channel; downstream must know exactly which gateways/services are authorized to assert context.
- Do not trust internal IP addresses as the sole proof.
- Avoid setups where multiple proxies can append headers of the same name without canonicalization rules.
- Audit the origin of subject/actor/tenant context.

Whenever possible, use AS-signed access tokens with explicit audience and claims rather than inventing ad-hoc authorization headers. If internal assertions are unavoidable, maintain a dedicated contract covering issuer, signature, audience, expiration, replay protection, and issuance authority.

## 13. API Gateways and Microservice Chains

API gateways commonly validate incoming tokens and route requests to services. A gateway may act as a resource server or the first policy enforcement point, but is not implicitly authorized to turn a client's token into a valid token for all downstream services.

Common models:

| Model | How it works | Protection requirements |
|---|---|---|
| Each service validates its own token | Client sends a token with the right audience to the target service | Token audience/scope matches each service; service validates independently |
| Gateway exchanges token | Gateway exchanges the incoming token for a downstream-targeted token | AS checks subject/actor, audience, and scope; gateway is authorized to exchange |
| Gateway creates internal context | Gateway validates token and sends protected assertions/context | Downstream verifies origin and integrity; headers cannot be spoofed by callers |
| Pure Service Credentials | Gateway/service calls downstream under workload identity | Use only when action belongs to service authority, without impersonating users |

In an A → B → C chain, each hop needs clear boundaries: whom the current token is for, who the subject is, which service is the actor, which scopes are retained, and what the next API must check. Never forward an unrestricted bearer token throughout the entire system out of convenience.

## 14. Token Exchange and Downscoping

**Downscoping** means reducing a new token's permissions compared to the input permissions or what the client could request. For example, an incoming token allows `documents.read documents.share`, whereas the current operation only needs `documents.read`; the token sent to Service B should carry only the read scope.

The AS can apply downscoping based on:

- Scope requested in token exchange.
- Downstream resource/audience.
- Subject token and original permissions.
- Actor/client delegation policy.
- Specific tenant or resource if the AS has sufficient context and support.
- Shorter lifetime for the downstream token.

Not every AS supports per-object restrictions inside tokens. In such cases, Service B must still enforce ACLs/policies at processing time. Never stuff resource details into claims and then skip checking authoritative data sources.

## 15. Token Protection and Sender Constraints

A downstream token is still a credential. If using bearer tokens, anyone holding the token can use it during its lifetime unless additional binding mechanisms apply. Controls:

- Use short-lived access tokens with narrow audiences.
- Transmit tokens over TLS; never place them in URLs or logs.
- Never send tokens to hosts outside the resource allowlist.
- Use mTLS-bound or DPoP-bound access tokens when appropriate to bind tokens to client keys/certificates.
- Store tokens in secure memory/stores with restricted read access.
- Do not share tokens across unrelated workloads.
- Revoke tokens/families upon compromise detection per AS capabilities.

Sender constraints do not replace audience, scope, or authorization. They prove the sender possesses the associated key/certificate, yet the resource server must still check subject, actor, and permissions on the resource.

## 16. Auditing: Recording Who Requested and Which Service Executed

In multi-hop systems, logging only "Service A called Service B" is insufficient if the action was performed on behalf of a user. Logs should distinguish:

- Subject: user or workload affected by the action.
- Actor: service directly making the call.
- Client: OAuth client requesting the token.
- Audience/resource: API receiving the token.
- Scope/permission: permissions used.
- Resource ID and tenant checked.
- Correlation/trace ID linking hops.
- Authorization outcome and denial reason as a safe code.

Never log raw access tokens, refresh tokens, client secrets, or assertions. If token correlation is needed in audits, use `jti` or a protected fingerprint per policy. Logs require appropriate access controls, retention periods, and tamper protection.

## 17. End-to-End Example: Service A Calls Service B on Behalf of Alice

Suppose Alice signs into the document portal and wants to download `doc-77`. The portal calls Service A; Service A needs to retrieve content from Service B.

1. The client sends an access token whose audience is Service A.
2. Service A validates the token: issuer, signature/status, audience, expiration, and scope.
3. Service A identifies the subject as Alice from the verified token, never using a client-sent `X-User-Id`.
4. Service A verifies Alice has permission to download `doc-77` in the corresponding tenant.
5. Service A determines the downstream operation requires only `documents.read`.
6. Service A calls AS token exchange with the subject token, actor identity, and Service B resource per policy.
7. The AS validates the input token, client/actor, delegation permission, and resource/scope request; issues a new token targeted at Service B.
8. Service A sends the new token to Service B over TLS.
9. Service B validates issuer, audience, expiration, token type, scope, and subject/actor per profile.
10. Service B checks Alice's permission on `doc-77` and that tenant; only then returns the content.
11. Audits log Alice as subject, Service A as actor, Service B as resource server, and the outcome.

```mermaid
sequenceDiagram
    participant U as Alice
    participant C as Client
    participant A as Service A
    participant AS as Authorization Server
    participant B as Service B
    C->>A: Request doc-77 + token for Service A audience
    A->>A: Verify token and check Alice's permission on doc-77
    A->>AS: Token exchange: subject token + actor + resource B + scope documents.read
    AS->>AS: Verify subject/actor, delegation policy, and audience/scope
    AS-->>A: Access token for Service B audience, restricted permissions
    A->>B: Request doc-77 + delegated access token
    B->>B: Verify token, audience, scope, subject/actor, and ACL
    B-->>A: Content if permitted
    A-->>C: Result
```

If the AS does not support token exchange, another protected delegation design can be used, or Service B can accept signed context from Service A under a dedicated contract. Never forward a Service A audience token and alter `aud`, or use a broad service token without checking subject permissions.

## 18. Safe Denials and Common Errors

| Situation | Correct behavior |
|---|---|
| Input token intended for Service A sent directly to Service B | Service B rejects due to audience mismatch |
| Service A cannot determine a trusted subject | Do not perform the action on behalf of a user |
| Subject lacks permission on resource | Deny before calling downstream, or downstream denies per policy |
| Actor not permitted to exchange subject token | AS rejects token exchange |
| Requested scope exceeds permitted delegation | AS issues only policy-permitted scope subset or denies |
| Token exchange returns an audience other than Service B | Service A does not send that token to B; reports configuration/policy error |
| Caller-sent user/role headers | Ignore or strip at trust boundary; use only verified context |
| Service B does not understand actor claim | Deny or apply explicit service identity policy; do not guess |
| Downstream cannot reach AS | Do not skip token checks; apply appropriate cache/fail-closed policy |

Do not return overly detailed responses to callers about whether resources exist or internal permissions if doing so leaks data. Use 401 for invalid tokens, 403 for valid tokens with insufficient permissions, or resource-concealing responses per API policy.

## 19. Anti-Patterns to Avoid

| Anti-pattern | Why dangerous | Fix |
|---|---|---|
| Using a broad service token for all user requests | Service becomes a deputy exercising its own authority in place of the user | Check subject and use delegated tokens/downscoping when needed |
| Forwarding the client's exact access token to all services | Audience and scope may not target downstream | Token exchange or per-resource tokens |
| Editing `aud` inside a JWT | Signature becomes invalid; disabling verification creates a critical vulnerability | Request a new token from the AS |
| Trusting `X-User`, `X-Role`, `X-Tenant` from the Internet | Callers can spoof context | Validate tokens/assertions and strip untrusted headers |
| Checking only client ID, ignoring subject | Loses individual user permissions | Preserve subject/actor context and delegation policy |
| Assuming `documents.read` scope permits reading all documents | Scope does not replace object-level authorization | Check ACL, tenant, ownership, and resource state |
| Letting API B trust that API A checked everything | A flaw in A can expose B's data | B independently validates tokens and enforces its own policy |
| Issuing downstream tokens with full service permissions | Downstream receives unnecessarily broad authority | Downscope by operation/resource |
| Merging user and service identity into an ambiguous claim | Audits and policies cannot distinguish who did what | Use subject/actor per an agreed profile |
| Using token exchange without policy enforcement | AS becomes an unrestricted token mint | Verify subject, actor, resource, scope, and delegation |
| Logging tokens for tracing | Logs become a credential store | Log `jti`/protected fingerprints and correlation IDs |

## 20. Anti-Confused-Deputy Design Checklist

- Does the system distinguish subject, actor, client, and resource?
- Does Service A validate incoming tokens and confirm audience targets A itself?
- Does Service A check subject permissions on the action/resource before calling downstream?
- Does Service B validate tokens targeted specifically at B, rejecting A's tokens?
- Are scopes restricted to the necessary actions?
- Are audiences/resources narrow and canonical per API?
- When delegation is needed, is token exchange or a trusted assertion mechanism in place?
- Does the AS verify subject tokens, actors, client registrations, and delegation policies?
- Do output tokens preserve accurate subject/actor semantics and appropriate lifetimes?
- Does Service B enforce object-level authorization, tenant isolation, and ownership?
- Are caller-sent identity headers stripped/overwritten at trust boundaries?
- Is forwarding bearer tokens to non-audience APIs prevented?
- Are Client Credentials for service tasks clearly distinguished from delegated access on behalf of users?
- Do API gateways/downstream services have an explicit identity context contract and channel authentication?
- Are sender constraints, short token TTLs, and secret protections evaluated against risk?
- Do audit logs record subject, actor, client, resource, scope, and correlation ID without storing raw tokens?
- Have tests verified audience mismatch, insufficient subject permissions, unauthorized actor delegation, overly broad scopes, wrong tenants, and spoofed headers?

## 21. Reference Standards

- **OAuth 2.0 – RFC 6749:** access tokens, client authentication, scopes, and authorization framework.
- **OAuth 2.0 Token Exchange – RFC 8693:** subject tokens, actor tokens, token types, delegation, and token exchange.
- **Resource Indicators for OAuth 2.0 – RFC 8707:** explicitly specifying the resource server an access token is issued for.
- **JWT – RFC 7519:** claims and audiences in JWT tokens.
- **JWT Profile for OAuth 2.0 Access Tokens – RFC 9068:** JWT access token profile and validation rules at resource servers.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** token scoping, client protection, and mitigating token substitution risks.
- **Bearer Token Usage – RFC 6750:** transmitting bearer tokens and resource access error handling.

Confused deputy arises when a service exercises its own privileges without preserving the caller's subject context and authorization bounds. To prevent this flaw, every service must validate tokens intended for itself, check permissions on specific resources, and call downstream only with tokens carrying the right audience and scope. When acting on behalf of a user is required, token exchange or a verified delegation mechanism keeps subject and actor clear; broad service credentials must never substitute for user permissions.