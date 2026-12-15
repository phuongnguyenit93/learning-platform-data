# Never Arbitrarily Use a User Token as a Service Secret

## 1. Background and Objectives

In a microservices system, service A frequently calls service B via HTTP, gRPC, or a message queue. When A is handling a user request, developers can easily spot an access token in the incoming request and assume they can reuse it as a credential for every internal call. An even more dangerous variant is taking an administrator account's token, hardcoding it into a service configuration, or caching it for cron jobs. These practices conflate **permissions granted to a user** with the **identity of a workload**, making authorization, revocation, and incident investigation unreliable.

Within the **Service to service** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson explains why you must **never arbitrarily use a user token as a service secret**. It connects trust models, token lifecycles, JWTs and opaque tokens, access tokens and refresh tokens, OAuth 2.0/OIDC, audiences, scopes, issuance, verification, storage, revocation, and preventing token theft or replay.

After this lesson, you will be able to:

1. Distinguish **user access tokens**, **service access tokens**, **client credentials**, and **workload identities**.
2. Explain why a user token is not a stable secret for services to use long-term or share across services.
3. Choose among **client credentials**, **controlled token relay**, **token exchange/on-behalf-of**, and dedicated authorization mechanisms for asynchronous tasks.
4. Design authentication and authorization around **issuer, audience, scope, subject, actor**, and business data.
5. Identify security bugs, manage credential lifecycles, handle logs/caches, and test service-to-service calls.

## 2. Understanding Credential Types Correctly

Not every token serves the same purpose. Distinguish **who is being authenticated**, **which resource server the token was issued for**, and **within which context permissions apply**.

| Component | What Does It Represent? | Valid Usage Context | Key Point to Remember |
| --- | --- | --- | --- |
| **User access token** | Resource access permissions granted in the context of a user and client | Resource server with matching **audience**, within granted scopes/permissions | Time-limited; revocable; not synonymous with workload identity. |
| **Service access token** | Resource access permissions granted to an OAuth client/workload, typically via client credentials | API with matching audience accepting service permissions | Does not inherently represent an end user. |
| **Client credential** | Proof for an OAuth client to authenticate with an authorization server: client secret, private key, certificate... | Token endpoint or permitted client authentication channel | Must be protected and rotated; never arbitrarily replaced with a user access token. |
| **ID token (OIDC)** | Information about a user authentication event meant for an OIDC client | Appropriate client, per exact OIDC flow | Not a credential for calling business APIs. |
| **Refresh token** | Credential used to obtain new access tokens under granted permissions and mechanisms | OAuth client authorized to hold and redeem refresh tokens | Never passed downstream as an access token or service secret. |
| **Workload identity** | Identity of a process, pod, VM, or service on infrastructure | Authenticating between workloads or acquiring proper credentials from an STS | Can rely on mTLS, federation, SPIFFE/SVID, managed identity, etc.; must bind to the exact workload. |

An access token can be a **JWT** carrying signed claims or an **opaque token** requiring introspection against the authorization server. Format does not alter purpose: a user's JWT remains a user token, while an opaque token issued to a workload can still be a service token. Reading a JWT payload **does not mean** signature, audience, or permissions have been verified.

### 2.1. An Access Token Is a Scoped Credential, Not a Shared Password

An access token is issued based on an authorization server's decision: for which client, accessing which resource, with which scopes, and for what lifetime. With bearer tokens, anyone holding the token string can attempt to use it while valid. Therefore, tokens **are secret data needing protection**, yet that **does not make them suitable service secrets**.

A service secret generally refers to a credential issued specifically to an application to authenticate that application itself. A user token is issued within a user session or authorization context and typically binds to a different set of permissions, resources, and lifetimes. Using a user token as a service secret distorts at least two questions: **who is actually calling?** and **upon whose authorization is this permission based?**

### 2.2. Distinguishing Subject, Client, Actor, and Audience

- **Subject**: the identity reflected by the token—for instance, a user; how the `sub` claim is interpreted depends on the issuer and token profile.
- **OAuth client**: the application recognized by the authorization server. Claims such as `client_id` or `azp` may appear per profile, yet do not inherently mean “which service currently holds the token”.
- **Actor**: the component acting on behalf of the subject—for instance, Orders Service calling Inventory under delegation; a delegation profile can express actor details in the `act` claim.
- **Audience**: the resource server the token was issued for, usually expressed via `aud`. A token issued for Orders API is not automatically valid for Payments API.
- **Scope**: API-level permission scope, e.g., `orders:read`; does not replace per-record or per-tenant permission checks.

Never use client-supplied headers like `X-User-Id` or `X-Roles` in place of verified claims. When internal APIs receive identity via headers, the system must control where headers originate, strip untrusted inbound values, and authenticate the internal hop.

## 3. Anti-Pattern: Turning a User's Token into a Shared Key

Suppose a system has an administrator account that manages orders. An operator logs into that account, copies the access token, and puts it into `orders-worker`'s configuration:

~~~yaml
# WRONG: Anti-pattern example, never apply in a real system
inventory:
  base-url: https://inventory.internal.example
  authorization-header: "Bearer <copied-admin-user-token>"
~~~

A nightly batch job reads this configured header and uses it to call Inventory API. Even if requests initially succeed, the design has multiple fundamental flaws:

1. **Wrong identity:** Inventory sees activity attributed to the human administrator rather than the batch worker actually initiating the work.
2. **Wrong lifecycle:** the user token expires, the user logs out, or permissions get revoked; the job fails unexpectedly or keeps running with stale rights depending on revocation mechanisms.
3. **Excessive privileges:** an admin token likely holds permissions unneeded for inventory syncing; if leaked, attackers gain far more power than the job requires.
4. **Leakage and duplication:** the same token gets copied into configs, containers, pipelines, multiple services, traces, or logs; blast radius grows with every copy.
5. **No resource boundaries:** a token meant for another resource may be accepted by an API lacking proper audience validation.
6. **Broken auditing:** impossible to tell direct admin actions apart from automated worker operations.
7. **Individual dependency:** locking the account, changing roles, employee departure, or credential resets break the service; trying to “keep the token alive forever” is even riskier.

You cannot fix this design by extending user token lifetimes to months or requesting `admin:*` scopes. That only increases unauthorized-use risk. Batch workers must use **dedicated workload identities and permissions**, while tasks genuinely acting on behalf of users require **controlled delegation mechanisms**.

### 3.1. Subtle Variants

| Anti-Pattern | Why It Is Wrong | Alternative |
| --- | --- | --- |
| Putting user tokens in `.env`/ConfigMaps for all pods to use | Tokens tie to a user/session; configs get copied and are hard to revoke | Workload identity or OAuth client credentials per service. |
| A forwards raw user tokens to B, C, D just because “same internal network” | Tokens may lack right audience; expands credential exposure surface | Relay only if issued for the exact target; otherwise use token exchange. |
| Using a user's refresh token so a worker fetches tokens every night | Creates a persistent user session inside a service; high storage and revocation risk | Use a service account, workload federation, or dedicated job authorization flow. |
| Sending tokens in URLs: `?access_token=...` | Tokens leak into proxy logs, history, referers, analytics | Use standardized credential transport, typically Authorization header over TLS. |
| Pulling user A's cached token to handle user B's request | Cross-user/cross-tenant privilege leakage | Key caches by full context or avoid caching user credentials. |
| Using an ID token as a bearer token to call services | Confuses client authentication proof with API access tokens | Accept only access tokens of the right type/profile and audience. |
| Using a service token and sending `X-User-Id: admin` to “act for user” | Zero proof of subject authorization; easy impersonation | Delegation/actor model via STS, enforce policies downstream. |
| Using default Kubernetes service account JWTs as tokens for all APIs | Those JWTs are usually issued for a specific audience; not implicitly valid for app APIs | Use workload federation to obtain right-audience access tokens; validate per profile. |

## 4. Trust Boundary Model Between Services

Suppose a user queries an order, and Orders Service needs to query Inventory Service:

~~~mermaid
flowchart LR
    U[Client / User] -->|user access token; aud=orders-api| O[Orders Service]
    O -->|verify token and order access permissions| P{Purpose of calling Inventory?}
    P -->|Internal task independent of user| M[Workload identity / client credentials]
    P -->|Needs user permissions| D[Token exchange / delegation]
    M -->|service token; aud=inventory-api| I[Inventory Service]
    D -->|delegated token; aud=inventory-api| I
    I -->|verify token and data permissions| R[Response]
~~~

Before choosing a credential, answer:

1. **Does service B require the user's permissions?** If not, use service A's own identity.
2. **If yes, within what scope did the user authorize A to call B?** Forwarding is valid only when the token was already meant for B; if a different token is needed, request STS exchange/on-behalf-of per policy.
3. **What must B verify?** Even internally, B must check issuer, audience, lifetime, scope/permissions, tenant, actor, and data permissions.
4. **Who is accountable for future tasks?** If work outlives the HTTP request, use permissions and identities designed for jobs rather than retaining short-lived tokens indefinitely.

The **authorization server** verifies and issues tokens; **Service A** authenticates the caller and decides the task; **Service B** is the final resource server responsible for checking permissions on its own resources. mTLS or private networks protect channels and workload identities, yet do not automatically decide whether a user may modify an order.

## 5. Choosing a Credential Approach Based on the Nature of the Work

| Scenario | Recommended Approach | Subject/Permissions Evaluated by B |
| --- | --- | --- |
| Service reads configuration, health, or internal metadata | **Client credentials** or workload identity exchanged by STS for an audience-B token | Service identity; minimal scope for B. |
| Worker syncs stock per system policy | Dedicated **service token** for the worker | Worker identity, workload policy, limits on processed data. |
| A calls B **on behalf of a user** making a request | **Token exchange/on-behalf-of** when STS supports it, or approved delegation | User subject + actor A (if profile supports), audience B, narrow scope. |
| A forwards a token issued **specifically for B** | Controlled **token relay**, if policies and sender constraints allow | Original access token intended for B; B re-verifies all conditions. |
| Batch job runs hours later after user token expired | **Job authorization** recorded at creation + worker identity, or clear-lifecycle delegated grant | Workload identity and job execution rights; if user delegation is needed, re-check per policy. |
| C calls D in a long chain A -> B -> C -> D | **Per-hop tokens** or hop-by-hop exchange per policy | Token carrying only audience/permissions needed for D; actor chain controlled by STS. |

**No single option fits every service.** Choose client credentials when the action belongs to the service itself; choose delegation when the action requires user authorization. “Having a token handy in the request” is an implementation detail, not the basis for choosing an authorization model.

### 5.1. Service Tokens via Client Credentials

With OAuth 2.0 client credentials, an OAuth client representing Orders Worker authenticates with the authorization server and requests an access token for Inventory API:

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Orders Worker
    participant AS as Authorization Server
    participant I as Inventory API
    W->>AS: Client authentication + client_credentials; resource=inventory-api
    AS->>AS: Verify workload identity and granted scopes
    AS-->>W: Service access token; aud=inventory-api
    W->>I: GET /inventory/summary + Bearer service token
    I->>I: Verify issuer, audience, scope, and workload permissions
    I-->>W: Authorized information
~~~

Illustrative request:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <workload-client-authentication>

grant_type=client_credentials&scope=inventory%3Aread&resource=https%3A%2F%2Finventory.example.internal%2F
~~~

This example is authorization-server dependent: RFC 8707's `resource` parameter only works when supported by the server; many systems use `audience` or map clients/scopes via dedicated configuration. Client authentication can use mTLS or `private_key_jwt` instead of Basic depending on STS capabilities. Always use HTTPS and never log credential-bearing bodies/headers. Output service tokens carry audiences and scopes set by STS policy, never self-selected by editing JWTs.

At Inventory API, the actor is the authorized workload/client. If business rules truly need to know **which user authorized the operation**, client credentials alone fall short; a verified delegation mechanism or separate authorization record is required.

### 5.2. Token Exchange for Calls on Behalf of a User

Suppose the client holds a user access token for `orders-api`, and Orders must call Inventory to return details the user is permitted to view. The STS supports **OAuth 2.0 Token Exchange (RFC 8693)**:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User Client
    participant O as Orders API (OAuth Client on next hop)
    participant AS as STS
    participant I as Inventory API
    U->>O: Bearer user-token; aud=orders-api
    O->>O: Verify token, scope orders:read, order permissions
    O->>AS: Authenticate Orders + subject_token=user-token
    Note over O,AS: audience=inventory-api; scope=inventory:read
    AS->>AS: Check subject, actor/client, policy, and target
    AS-->>O: delegated-token; aud=inventory-api
    O->>I: Bearer delegated-token
    I->>I: Verify new token, actor if present, data permissions
    I-->>O: Authorized result
    O-->>U: Response
~~~

Illustrative request (URL-encoded body; lines join into one real body):

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <orders-client-authentication>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<verified-user-access-token>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=inventory-api
&scope=inventory%3Aread
~~~

Essential components to understand:

- `subject_token` is the subject token submitted for exchange. **Do not** arbitrarily submit ID tokens or refresh tokens unless the STS supports that exact type/profile.
- `subject_token_type` describes the input token type; `requested_token_type` (optional) describes the desired output token type. **The STS** determines the outcome per policy.
- `actor_token` and `actor_token_type` may appear in flows with explicit actors; these two parameters are distinct from Orders' **client authentication**.
- `audience` or `resource` specifies the target API; `scope` requests corresponding permissions. The STS must not arbitrarily escalate permissions just because Orders asked.
- The returned token may be a JWT or opaque access token; Inventory must validate it independently. If the STS emits an `act` claim under a delegation profile, Inventory enforces matching policies; never self-inject or trust actors declared by Orders outside the trust contract.

A success response can look like:

~~~json
{
  "access_token": "<new-limited-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "inventory:read"
}
~~~

The new token is **not** a copy to blast to every downstream. It should be used strictly for Inventory API with narrow permissions and lifetime. Token exchange also **does not automatically revoke** the subject token; each token's lifecycle must be designed and tested independently.

### 5.3. Token Relay: Valid at Times, Yet Conditions Must Be Proven

Forwarding the exact same user access token across hop A -> B **can be valid** if the original token was issued by the issuer for B (exact audience, scope, profile), the system clearly designates B as an intended recipient, A is permitted to relay, and sender-constrained token rules are met. Downstream B always re-validates the token. Relaying never permits A to keep the token for unrelated future needs or forward it to client-controlled hosts.

You cannot edit audience/scope in a JWT payload to forge a “new token”, because altering claims breaks the signature; with opaque tokens, claims cannot even be inferred from the token string. If the original token is intended only for A, obtain a suitable token for B instead of disabling audience checks.

## 6. Verification Steps Before Service-to-Service Calls

### 6.1. At the Service Receiving User Requests

When Orders receives a bearer access token from a client:

1. Validate credential syntax per protocol; never accept ambiguous tokens from URLs or arbitrary headers.
2. For **JWTs**, check signature, allowlisted algorithms, JWKS/keys from trusted issuers, `iss`, `exp`, `nbf` (if present), `aud`, token type/profile, and other required claims.
3. For **opaque tokens**, use protected RFC 7662 introspection; check `active` and STS-supplied attributes. Introspection timeouts must never count as valid tokens.
4. Check `scope` / action policies alongside tenant and permissions on the specific order. Scope `orders:read` **does not grant permission** to view everyone's orders.
5. Use only **verified principals/context** when deciding whether to call service B on the user's behalf. Never pull identity from unverified claims or client-supplied `X-User-Id`.

If a request arrives from a user while the work is a system task outside user permissions, separate that flow from user privileges and use an appropriate workload identity. Never turn the highest-privileged user's token into an “all-access pass” across the entire network.

### 6.2. At the STS/Authorization Server

For token exchange, the STS validates **both sides**: validity and bounds of the subject token, **and** identity/authorization of the service requesting exchange. Policies should evaluate issuer, subject, client/actor, tenant, target resource, scope, token type, token binding, and delegation rules. There is no valid reason to grant `inventory:admin` simply because Orders holds a user token with `orders:read`.

For client credentials, the STS issues only resources/scopes registered and authorized for that workload. It should never accept a client-supplied user ID as the subject of a service token.

### 6.3. At the Target Resource Server

Inventory API validates tokens **sent specifically to itself**: trusted issuer, signature/introspection, Inventory audience, validity window, scope, caller/client/actor per policy, and data permissions. **Never trust a call simply because it comes from an internal network** or through an API Gateway.

With multi-audience or broad tokens, evaluate cross-service disclosure risks; prefer narrow per-resource audiences. If a request presents a service token for an operation requiring user consent or permissions, Inventory must enforce blocking policies or require additional authorization mechanisms.

## 7. Java/Spring Design Examples for Both Call Patterns

### 7.1. Batch Job: Dedicated Service Identity

Conceptual OAuth2 Client configuration in a Java/Spring application (containing no real secrets):

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          internal-identity:
            token-uri: https://identity.example.com/oauth2/token
        registration:
          inventory-worker:
            provider: internal-identity
            client-id: orders-worker
            client-secret: <injected-from-secret-manager>
            authorization-grant-type: client_credentials
            scope:
              - inventory:read
~~~

This configuration illustrates separating service identity. In real systems, inject client secrets via a secret manager/protected environment variables or use `private_key_jwt`/mTLS/workload federation when supported by infrastructure. The token endpoint URI must use trusted TLS; audience or resource-specific access tokens must be checked against authorization server capabilities. Never assume declaring a scope alone guarantees an Inventory audience.

Java pseudocode separating machine-to-machine calls from user bearer tokens:

~~~java
// Pseudocode: ServiceTokenProvider is an abstraction implemented by
// Spring OAuth2 Authorized Client Manager or a workload token broker.
// InventoryClient accepts only tokens issued for inventory-api.
public final class InventorySyncJob {
    private final ServiceTokenProvider tokenProvider;
    private final InventoryClient inventoryClient;

    public InventorySyncJob(ServiceTokenProvider tokenProvider,
                            InventoryClient inventoryClient) {
        this.tokenProvider = tokenProvider;
        this.inventoryClient = inventoryClient;
    }

    public void syncInventory() {
        AccessToken token = tokenProvider.forWorkload(
            "orders-worker", "inventory-api", "inventory:read");
        inventoryClient.readSummaryWith(token); // TLS + verify audience
        // Never keep user tokens in configuration or job metadata.
    }
}
~~~

`AccessToken` here represents a short-lived in-memory credential; these APIs are abstractions, **not standard Spring classes to copy and compile verbatim**. Implementations must include timeouts, sensible cache TTLs, automatic renewal before expiry, and never print credentials in `toString()`/logs.

### 7.2. Request on Behalf of User: Exchange Token Before Calling Downstream

Orders Service validates the inbound JWT or opaque token in the **security layer**, after which the controller receives a **verified** context:

~~~java
// Pseudocode; tokenExchangeClient authenticates Orders workload with STS.
// Called only after validating user token and order read permission at Orders API.
public Mono<InventoryView> getInventoryForOrder(
        VerifiedUserContext userContext, String sku) {

    return tokenExchangeClient.exchange(
            userContext.verifiedAccessToken(),  // scoped strictly to this request
            "inventory-api",
            "inventory:read")
        .flatMap(inventoryToken ->
            inventoryWebClient.get()
                .uri("/items/{sku}", sku)
                .headers(headers -> headers.setBearerAuth(inventoryToken.value()))
                .retrieve()
                .bodyToMono(InventoryView.class));
}
~~~

This snippet assumes a **bearer token** returned by the STS; if `token_C` uses DPoP/mTLS binding, the client must send the matching proof/certificate. Never log token-exchange request bodies, STS responses, or `Authorization` headers. The STS may reject exchange even when the user token is valid; in that case, the request **must never fall back** to sending the wrong-audience user token directly to Inventory.

### 7.3. Anti-Pattern to Eliminate

~~~java
// WRONG: token from a user request is reused as a long-lived service secret.
class BadInventoryClient {
    static String sharedBearer; // static, shared across multiple users

    void remember(String userToken) {
        sharedBearer = userToken; // leaks across requests, users, tenants, and jobs
    }

    void callInventory() {
        // Authorization: Bearer sharedBearer  (WRONG)
    }
}
~~~

Risks of this static variable include race conditions, cross-user leakage, lack of TTL/per-purpose authorization, and exposure in heap dumps. Do not fix it by adding synchronization locks; **change the credential model** to fit the actual caller and permission context.

## 8. Lifecycle, Storage, Caching, and Revocation

### 8.1. Token Ownership and Storage

User access tokens should exist only in components designed to receive or use them. If A needs to exchange, keep the subject token strictly scoped to the request and forward it only to a pre-configured trusted STS; never put tokens into queues, databases, URLs, traces, exceptions, access logs, or service metadata.

Service credentials such as client secrets/private keys must be provisioned **per workload**, injected via secret managers or suitable runtime mechanisms, restricted in read access, and rotated. One compromised service must not be able to read credentials belonging to all other services. Workload identity reduces long-lived secret storage, yet still demands issuance policies, rotation, and proof-lifecycle controls.

### 8.2. Tokens Expire; Caching Does Not Turn Them into Service Secrets

Short-lived access tokens can be cached to avoid hitting the STS on every call. Machine token caches must isolate client/workload, issuer, resource/audience, scope, binding, and related policies. Delegation token caches must further isolate **subject, session, actor, tenant, audience, scope, and authorization context** per policy; never cache “by user ID alone” if multiple sessions/tenants or actors carry differing privileges.

Never place **raw access tokens** inside cache keys, metrics, or structured logs. If a technical correlation identifier is needed, use an evaluated, key-managed reference/protection mechanism without turning fingerprints into uncontrolled tracking data. Cache lifetimes must not exceed token lifetimes (minus safety margins) and must handle permission changes and revocation proportional to risk.

### 8.3. Refresh Tokens Are Not Shortcuts for Jobs

Refresh tokens belong to a specific OAuth client and issuance policy. Copying a user's refresh token into a cron job lets the job retain user privileges long-term, creating severe storage and revocation risks. Only use refresh tokens where the application is **explicitly authorized** for that flow, with proper token protection, rotation, revocation, and permission limits. For purely service tasks, prefer obtaining fresh service access tokens via workload identity/client credentials.

### 8.4. Revocation and Changing Permissions

Revoking a token at the authorization server **does not mean** every resource server validating JWTs offline immediately knows the token is invalid. For opaque tokens, introspection reflects `active` status, yet caching still introduces lag. Exchanged tokens may also have independent lifecycles and not automatically expire alongside the subject token. Use short-lived tokens, status checks/denylists, or revocation events where risk warrants; avoid promising “logout invalidates every token instantaneously” unless the system has verified mechanisms proving it.

## 9. Sender-Constrained Tokens, Replay, and Internal Network Risks

Standard bearer tokens can be reused by anyone capturing the string until expiration or revocation. **DPoP** (RFC 9449) and **mTLS-bound access tokens** (RFC 8705) bind tokens to proof of key or certificate possession, reducing the risk of replay from token theft alone. However, a token bound to a user's key **cannot** simply be relayed to another workload.

Some systems require exchanging so the STS issues `token_C` bound to workload B, or clearly designing who signs DPoP proofs for the HTTP method/URI at each hop. Never copy a DPoP proof generated for one URL and reuse it for another URL, or disable binding checks “to make internal calls convenient”.

Internal networks and service meshes do not guarantee tokens have the right scope/audience; TLS/mTLS does not guarantee a user may act on a specific resource. Combine **workload authentication**, **right-resource access tokens**, and **business authorization** downstream.

## 10. Secure Design for Asynchronous Jobs and Event-Driven Flows

A user request may trigger work lasting minutes or days. A common mistake is pushing a bearer access token onto a queue so a worker can “continue with the user's permissions”:

~~~json
{
  "event_type": "RebuildInventoryReport",
  "user_access_token": "<copied-user-token>",
  "scheduled_at": "2026-11-23T08:00:00Z"
}
~~~

That message is **insecure** because queues, dead-letter queues, replays, logs, and backups may retain the token; the token may expire before the job runs; or the worker may replay the token after the user's permissions changed.

A better design passes a **job ID** and minimal data references:

~~~json
{
  "event_type": "RebuildInventoryReport",
  "job_id": "job_7f21",
  "requested_by_ref": "subject_ref_31",
  "tenant_ref": "tenant_ref_02",
  "policy_ref": "inventory-report-v3",
  "scheduled_at": "2026-11-23T08:00:00Z"
}
~~~

The worker uses **its own workload identity** to acquire tokens for Inventory/reporting services. When a job requires active user permissions at execution time, the backend must have a policy to store authorization records, re-verify permissions, or request a delegated token via a mechanism designed for asynchronous work. **`job_id` and `requested_by_ref` are not authorization proofs themselves**: they are metadata that must be verified and reconciled against trusted internal records.

If a user loses permissions between scheduling and execution, the system must explicitly define whether to cancel, deny, or continue the job per business and security policy—never relying on whether an old user token happened not to expire yet.

## 11. Threats and Mitigations

| Threat | Scenario | Mitigation |
| --- | --- | --- |
| **Token theft / replay** | Copying bearer user token from logs or heap to call APIs | TLS, no credential logging, short-lived tokens, narrow audiences; sender-constrained tokens where appropriate. |
| **Confused deputy** | Service A uses user permissions to request elevated rights at B | STS checks subject + actor/client + target + scope; B enforces policies. |
| **Cross-user / cross-tenant leakage** | Caching one shared token across multiple requests | Isolate contexts by user/session/tenant/actor; eliminate shared mutable credentials. |
| **Privilege escalation** | Using an admin token for a read-only job | Dedicated workload service tokens with least privilege and separate credentials. |
| **Wrong audience** | Token with `aud=orders-api` sent to `payments-api` | Enforce audience checks at every resource; exchange when a new token is needed. |
| **Header spoofing** | Sending `X-User-Id: admin` alongside a service token | Trust only verified identities; strip inbound headers; use standard delegation. |
| **Refresh-token exposure** | Worker retains a user's refresh token for months | Use service identities for machine actions; restrict refresh flows to authorized clients. |
| **Token substitution** | Using an ID token as an access token | Validate token type/profile, audience, and intended usage. |
| **SSRF / open redirect** | A sends bearer token to a client-controlled URL | Allowlist downstreams; never forward credentials on redirects to foreign hosts. |
| **Expired/revoked token** | Job uses a token stored for days | Short TTLs, proper token re-acquisition, revocation policies, and state checks. |
| **Wrong actor attribution** | Audits record automated worker actions as direct user actions | Separate subject/actor/service identities and log policy version/correlation ID. |
| **STS outage fallback** | STS fails, so A sends wrong-audience token directly to B | Fail closed; bounded retries; never lower authentication requirements. |

### 11.1. Observability and Auditing

For incident investigation, logs may record **request ID, target route/service, verified client/workload ID, *requested or validated* audience/scope, policy version, decision, and normalized error codes**. For calls on behalf of users, store subject or actor references per data-minimization policies; avoid logging unnecessary raw claims.

Never log `Authorization`, `Cookie`, `Set-Cookie`, refresh tokens, ID tokens, token-exchange `subject_token`/`actor_token`, DPoP proofs, client secrets, or response access tokens. Data in traces and APM must also be scrubbed. Logs are **never storage for service credentials**; masking in a log UI does not save tokens already written into raw log storage.

Auditing must distinguish **gateway allowing forwarding** from **downstream allowing business execution**. A valid user token may pass Orders yet be rejected by Inventory because the item's tenant mismatches; both decisions must be logged separately and linked via a trustworthy correlation ID.

## 12. Error Handling Along Responsibility Boundaries

| Case | Required Behavior | Interpretation |
| --- | --- | --- |
| User lacks valid access token calling Orders | Return 401 per bearer protocol | Authentication failure on the client -> Orders leg. |
| Valid user lacks permission to view order | Return 403 or data-policy response | Business authorization failure for the user subject. |
| Orders holds an Orders token but needs to call Inventory | Use token exchange per policy or right-context service token | Never relay a wrong-audience token. |
| STS rejects Orders client or exchange target/scope | Do not call Inventory; log sanitized error code | Likely policy or service credential configuration issue. |
| STS timeout/5xx when requesting service token | Never fall back to a user token | Infrastructure/availability error; handle timeouts, backoff, circuit breakers. |
| Inventory returns 401 for `token_C` | Never try `token_B` as a “temporary workaround” | Check audience, token expiry, issuer, binding, STS config. |
| Inventory returns 403 for `token_C` | Never auto-request higher scopes | Actor/subject or data permissions do not allow it. |
| Async job no longer has valid delegation | Deny/cancel or re-authorize per policy | Job existence does not imply user delegation remains valid. |

For state-mutating requests, retrying after a timeout is safe only with appropriate idempotency rules. Never resend write operations merely because token exchange succeeded or out of suspicion that the downstream missed the request.

## 13. Recommended Test Scenarios

| Test Case | Scenario | Expected Result |
| --- | --- | --- |
| Valid machine job | Worker requests service token `aud=inventory-api`, scope `inventory:read` | Inventory accepts per workload policy; zero user tokens in job. |
| User token wrong audience | Token `aud=orders-api` sent directly to Inventory | Inventory rejects; audience validator stays enabled. |
| Valid bounded relay | Token issued directly for B, still valid, right scope | B re-verifies token and permits only matching actions. |
| Valid exchange | Orders validates user token and STS issues `token_C` | C receives `token_C` with narrow audience/scope; audit reflects subject/actor if present. |
| STS denies exchange | Orders requests unauthorized target/scope | No `token_C`; zero fallback to `token_B`. |
| Expired token | User token or service token is expired | 401 from relevant resource; never treat expired tokens as usable service secrets. |
| Forged JWT signature | JWT has tampered `sub` or `scope` | B rejects; never loads unverified claims into principals/audits. |
| Inactive opaque token | Introspection returns `active=false` | Reject authentication; never call downstream. |
| Opaque introspection timeout | Authorization server unresponsive | Fail closed; never treat tokens as valid by default. |
| Misused ID token | Client sends ID token to business API | Rejected per profile/type/audience. |
| Cross-user cache | User A calls then User B calls same URL | Never reuses A's user token for B. |
| Cross-tenant cache | Same user switches tenant | Never reuses delegated token from another tenant. |
| Delayed/revoked-permission job | Task runs after user's permissions change | Worker enforces reauthorization/delegation rules; does not rely on stale token. |
| Spoofed actor claim | Client sends arbitrary `X-User-Id` or `act` | Never turns unverified data into subject/actor privileges. |
| Revoked service credential | Workload credential/key rotates | Service re-acquires token under current identity; old tokens handled per policy. |
| DPoP token relayed across wrong hop | Copies user proof for another URL/hop | B rejects invalid binding/proof; handled via exchange design. |
| STS unavailable | Token endpoint times out | Never bypasses authentication; logs sanitized infrastructure error. |
| Token leak canary | Inspect access logs, traces, heap dumps per test environment | Zero raw bearer tokens/refresh tokens/client secrets in logs and errors. |
| SSRF / redirect | Client-controlled upstream URL points to external host | A never forwards credentials to untrusted hosts. |
| Multi-hop A -> B -> C | B must call C within the same workflow | Each hop enforces its own audience, scope, and policy; never blasts user tokens everywhere. |

Checking HTTP status codes alone is insufficient. Inspect **actual outbound calls** to the authorization server and downstreams: which credentials are sent, to which hostnames, with the right audience, whether anything gets logged/redirected, and whether STS outages cause the application to switch to insecure fallbacks.

## 14. Implementation Checklist

- [ ] Classify every call as a **machine action** or **delegated user action**; never pick a token simply because one happens to be in the request.
- [ ] Issue **dedicated workload identities/credentials** and least-privilege permissions for standalone jobs/services.
- [ ] Use **client credentials** when the action belongs to the service; use policy-governed **token exchange/delegation** when the action belongs to a user.
- [ ] Relay user access tokens only when the token matches the downstream's intended audience, scope, policy, and sender constraints.
- [ ] Block using **ID tokens** and **refresh tokens** as service access tokens.
- [ ] Verify JWTs/opaque tokens, issuer, audience, expiry, token type, and business permissions at every resource server.
- [ ] Never trust unverified claims, spoofed identity headers, or internal IPs in place of authorization checks.
- [ ] Never store user tokens in configs, images, shared secrets, queues, DBs, URLs, analytics, logs, traces, or static variables.
- [ ] Set TTLs/cache keys matching subject, actor, tenant, resource, scope, and token binding; maintain rotation/revocation policies.
- [ ] Protect mTLS/DPoP proofs, keys, and tokens per hop; never reuse proofs intended for another URL.
- [ ] Fail closed when STS/PDP/introspection fails; never downgrade to a wrong-audience token.
- [ ] Test cross-user/cross-tenant access, stale permissions, token leaks, replay, SSRF, and asynchronous jobs.

## 15. Takeaways and References

A **user access token** proves an access context granted to a user/client for one or a few specific resources; it is **not** a workload password and cannot arbitrarily substitute for service identity. When services perform their own tasks, authenticate them with their own identities and request only needed permissions. When services act on behalf of users, use explicit policy-governed delegation/on-behalf-of mechanisms, verify audiences/scopes, and record actors when needed. Every resource server must validate credentials meant for itself; every token must be guarded against leaks, replay, and misuse across its entire lifecycle.

Related standards:

- **RFC 6749 — OAuth 2.0 Authorization Framework:** roles, client credentials grant, access tokens, and refresh tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending bearer tokens over HTTP and error handling.
- **RFC 7009 — OAuth 2.0 Token Revocation:** authorization server token revocation mechanisms.
- **RFC 7519 — JSON Web Token (JWT):** claims such as `iss`, `sub`, `aud`, `exp`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active status and metadata of opaque tokens.
- **RFC 8693 — OAuth 2.0 Token Exchange:** subject token, actor, target audience/resource, and delegated access.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate-bound tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** constraining target resources when requesting access tokens.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT profile for resource server access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to proof of key possession.
- **OWASP Cheat Sheet Series:** guidance on secret management, logging, and application-context token protection.
