# Workload Identity Federation and Token Exchange

Workloads such as services, background jobs, pods in Kubernetes, or cloud functions often need to call APIs in other systems. If every workload holds a static client secret or API key, provisioning, rotating, and revoking secrets becomes an operational burden and increases the blast radius if credentials leak.

Workload identity enables a system to recognize a workload based on identity proof issued by a trusted environment or organization. Token exchange allows an authorization server to accept an existing security token, verify identity and policy, and issue a new token tailored to the target resource. Combining both mechanisms lets workloads use short-lived identities to obtain narrowly scoped credentials for each service.

**Workload identity federation determines which workload is trusted; token exchange converts that proof into a token suited for the API to be called.** Both steps must be bound by explicit issuer, subject, audience, client, and authorization policies.

## 1. What Is Workload Identity?

Workload identity is an identity assigned to a running software component, such as:

- A microservice processing orders.
- A Kubernetes service account attached to a pod.
- A scheduled batch job.
- A serverless function.
- A CI/CD pipeline needing access to a registry or deployment service.
- A workload running on a virtual machine or container platform.

Workload identities typically carry attributes such as issuer, subject, namespace, service account, workload name, environment, or tenant. These attributes let the system distinguish a production service from a test service, or a job permitted to read data from a job only allowed to write logs.

Workload identity differs from user identity. Users can log in interactively and have sessions and consent. Workloads typically authenticate automatically without a user sitting at a screen and require credentials provisioned, rotated, and revoked by infrastructure. Long-lived user tokens should not be used as shared credentials for services.

### 1.1. Sources of Identity Proof

An environment can provide identity proof through several mechanisms:

- **OIDC workload token:** the platform issues a signed JWT, typically containing `iss`, `sub`, `aud`, and claims describing the workload.
- **Kubernetes projected service account token:** a pod receives a time-limited token with configured audience and a subject tied to its service account.
- **Cloud workload identity:** the cloud environment provides a credential or token identifying the workload, which is then federated with IAM or an authorization server.
- **SPIFFE/SVID:** a workload receives an identity per SPIFFE ID; an SVID can be an X.509 certificate or a JWT, depending on the deployment model.
- **mTLS client certificate:** a workload proves its identity using the private key corresponding to an issued and trusted certificate.

These sources do not share the same format or protocol. An authorization server may trust OIDC JWTs directly, verify certificates via a separate mechanism, or require a federation service to convert the proof into a suitable token. Do not assume every workload identity can be sent directly to the same token endpoint.

## 2. Federating Workload Identity with a Trusted Issuer

When receiving an external workload token, the authorization server must decide which workload that token represents within the organization's trust domain. This process is often called workload identity federation or identity mapping.

A typical federation workflow includes:

1. The organization registers allowed issuers, such as a cluster's OIDC issuer or a CI platform.
2. The authorization server retrieves metadata and public keys from a trusted source, or configures trust anchors appropriately for the platform.
3. Upon receiving a token, the server verifies the signature and required claims.
4. The server checks issuer, audience, expiration, and additional constraints.
5. The server maps the subject and workload attributes to an internal principal.
6. Policy determines which token types, target APIs, and permissions that principal may exchange for.

Illustrative workload token example:

```json
{
  "iss": "https://cluster.example/oidc",
  "sub": "system:serviceaccount:orders:order-worker",
  "aud": "https://identity.example/token-exchange",
  "iat": 1796407500,
  "exp": 1796408100,
  "namespace": "orders",
  "service_account": "order-worker"
}
```

The claims in the example depend on the issuer and platform. Do not assume `namespace` or `service_account` claims are always present or share identical names across all environments. Mapping rules must rely on a verified claim contract.

### 2.1. Constraining Issuer and Subject

Checking the signature alone is not enough. The authorization server must verify:

- `iss` exactly matches a registered issuer.
- `sub` matches an allowed workload or subject pattern.
- `aud` is intended for the exact federation or token exchange service.
- `exp` and `nbf` are valid; timestamps are checked with bounded clock skew.
- Signing algorithm and key belong to the trusted configuration.
- Claims regarding environment, namespace, service account, or repository satisfy policy.

Do not use overly broad subject rules such as accepting any subject from an issuer. One issuer can issue tokens for many namespaces, repositories, projects, or workloads with differing trust levels. If every subject maps to a privileged principal, a misconfiguration in one workload can expose the entire environment.

### 2.2. Audience Prevents Token Misuse

Workload tokens are typically issued with an audience specific to the receiving or exchanging service. A token with an audience for a different API should not be accepted merely because its signature is valid.

For example, a token with `aud=cluster-api` is not automatically valid as proof for `identity.example/token-exchange`. The authorization server must verify that the audience matches its own role. When issuing the target token, the server must also restrict audience or resource so the new token can only be used at the required service.

## 3. Token Exchange under OAuth 2.0

OAuth 2.0 Token Exchange is described in RFC 8693. It defines how a client sends a security token to the token endpoint and asks the authorization server to issue another token.

Token exchange typically uses the grant type:

`urn:ietf:params:oauth:grant-type:token-exchange`

Key parameters:

| Parameter | Role |
|---|---|
| `grant_type` | Indicates the request uses token exchange |
| `subject_token` | Token representing the subject on whose behalf the client wants access |
| `subject_token_type` | URI identifying the type of subject token |
| `actor_token` | Optional token representing the actor performing the action |
| `actor_token_type` | URI identifying the actor token type |
| `requested_token_type` | Type of token the client wants to receive |
| `audience` | One or more audiences for which the new token is intended |
| `resource` | Target resource server or resource per the resource indicators mechanism |
| `scope` | Permissions the client requests in the new token |

Common token type URIs:

- `urn:ietf:params:oauth:token-type:access_token`
- `urn:ietf:params:oauth:token-type:refresh_token`
- `urn:ietf:params:oauth:token-type:id_token`
- `urn:ietf:params:oauth:token-type:jwt`
- `urn:ietf:params:oauth:token-type:saml2`

Support for each token type and parameter depends on the authorization server. Not every server supports every token type or every combination of audience, resource, and scope.

### 3.1. Subject Token and Actor Token

`subject_token` represents the subject for whom access is requested. `actor_token` represents the actor acting on behalf of the subject. Actor token is optional; send it only when the authorization model has a separate actor and the authorization server supports it.

Examples:

- Service A calls an API using Service A's own identity: A's workload token can be the subject token; an actor token is not necessarily required.
- Service A calls an API on behalf of user Lan: Lan's access token is the subject token, while Service A's workload identity token can be the actor token.
- A CI/CD job deploys an application: the job's token is the subject token if the job accesses as itself; policy can restrict deployment to a single project or environment.

Distinguishing subject and actor preserves the context of "who gets access" and "which component is performing the action." Never arbitrarily replace subject with actor, as that can turn workload permissions into user permissions or vice versa.

### 3.2. Token Response

A successful token exchange response may look like:

```json
{
  "access_token": "<issued-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

This is an illustrative example. The authorization server may return additional fields, and the new token may be a JWT or an opaque token. The client must verify token type, expiration, scope, and audience per the server's contract. Do not infer that token exchange always returns a refresh token or ID token.

## 4. Workload Identity Federation and Token Exchange Flow

A common architecture has a workload obtain a short-lived token from its environment, then exchange that token for an access token targeting a destination API.

```mermaid
sequenceDiagram
    participant W as Workload
    participant P as Platform identity issuer
    participant AS as Authorization server
    participant API as Resource API

    W->>P: Request workload identity token
    P-->>W: Short-lived token with federation audience
    W->>AS: Token exchange + subject_token
    AS->>AS: Verify issuer, subject, audience, expiry
    AS->>AS: Map principal and evaluate policy
    AS-->>W: Access token for target API
    W->>API: Request with new access token
    API->>API: Verify token and permissions
    API-->>W: Response
```

Key steps:

1. The workload obtains short-lived credentials from its managed environment.
2. The workload sends the token to the token endpoint over TLS.
3. The authorization server authenticates the client using its registered method, if required.
4. The authorization server verifies the subject token and maps it to an internal principal.
5. The server evaluates audience, resource, scope, actor, and policies.
6. The server issues a target token with appropriate permissions and lifetime.
7. The workload calls the API using the new token.
8. The resource server verifies the token per its own profile and policies.

Token exchange does not automatically grant permission merely because the incoming token is valid. The authorization server can deny the request if the workload is not allowed to access the resource, requests scopes exceeding policy, or the actor is not authorized to act for the subject.

## 5. Illustrative Token Exchange Request

A request may use `application/x-www-form-urlencoded` at the token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<url-encoded-workload-token>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Ajwt
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=orders-api
&scope=orders%3Aread
```

An actual request must properly form-encode parameters rather than manually concatenating strings with tokens. If the workload is a public client or uses another authentication method, the client authentication portion changes according to registration. Do not embed static client secrets in container images, source code, or environment variables that can leak through dumps and logs.

If an actor token is used, the client adds `actor_token` and `actor_token_type`. The server must verify the actor token independently, then evaluate the relationship between subject and actor. If there is no separate actor, these two parameters do not need to be sent.

## 6. Client Authentication Differs from Subject Token

These pieces of information are frequently confused:

- **Client authentication** identifies which OAuth client is calling the token endpoint and proves the client's identity via its registered method.
- **Subject token** provides identity proof for the subject on whose behalf the client wants to exchange.
- **Actor token** (if present) provides identity proof for the component acting on behalf of the subject.

A workload may use a workload identity token as the subject token while still needing separate OAuth client authentication. In some architectures, the workload token itself also serves as client authentication; that depends on mechanisms supported by the authorization server and must be explicitly defined. Never assume the subject token replaces client authentication.

For confidential clients, methods may include `private_key_jwt`, mTLS, or securely managed client secrets if policy permits. For workloads with platform-issued identities, asymmetric authentication or federation typically avoids shared secrets. Always adhere to client registration metadata and configuration.

## 7. Restricting Permissions of the New Token

Token exchange can issue a new token with narrower permissions than the incoming token. This is a major benefit in multi-service architectures: a workload's token does not need access to the entire system; it only needs enough to request a token for a specific API.

The authorization server should evaluate:

- The principal mapped from the subject token.
- The client requesting the exchange.
- The actor, if present.
- Target audience or resource.
- Requested scope and maximum allowed scope.
- Tenant, namespace, project, environment, or contextual attributes.
- Lifetime of the subject token and lifetime policy for the new token.
- Revocation status, risk, and additional conditions.

The new token's permissions should be no broader than what policy allows from the subject, actor, and client. It is not necessary to copy every scope from the incoming token. The server may grant only `orders:read` even if the incoming workload token has a broader claim set, if that is the defined policy.

### 7.1. Audience and Resource

Audience specifies the API or recipient permitted to use the token. Resource indicators allow the client to specify the target resource server using the `resource` parameter when supported by the authorization server. Whether using `audience` or `resource`, the goal is to avoid issuing tokens usable across every API.

A token intended for `orders-api` should not be accepted at `payments-api`. Resource servers must verify their own audience, not just the signature.

### 7.2. Scope and Lifetime

Scope should reflect the minimum action needed. For example, a service that only reads orders requests `orders:read`, not `orders:admin`. The new token should have a short TTL suited to the workload and task.

If the subject token is close to expiring, the server needs a policy for the new token's lifetime. Do not inadvertently allow a short-lived token to mint a chain of long-lived tokens outliving the original identity unless authorization policy explicitly permits it.

## 8. Expressing Subject and Actor in the New Token

RFC 8693 defines the `act` claim to describe the actor in the issued token. This claim can be nested to represent a delegation chain. The `may_act` claim may appear in a subject token to indicate that a specific actor is permitted to act for the subject per the issuer's policy.

Illustrative payload example:

```json
{
  "iss": "https://identity.example",
  "sub": "user-482",
  "aud": "orders-api",
  "scope": "orders:read",
  "act": {
    "sub": "service:order-worker"
  },
  "exp": 1796408100
}
```

Here, the subject is the user, and the actor is the workload executing the request. The resource server must understand the issuer's token profile and delegation policy. Do not see an `act` claim and assume every action by the actor is permitted; scope, audience, and resource-level permissions must still be verified.

Nested actor chains can describe multiple delegation tiers, but depth limits and clear parsing rules are required. Otherwise, logs and authorization decisions become confusing, and you risk mistaking the immediate actor for the initial actor.

## 9. Example: A Service Calling an API on Behalf of a User

A user logs in to a web app and receives an access token with `orders:read`. The app calls Service A. Service A needs to access Orders API on behalf of the user, but should not use the user's token as a generic credential across every downstream service.

A token exchange flow could be:

1. Service A receives the user's access token over a protected channel.
2. Service A obtains its own workload identity token from the platform.
3. Service A sends the user access token as the subject token and its workload identity token as the actor token.
4. The authorization server verifies both tokens and checks that Service A is permitted to represent the user in this context.
5. The server issues an access token specifically for Orders API with scope `orders:read`.
6. Service A calls Orders API using the new token.
7. Orders API verifies issuer, audience, expiration, scope, and resource policies.

The target token represents the user as subject and Service A as actor. Consequently, audit logs can record both the person on whose behalf access occurred and the workload making the request. If Service A is not authorized to represent the user, the exchange must be rejected even if each incoming token is individually valid.

## 10. Example: A Workload Accessing an API as Itself

A reporting job needs to read data from the Reporting API. The job runs in the `analytics` namespace with service account `report-reader`. The platform issues a short-lived OIDC token whose subject is tied to the service account and whose audience is intended for the identity broker.

The job sends the token as a subject token to the authorization server. The server maps the issuer, namespace, and service account to principal `analytics-report-reader`, then issues an access token only with audience `reporting-api` and scope `reports:read`.

If the job moves to the `sandbox` namespace or uses a different service account, the subject mapping no longer matches and the exchange is rejected. This prevents a test workload from mistakenly using a production identity.

## 11. Risks and Countermeasures

| Risk | Consequence | Countermeasure |
|---|---|---|
| Trusting issuers too broadly | Unintended workloads can be federated | Allowlist issuers and verify metadata/keys |
| Overly broad subject mapping | Multiple workloads receive the same privileged principal | Constrain subject, namespace, project, and environment |
| Wrong audience | Token used at another service | Verify input audience and restrict output audience |
| Stolen incoming token | Attacker can request new tokens | Short TTL, protect storage, anti-replay, and sender constraints when appropriate |
| Scope escalation | New token has permissions beyond needs | Maximum permission policy, scope allowlist, and delegation evaluation |
| Confusing client authentication with subject token | Valid token used in the wrong role | Verify client, subject, and actor separately |
| Unauthorized actor | Workload acts on behalf of a user without permission | Bind actor-subject and check `may_act` if used |
| Unbounded token exchange chains | Permissions and identities hard to trace | Limit delegation depth, TTL, and exchangeable token types |
| Token leaked in logs | Credentials can be replayed | Redact tokens and secrets in logs, traces, and metrics |
| Asynchronous revocation | Target token remains accepted after original identity is revoked | Short TTL, introspection/denylist, or appropriate session state |

### 11.1. Replay Prevention and Credential Protection

Workload tokens should have short lifetimes and a dedicated audience for the exchange service. Never store tokens in images, source control, or logs. If supported by the platform, use sender-constraining mechanisms such as mTLS or proof-of-possession per protocol. The authorization server can track `jti` or credential state when it needs to restrict reuse of stolen tokens.

Incoming tokens should not be usable unlimited times if risk requires single use or a short window. However, anti-replay policies must be compatible with legitimate workload retries; a request that times out after server processing needs idempotent handling or obtaining a fresh token via a clear workflow.

### 11.2. Revocation and Changing Trust Mappings

When a workload is compromised, an organization may need to revoke current tokens, disable a service account, remove an issuer, or alter mappings. These changes do not automatically make every already-exchanged access token disappear.

Resource servers verifying JWTs offline may continue accepting target tokens until expiration. For sensitive operations, state checking, short token TTLs, or denylists are required. Emergency procedures are also needed when an issuer's signing key is compromised and verifiers are caching JWKS.

## 12. Operating Trust and Token Exchange

A workload identity deployment should manage trust as critical security configuration:

- Maintain an allowlist of permitted issuers per environment.
- Verify issuer and audience using exact comparison.
- Rotate keys and control JWKS cache age.
- Manage subject-to-principal mappings with review and auditing.
- Separate production, staging, and development.
- Set allowed scopes, resources, TTLs, and exchangeable token types per workload.
- Record client, subject, actor, audience, scope, issuer, and exchange outcomes using safe metadata.
- Maintain procedures to revoke workload identities when a service account, job, or platform is compromised.
- Monitor verification failures, denied exchanges, scope escalation attempts, and abnormal token exchange rates.

Never write raw tokens to logs. When correlation is needed, use transaction IDs or hashes designed not to act as credentials. Logs should suffice to investigate who exchanged a token for whom, for which resource, and under which policy, without disclosing incoming or outgoing tokens.

## 13. Testing the Design

Both success and failure cases should be tested:

- Workload tokens from a trusted issuer with correct subject and audience must be exchanged per policy.
- Tokens from unregistered issuers must be rejected.
- Subjects belonging to another namespace or service account must be rejected.
- Expired tokens, tokens before `nbf`, invalid signatures, or algorithms outside the allowlist must be rejected.
- Tokens with an audience for another API must not be accepted as subject tokens if policy requires a dedicated exchange audience.
- Incorrect client authentication must be rejected even with a valid subject token.
- Invalid actor tokens or actors not permitted to represent the subject must be rejected.
- Requested scopes exceeding allowed permissions must be rejected or downscoped per published policy.
- Output audience/resource must be restricted to the exact target API.
- Target tokens expire per configured TTL and cannot be used at other APIs.
- Revoked mappings must block new exchanges; separately test the effect on already-issued target tokens.
- Simulate token exchange timeouts and retries; confirm no excessive permissions or misleading duplicate audit events occur.
- Inspect logs and traces to ensure tokens, client secrets, and private keys are never recorded.

Metrics to monitor include exchange counts by workload and issuer, rejection rates by cause, granted scopes, target audiences, new token lifetimes, wrong-audience token usage attempts, and latency from workload revocation until APIs stop accepting target tokens.

## 14. Principles to Remember

- Workload identity is the identity of a service, job, pod, or function; credentials should be short-lived and issued by a trusted environment.
- Federation links external issuers and subjects to internal principals; token exchange issues new tokens per policy for target resources.
- RFC 8693 distinguishes subject token and actor token; an actor token is needed only when an actor acts on behalf of a subject.
- Client authentication, subject token, and actor token play distinct roles and must be verified per contract.
- Issuer, subject, audience, lifetime, and signing keys must be strictly verified before mapping identities.
- New tokens need minimum audience/resource and scope plus appropriate TTL; never automatically copy broad permissions.
- The `act` claim helps record the actor, but does not replace authorization decisions.
- Revoking a workload identity does not automatically delete already-issued target tokens; TTLs, status checks, or supplementary revocation mechanisms are needed.
- Protect tokens, keys, and logs; monitor the entire path from workload identity to target API.

A sound architecture can clearly explain which workload is calling an API, where that identity is trusted from, which resource the new token was issued for, and why the granted permissions are just enough for the task at hand.
