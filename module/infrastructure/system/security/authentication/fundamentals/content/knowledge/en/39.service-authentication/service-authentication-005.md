# OAuth between services — Client authentication and access authorization between services

> **Chapter:** Service authentication  
> **Topic:** OAuth between services  
> **Scope:** A lesson in the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson focuses on authentication and authorization for service-to-service communication using OAuth 2.0: client identity, Client Credentials Grant, client authentication methods, access tokens, scopes, audiences, token lifecycles, and how resource servers verify permissions.

## 1. What is OAuth between services?

**OAuth between services (service-to-service OAuth)** is a pattern in which an application or workload acting on its own behalf obtains an access token from an Authorization Server (AS) and uses that token to call a Resource Server (RS) API. No end user directly participates in every call; the service client authenticates its own identity with the AS using a registered method.

For example, `order-service` needs to call `inventory-service` to check stock quantities. `order-service` sends a request to the token endpoint using its registered client identity. The AS verifies the client, checks granted scopes, and issues an access token with an audience targeting `inventory-api`. `order-service` sends the token to the inventory API. The resource server validates the token and policy, and permits only inventory read operations within the granted scope.

This flow typically uses the **OAuth 2.0 Client Credentials Grant**. The client does not represent a user; the token expresses the application/workload's permissions under the contract between the client, AS, and resource server.

### Learning objectives

After this lesson, learners can:

1. Describe the roles of the client, Authorization Server, and Resource Server in service-to-service OAuth.
2. Distinguish client authentication at the token endpoint from authorization at the API.
3. Implement the Client Credentials Grant properly for confidential clients.
4. Compare client secret, `private_key_jwt`, mutual TLS, and workload identity federation.
5. Design scopes and audiences following the least privilege principle.
6. Distinguish opaque tokens from JWT access tokens and validate each type properly.
7. Manage token lifetime, rotation, revocation, caching, and secret storage.
8. Distinguish machine identities from delegated user identities and OIDC logins.
9. Defend against token theft, replay, confused deputy, and privilege escalation.
10. Build testing and monitoring for inter-service communication.

## 2. Roles in service-to-service OAuth

| Role | Responsibility | Example |
| --- | --- | --- |
| **Client** | Service calling an API; authenticates with AS and requests tokens | `order-service` |
| **Authorization Server (AS)** | Verifies client, enforces policy, and issues access tokens | Identity platform |
| **Resource Server (RS)** | Receives token, validates token, and enforces authorization | `inventory-api` |
| **Resource owner** | Entity owning permissions on the resource; in Client Credentials, not necessarily a signed-in user | Organization owning inventory |
| **Client registry** | Stores client identity, credentials, grants, and policies | Registration of `order-service` with AS |

The term "client" does not mean a browser or end user. In this flow, the client is a service with a managed identity and credentials.

The AS and RS can be two separate systems or two components of the same platform. Regardless of deployment, responsibilities must remain distinct: the AS decides which tokens are issued to which clients, and the resource server decides whether a token holds sufficient permissions for a specific request.

## 3. How does client authentication differ from authorization?

Service-to-service OAuth involves at least two decisions:

1. **Client authentication at the AS:** the client proves it controls registered credentials, such as a secret, private key, or client certificate.
2. **Authorization at the RS:** the resource server checks whether the access token is valid, intended for this API, and contains sufficient permissions for the requested action/resource.

For example, `order-service` authenticates successfully with the AS. That does not mean it can call every API. The AS might issue only the `inventory.read` scope; `order-service` must not be able to use this token to call `inventory.adjust` or `payments.refund`.

OAuth 2.0 is an authorization framework. In the Client Credentials Grant, the token typically expresses the permissions of the client/workload. Do not describe this access token as proof of an end user logging in. When user login and authentication are required, use a flow suitable for OpenID Connect or another user authentication mechanism.

## 4. When to use the Client Credentials Grant?

Client Credentials is suitable when:
- A service calls an API using the workload's own permissions;
- No end user needs to consent or be represented in the request;
- The client can protect credentials in a backend or managed execution environment;
- The AS can issue workload-specific scopes/audiences;
- The lifecycle and ownership of the client identity are governed.

Examples:
- `billing-worker` calls `invoice-api` to generate invoices on a schedule;
- `report-service` reads aggregated data from `analytics-api`;
- A CI/CD workload requests a short-lived token to deploy to an authorized environment;
- `notification-service` calls a notification-sending API with limited scopes.

Do not use Client Credentials just because it is easy to implement if the request actually requires the permissions of a signed-in user. If an action must be attributed to a user, choose an appropriate delegated flow or token exchange that binds the user context.

## 5. Client Credentials Grant flow

Conceptual standard flow:

~~~mermaid
sequenceDiagram
    participant C as order-service (Client)
    participant AS as Authorization Server
    participant RS as inventory-api (Resource Server)
    C->>AS: POST /token + client authentication + grant_type
    AS->>AS: Verify client and policy
    AS->>AS: Check grant, scope, and resource
    AS-->>C: Short-lived access token
    C->>RS: API request + Bearer access token
    RS->>RS: Validate token, audience, scope, and state
    RS-->>C: Return only permitted data/actions
~~~

Steps:
1. The client fetches credentials from a secret manager, key store, or workload identity provider.
2. The client connects to the token endpoint over TLS.
3. The client sends `grant_type=client_credentials` and authenticates using the registered method.
4. The AS verifies the client, status, permitted grant, resource/audience, and scope.
5. The AS issues an access token with an appropriate lifetime and permissions.
6. The client sends the token to the resource server over TLS.
7. The RS validates the token according to its token type and policy.
8. The RS checks permissions on the API/resource, then executes or denies.

The client never sends a user's password in this flow. There is no authorization code or browser redirect as in the Authorization Code Flow.

## 6. Client registration and creating service identities

Before obtaining tokens, every workload needs a governed client identity. Client registration should define:

- A `client_id` unique within the AS;
- Accountable owner/team;
- Allowed environment and workload;
- Permitted grant types, e.g., only `client_credentials`;
- Client authentication method;
- Maximum requestable scopes;
- Permitted resources/audiences;
- Token lifetime and policies;
- Active/disabled status;
- Creation date, expiry/review date, and rotate/revoke procedures.

Illustrative registry entry:

~~~json
{
  "client_id": "order-service-prod",
  "owner": "commerce-platform",
  "environment": "production",
  "grant_types": ["client_credentials"],
  "token_endpoint_auth_method": "private_key_jwt",
  "allowed_scopes": ["inventory.read"],
  "allowed_resources": ["https://inventory.example.internal"],
  "status": "ACTIVE"
}
~~~

This is an illustrative structure, not a mandatory schema. Never share one client ID/secret across all services or environments. If staging and production share credentials, a compromise in staging can open a path into production.

### One service, one governable identity

Separate client identities by workload and trust boundary:
- `order-service-prod` differs from `order-service-staging`;
- A worker with read access differs from a worker with adjustment rights;
- Services running in different tenants or accounts may require separate identities;
- Ephemeral workloads should use short-lived credentials or federation rather than long-lived secrets.

Never issue a single `platform-admin` client shared across multiple services merely to reduce operational effort.

## 7. Client authentication using a client secret

A simple approach is for the AS to issue a `client_id` and `client_secret`. The client uses the secret to authenticate at the token endpoint, often via HTTP Basic per registration config (`client_secret_basic`).

Illustrative example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.internal
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

Base64 is not security encryption. TLS protects the secret in transit; the client must protect the secret at rest and during use.

Principles:
- Store secrets in a secret manager or vault;
- Never embed secrets in source code, images, public manifests, or mobile apps;
- Never pass secrets in query strings;
- Never log request headers or bodies containing secrets;
- Restrict secret read permissions by workload identity;
- Maintain rotation, overlap windows, and revocation;
- Separate secrets by environment and client;
- Use high-entropy, system-generated secrets.

A client secret is a bearer-like shared secret: anyone who obtains it can impersonate the client to the AS. In environments capable of protecting private keys or workload identities, consider stronger methods.

## 8. `private_key_jwt`: client proves control of a private key

With `private_key_jwt`, the client builds a JWT client assertion and signs it with a private key. The AS verifies the signature using a registered public key or a trusted configured JWKS.

Assertions typically include these claims:
- `iss`: client identifier;
- `sub`: client identifier;
- `aud`: token endpoint or specified AS audience;
- `iat`: issued-at timestamp;
- `exp`: short expiration timestamp;
- `jti`: unique identifier to detect replay.

The AS must validate issuer/subject, audience, validity window, allowlisted algorithms, key ID, and replay policy. Assertions must have a short lifetime and `jti` should be accepted once within the validity window.

Benefits:
- The client never transmits the private key;
- No shared secret is stored by both the client and the AS;
- Public keys can be managed and rotated;
- Fits backends equipped with a key store/HSM.

Limitations:
- A compromised private key still allows client impersonation;
- Requires key governance, JWKS, rotation, and revocation;
- A JWT assertion does not itself restrict API permissions; the AS still governs access token scopes/resources.

## 9. Mutual TLS and certificate-bound access tokens

With **mutual TLS (mTLS)**, client and server validate certificates in the TLS handshake. The AS can use the client certificate to authenticate the client at the token endpoint. Some deployments also bind the access token to the certificate's public key so the token works only when the client presents the matching certificate.

Distinguish two functions:
- **mTLS client authentication:** the certificate proves the client controls the private key of an AS-trusted certificate.
- **Certificate-bound token:** the resource server verifies the token is bound to the API connection's certificate.

mTLS reduces the risk of a stolen bearer token being used from another machine, but requires:
- Governed CA/trust stores;
- Certificate path, validity, EKU, and revocation checks;
- Private key protection;
- Rotation before expiry;
- Mapping certificate identity to client identity;
- Proxy/service mesh configuration that preserves and never spoofs certificate metadata.

Never trust an `X-Client-Cert` header from arbitrary requests. When TLS terminates at a proxy, trust certificate metadata only when verified by the proxy and sent over a protected internal channel.

## 10. Workload identity federation

Workload identity federation lets a service exchange an identity assertion from its runtime environment for an OAuth access token without holding a long-lived client secret.

For example, a cloud workload can receive a short-lived identity token from the platform. The client sends this token to an AS or broker configured with trust. The system verifies issuer, subject, audience, validity, and workload conditions, then issues an access token for permitted resources.

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant IDP as Cloud/Platform Identity Provider
    participant AS as Token Broker / AS
    participant API as Target API
    W->>IDP: Request workload identity token
    IDP-->>W: Short-lived signed identity assertion
    W->>AS: Token exchange / federation request
    AS->>AS: Verify issuer, subject, audience, expiry and trust policy
    AS-->>W: Short-lived OAuth access token
    W->>API: API request + access token
    API->>API: Validate token and authorize action
~~~

Federation policies should constrain:
- Specific issuer;
- Exact subject or workload identity pattern;
- Broker-specific audience;
- Namespace, service account, project/account, or environment;
- Assertion lifetime;
- Granted resources and scopes.

Do not trust every token issued by an issuer. Overly broad trust policies can let unrelated workloads exchange tokens for production privileges.

## 11. Token requests and scopes

Client Credentials token requests typically use `application/x-www-form-urlencoded`:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.internal
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=client_credentials&scope=inventory.read
~~~

The AS should issue only scopes that:
- The client is registered and permitted to request;
- Match the target resource/audience;
- Are approved by policy and owner;
- Are needed for the specific task.

Scopes represent permissions under the AS/RS contract. Scope names do not share universal semantics across systems: `inventory.read` here may differ from another system, so document the corresponding actions and resources.

Do not allow clients to request arbitrary scopes and receive all of them. If a scope is invalid or exceeds permissions, the AS rejects the request or issues only the policy-allowed subset per the defined contract.

## 12. Audience and resource binding

Scope describes the type of permission; **audience** specifies which resource server the token is intended for. A token issued for `inventory-api` must not be accepted at `payments-api` just because they share an issuer.

Example:
- `client`: `order-service-prod`;
- `audience`/`resource`: `https://inventory.example.internal`;
- `scope`: `inventory.read`.

The AS must bind the token to the configured resource. The RS must verify `aud` or the corresponding resource-binding mechanism. If the token lacks the right audience, reject it.

Avoid using a single multi-audience access token across all microservices without clear justification and risk assessment. Broad audiences magnify impact when tokens leak and can enable confused deputy attacks.

## 13. Access tokens: opaque vs. JWT

Access tokens can be:

| Type | Characteristics | How the resource server validates |
| --- | --- | --- |
| **Opaque token** | String without directly readable claims | Calls introspection endpoint or AS-supported state lookup |
| **JWT access token** | Token carrying signed claims | Verifies signature and claims per profile/token contract |

Opaque tokens let the AS retain centralized state control, though introspection introduces network/availability dependencies. JWTs can be verified locally faster, but immediate revocation is harder unless the RS performs additional state checks.

Do not treat every JWT as an access token. ID Tokens, client assertions, and access tokens serve different purposes. A resource server must only accept tokens designed for its API and audience.

## 14. Validating JWT access tokens at the Resource Server

When the AS issues JWT access tokens, the RS must validate at least these elements per profile and contract:

1. Valid signature using a key from a trusted issuer.
2. Algorithm in an allowlist; never trust an `alg` chosen by the token.
3. `iss` matches the configured issuer.
4. `aud` includes the current resource server.
5. `exp` is not expired and `nbf` has passed if present.
6. `iat` is within reasonable bounds per policy.
7. Token type/profile matches access tokens.
8. Scope/authorization details suffice for the action.
9. Client/service principal is permitted to call the endpoint.
10. Revocation, account/client status, or token version is checked if required by policy.

Never merely decode a JWT and trust its claims. Never fetch an arbitrary JWKS URL from the token header; the JWKS URI must come from trusted issuer configuration or verified metadata. Key rotation requires handling unknown `kid` values, caching, and refreshing JWKS safely.

Illustrative claims example:

~~~json
{
  "iss": "https://auth.example.internal",
  "sub": "client:order-service-prod",
  "aud": ["https://inventory.example.internal"],
  "client_id": "order-service-prod",
  "scope": "inventory.read",
  "iat": 1795340400,
  "exp": 1795341000
}
~~~

Claim formats depend on the authorization server and access-token profile. Do not assume every issuer populates `sub` the same way; the resource server must map client identities according to a verified contract.

## 15. Introspection for opaque tokens and state checks

With opaque tokens, the resource server can call the AS introspection endpoint. The response typically indicates whether the token is `active` and may contain scope, client, subject, audience, expiry, or configured metadata.

The RS must:
- Authenticate itself when calling introspection;
- Call the exact endpoint of the trusted issuer;
- Verify `active` and required attributes;
- Cache responses only for a duration compatible with the revocation SLA;
- Handle AS timeouts under a fail-safe policy;
- Never log raw tokens in requests/responses.

Overly long caching can cause revoked tokens to remain accepted. Never cache `active` status longer than the risk window for sensitive APIs. If the AS is unavailable, do not assume a token is active simply because a prior check succeeded.

## 16. Scopes, roles, and resource permissions

Access tokens carry scopes or authorization claims, yet the RS must still enforce resource-level policies.

Examples:
- `inventory.read` permits reading stock within the API;
- A token does not allow reading every warehouse if the client is assigned only a specific warehouse;
- `inventory.adjust` may require a separate role/approval;
- `payments.refund` requires a different policy and must not be included in tokens issued for inventory.

Separate:
- **Scope:** API permission granted by the AS to the client;
- **Role/entitlement:** permission relationship within the application or tenant;
- **Resource ownership:** whether the service may act on the specific object;
- **Business rule:** whether business state allows the action.

Avoid generic scopes like `admin` when narrower permissions can be defined. Never let an RS infer permissions from `client_id` while skipping token validation and policy checks.

## 17. Client Credentials is not a delegated user flow

Client Credentials expresses client/workload permissions. If a service must call an API on behalf of a user, use an appropriate delegated flow—such as Authorization Code Flow on interactive clients, or token exchange/on-behalf-of according to platform and configured contracts.

| Requirement | Appropriate model |
| --- | --- |
| Worker reads the service's own data | Client Credentials |
| Backend calls an API with the signed-in user's permissions | Delegated token/on-behalf-of or token exchange |
| User logs in and RP receives authentication info | OpenID Connect |
| Service needs workload authentication via certificate | mTLS/client certificate combined with OAuth per policy |

Never attach a client-supplied `user_id` to a token to fake delegated authorization. When permissions depend on a user, the AS must verify the user context and the resource server must know whom the token represents, which client, which audience, and which scopes.

## 18. Token exchange and service chains

In multi-service architectures, a service may receive a token for API A and then need to call API B. Never blindly forward the initial token to all downstream services.

Options:
- Issue a separate token with audience B;
- Use OAuth Token Exchange if supported by the AS and allowed by policy;
- Use the calling service's own client identity when calling B if the action belongs to workload permissions;
- Preserve delegated user context if the action genuinely acts on behalf of the user.

Token exchange must constrain the subject token, actor, audience, scope, and lifetime. Resource server B must verify the token was issued for it and which policy allows the actor to perform the operation. Avoid turning an intermediary service into a confused deputy wielding broad tokens to reach any resource.

## 19. Token lifetime, caching, and refresh

Access tokens should have lifetimes aligned with risk and how resource servers verify state. Overly long tokens expand the abuse window if stolen; overly short tokens overload the AS and hurt availability.

With Client Credentials:
- The client can fetch a new access token when the current one nears expiry;
- Refresh tokens are usually unnecessary for this flow; the client re-authenticates with the AS for a fresh token;
- Cache tokens keyed by client, audience/resource, and scope;
- Never share tokens across workloads or environments with different trust boundaries;
- Use single-flight/locking so multiple threads do not simultaneously fetch tokens;
- Account for clock skew and `expires_in`;
- Evict tokens from memory/cache on expiration or client revocation.

Never refresh by resending a user password. Never keep using an expired token merely because the AS is temporarily unavailable; fallbacks must be explicitly governed by policy.

## 20. Protecting access tokens and client credentials

Access tokens are usually bearer credentials: anyone holding the token can use it within its allowed scope, unless the token is sender-constrained.

Principles:
- Transmit only over TLS;
- Place tokens in `Authorization: Bearer`, never in URLs/query strings;
- Never log tokens, secrets, or assertions;
- Never put tokens into exceptions, tracing baggage, or analytics;
- Store tokens in memory or an appropriate secure store with bounded retention;
- Restrict access to secret managers;
- Never bake secrets into container images or source repositories;
- Rotate client secrets/private keys/certificates on schedule;
- Revoke clients when workloads are compromised;
- Separate production credentials from non-production.

Never send an access token to a host arbitrarily chosen by a client request. When a service calls downstream URLs, allowlist destinations and defend against SSRF/token exfiltration.

## 21. Sender-constrained tokens: reducing replay after token theft

Bearer tokens can be replayed from another machine if an attacker steals the token before expiry. Some mechanisms bind tokens to a client proof/key:

- **mTLS-bound access token:** the token is bound to a certificate public key; the RS verifies the client certificate on the connection.
- **DPoP:** the client builds a key-signed proof JWT and the token can be bound to the key thumbprint per supported profiles.

Sender-constrained tokens reduce simple reuse of copied tokens, but do not solve every scenario:
- An attacker holding both the token and the private key can still use them;
- Malware inside the workload can ask the key to sign;
- Proxy termination and key forwarding can break bindings;
- Replay protection requires verifying proofs, timestamps, and request bindings per protocol.

Deploy DPoP or mTLS-bound tokens only when the AS, client, and RS support the same profile; never invent custom headers and call it sender-constrained.

## 22. Workloads, service mesh, and trust boundaries

A service mesh can provide mTLS between workloads, short-lived identity certificates, and proxy-level policies. OAuth access tokens can add API/action-level permissions.

The two layers have distinct purposes:
- mTLS/service identity proves the peer workload controls a certificate/key on the connection;
- OAuth tokens express permissions granted by the AS to a client for a resource;
- Application authorization checks specific actions/resources.

Do not assume mTLS automatically replaces authorization. Two services can complete a valid TLS handshake while the client still lacks the scope to call an admin endpoint. Conversely, a valid token does not necessarily prove the peer is the expected workload if the token is bearer-only and unbound to the connection.

## 23. Common mistakes and attack vectors

| Mistake/attack | How it happens | Defense |
| --- | --- | --- |
| Hardcoded client secret | Secret exposed in source/images/logs | Secret manager, scanning, rotation |
| Shared client identity | Compromising one service impacts many services | Dedicated identities per workload/environment |
| Overly broad scope | Token works for unnecessary actions | Least privilege, narrow scopes, and reviews |
| Overly broad audience | Token accepted at a different API | Resource/audience binding |
| Token theft | Logs, traces, or memory dumps leak bearer tokens | Redaction, TLS, short TTL, sender constraints |
| Token replay | Attacker replays a bearer token | Short TTL, revocation, mTLS/DPoP where appropriate |
| Decode-only JWT | Skipping signature/issuer/audience verification | Complete token validation |
| Arbitrary JWT algorithm | Attacker exploits algorithm confusion | Algorithm allowlists and standard libraries |
| JWKS/key confusion | Trusting untrusted key URLs/headers | Trusted issuer metadata and configured JWKS |
| Client impersonation | Using a leaked secret/key | Strong client auth, rotation, revocation |
| Confused deputy | Service uses a broad token for unintended requests | Audience, scope, actor/resource binding |
| SSRF token exfiltration | Service sends token to an attacker-controlled URL | Destination allowlists, egress controls |
| Overbroad federation trust | Out-of-scope workloads exchange tokens | Exact issuer/subject/audience conditions |
| Wrong token cache key | Token for one resource/scope reused for another | Cache key includes client, audience, scope |
| AS outage fail-open | RS accepts unverified tokens | Risk-aligned fail-safe per token profile |
| Unrevoked token family | Client keeps fetching tokens after compromise | Revoke client/token family and run incident response |

## 24. Error and response handling

Clients and RSs must handle errors cleanly:
- `invalid_client`: invalid client authentication; do not retry infinitely.
- `invalid_scope`: disallowed scope; fix config/policy rather than requesting broader scopes.
- `invalid_request` or `unsupported_grant_type`: malformed request or unsupported grant.
- `invalid_token`: RS rejects expired, wrong-audience, or invalid tokens.
- `insufficient_scope`: token is valid but lacks permissions for the endpoint.
- AS timeouts/5xx: retry with backoff and jitter; avoid request storms.
- Introspection timeouts: enforce fail-safe policy; never assume tokens are active.

Never include client secrets or access tokens in error messages. Do not hammer retries on `invalid_client`; it may signal rotated/revoked credentials or misconfiguration.

## 25. Observability and audit

Loggable fields:
- Client ID/service principal;
- AS issuer and token endpoint identifier;
- Grant type;
- Granted audience/resource and scope;
- Credential method (secret, private key, mTLS, federation);
- Token issuance time, expiry, and key/certificate reference;
- Request correlation ID;
- RS decision, endpoint/action, and reason code;
- Token introspection/revocation outcomes;
- Client registration, key rotation, and revocation events.

Never log:
- Client secrets;
- Private keys;
- Raw client assertions;
- Access tokens/refresh tokens;
- mTLS private key material;
- Full `Authorization` headers.

Metrics should track token issuance rates, `invalid_client`, `invalid_scope`, token validation failures, audience mismatches, introspection latency, token cache hits/misses, rotation failures, federation denials, and RS authorization decisions. Group by client/resource without storing secrets.

## 26. Pseudocode for fetching tokens and calling APIs

Conceptual Java example:

~~~java
AccessToken getServiceToken(
        ClientIdentity client,
        ResourceId resource,
        Set<Scope> requestedScopes) {

    TokenCacheKey key = new TokenCacheKey(
        client.id(), resource.value(), canonicalize(requestedScopes));

    return tokenCache.getOrLoad(key, () -> {
        ClientAssertion auth = clientAuthenticator.createAssertion(client);

        TokenResponse response = tokenClient.request(
            tokenEndpointFor(client.issuer()),
            "client_credentials",
            auth,
            resource,
            requestedScopes);

        tokenResponseVerifier.requireExpectedIssuerAndResource(
            response, client.issuer(), resource);

        return AccessToken.from(
            response.accessToken(),
            response.expiresIn(),
            response.tokenType());
    });
}
~~~

Resource server example:

~~~java
ApiResponse readInventory(HttpRequest request) {
    AccessToken token = bearerTokenExtractor.require(request);

    VerifiedAccessToken verified =
        accessTokenVerifier.verifyForAudience(
            token, "https://inventory.example.internal");

    authorizationPolicy.requireScope(verified, "inventory.read");
    authorizationPolicy.requireClientAllowed(
        verified.clientIdentity(), "inventory.read");

    return inventoryService.readAllowedItems(verified);
}
~~~

This is illustrative pseudocode, not a concrete library API. Production implementations must:
- Use vetted OAuth client/token libraries;
- Never hand-roll JWT signing/validation;
- Validate response schemas and `token_type`;
- Cache by client + resource/audience + scope;
- Check token expiry before use;
- Handle secret/key rotation and AS outages;
- Ensure the RS checks signatures/introspection, issuer, audience, expiry, scope, and policy;
- Never trust self-declared `client_id` or `scope` from request headers.

## 27. Testing service-to-service OAuth

| Test case | Expected result |
| --- | --- |
| Valid client requests Client Credentials | AS issues token per scope/resource policy. |
| Wrong client secret | AS returns client authentication error; no token issued. |
| Disabled/revoked client | AS rejects token request. |
| Unregistered grant type | AS rejects. |
| Scope exceeds granted policy | AS rejects or grants only policy-permitted subset per contract. |
| Disallowed resource/audience | AS rejects. |
| `private_key_jwt` with invalid signature | AS rejects assertion. |
| Expired client assertion | AS rejects. |
| Replayed assertion `jti` | AS rejects within replay window. |
| Untrusted/expired mTLS certificate | TLS/client authentication fails. |
| Untrusted federation issuer | Token exchange rejected. |
| Wrong federation subject/audience | Token exchange rejected. |
| JWT access token with invalid signature | RS rejects. |
| Wrong JWT issuer | RS rejects. |
| JWT audience targeting a different API | RS rejects. |
| Expired JWT or before `nbf` | RS rejects. |
| JWT using non-allowlisted algorithm | RS rejects. |
| Inactive opaque token | RS rejects. |
| Introspection endpoint timeout | RS enforces fail-safe policy, never assumes active. |
| Valid scope, but endpoint requires different scope | RS returns insufficient scope/deny. |
| Token sent to another API | Audience check prevents acceptance. |
| Copied bearer token | Sender constraint/revocation/TTL limits usage per design. |
| Token cache uses wrong audience | Test catches cache key missing resource binding. |
| Client secret rotated | New token requests use new secret; old secret revoked per overlap policy. |
| Token expires mid-request | RS enforces expiry policy; client fetches new token per flow. |
| AS rate limit or 5xx | Client applies backoff/jitter; avoids request storms. |
| Staging client identity calls production API | RS/AS rejects due to audience/scope/client policy. |
| Client Credentials used instead of user delegation | Architecture/security review flags incorrect principal model. |
| Log/tracing review | No secrets, assertions, access tokens, or `Authorization` headers. |

## 28. Scenario exercise

A system has three services: `orders`, `inventory`, and `payments`. The dev team created one OAuth client named `backend-admin`, sharing a single client secret across all three containers. The AS issues tokens with scope `api.admin` and no audience binding. Every API only decodes the JWT without verifying signatures or issuers. Tokens have a 24-hour lifetime and are logged when requests fail.

**Analysis prompts:**

1. Why does a single shared client identity enlarge the blast radius?
2. Why do `api.admin` scope and broad audiences violate least privilege?
3. What must the resource server verify on a JWT?
4. How should client identities and scopes be separated per service?
5. When should `private_key_jwt`, mTLS, or workload identity federation be used?
6. If a token leaks, what needs to be revoked and rotated?
7. How do you ensure `orders` cannot use its token to call administrative `payments` APIs?
8. Which tests prove tokens work only for the intended resource and actions?

**Analysis guidance:** Create distinct client identities per service and environment; grant minimal scopes like `inventory.read` or `payments.refund.request` with owner approval. The AS binds audiences per API. The RS validates signature, issuer, audience, expiry, token type, and scope. Use a secret manager or private keys/mTLS/federation appropriate to the environment; never log tokens. Upon compromise, revoke the client/credential and token family, rotate keys/secrets, audit logs, and shorten TTLs. Add tests for cross-audience, insufficient scope, disabled client, and token replay.

## 29. Review checklist

- [ ] Every workload has its own client identity per trust boundary and environment.
- [ ] Client Credentials is used only when a service acts under its own permissions.
- [ ] Clients are registered as confidential clients and restricted to necessary grants.
- [ ] Client authentication methods are explicitly chosen and governed.
- [ ] Secrets/private keys/certificates never reside in source, images, or logs.
- [ ] Secret/key rotation, expiry, and revocation procedures exist.
- [ ] Token requests use TLS and never pass credentials in URLs.
- [ ] Scopes are constrained by task and resource.
- [ ] Audience/resource binding is configured and verified at the RS.
- [ ] The RS validates tokens completely; never decode-only JWTs.
- [ ] Opaque token introspection has clear cache/revocation SLAs.
- [ ] Token lifetimes are appropriate; Client Credentials avoids unnecessary refresh tokens.
- [ ] Token cache keys include client, audience/resource, and scope.
- [ ] Bearer tokens are protected from logs, traces, URLs, and exfiltration.
- [ ] Sender-constrained tokens are used when required by threat models and supported end-to-end.
- [ ] Federation trust policies restrict issuer, subject, audience, and workload.
- [ ] Service-to-service mTLS is not confused with application authorization.
- [ ] Delegated user flows are separated from Client Credentials.
- [ ] Downstream token exchanges preserve proper subject, actor, audience, and scope.
- [ ] AS/RS outages, retries, rate limits, and fail-safe behaviors are tested.
- [ ] Audits log client/resource/action and decisions without containing secrets/tokens.

## 30. Key takeaways

**OAuth between services lets a workload authenticate with an Authorization Server to receive an access token representing the client's own permissions, then use that token to call the intended Resource Server.** The Client Credentials Grant fits when there is no user context to represent. The AS verifies the client and issues scopes/resources; the RS validates the token and enforces permissions on specific actions/resources.

Secure designs require dedicated identities per workload, protected client authentication, narrow scopes, exact audiences, appropriately short token lifetimes, formal revocation/rotation procedures, and zero token leakage into logs. During reviews, ask: **Which service is calling? Which credential proves its identity? What permissions and audience did the AS grant? How does the RS validate the token? Could a copied token be replayed? If the client or workload is compromised, how quickly can all access paths be revoked?**
