# Service Account Isolation

In a microservices architecture, processes routinely call each other's APIs without a human user directly involved. An `order-service` may reserve stock at `inventory-service`; `billing-worker` may generate invoices; `refund-worker` may process refunds. If all of those processes share **one service account, one client secret, and one permission set**, exposing a single service's credentials could let an attacker exercise the permissions of many other services. **Service account isolation** is the design practice of separating identities, credentials, permissions, and lifecycles per workload to shrink the blast radius when any component is compromised.

This lesson belongs to the **Service to service** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on trust models and token lifecycles in OAuth 2.0/OIDC: JWTs and opaque tokens, access/refresh tokens, issuers, audiences, scopes, key storage, revocation, and mitigating token theft or reuse. When applying these principles, clearly separate a **service account identity** from the **access token** a service uses to access a resource server.

After this lesson, you will be able to:

- Explain what a service account is and distinguish workload identity, OAuth client, service principal, and end-user identity.
- Choose isolation boundaries by **workload, environment, trust domain, tenant, and business purpose**.
- Design least-privilege permissions, audiences, and scopes for each caller -> resource server pair.
- Protect and rotate client credentials; evaluate when to use workload identity federation, mTLS, or sender-constrained tokens.
- Prevent one service from assuming another's identity, misusing tokens across audiences, or accessing another tenant's resources.
- Test and respond to a compromised service account without bringing down the entire system.

## 1. What Is a Service Account?

A **service account** is an identity issued to an application, service, automated task, or workload. Terminology varies by platform: service account in Kubernetes, service principal in an IAM system, OAuth 2.0 confidential client, workload identity, or an organization-managed machine identifier.

These concepts **can be linked together, yet are not automatically identical**:

| Concept | Purpose | Example |
|---|---|---|
| **Workload/service identity** | Identifies the actual running process | `order-service/prod` |
| **OAuth client registration** | Application identity authenticated by the Authorization Server (AS) when requesting tokens | `order-api-prod` |
| **Platform service account** | Process identity inside Kubernetes/cloud/IAM | `system:serviceaccount:orders:order-api` |
| **Client credential** | Proof the workload uses to verify its identity | Private key, mTLS certificate, workload assertion, or client secret |
| **Access token** | API access credential issued by the AS carrying audience/scope/lifetime | Token used to call `inventory-api` |
| **End-user identity** | Identity of the human user performing/authorizing a task | `user-42` |

A service account is **not** an access token. It is an identity that can be authenticated via multiple methods and issued access tokens per policy. Nor should `client_id` be treated as a secret: client IDs are typically public identifiers; authentication strength depends on the accompanying proof and AS policy.

In OAuth 2.0, the **Client Credentials grant** (RFC 6749) is generally appropriate for machine-to-machine calls when the client acts under permissions granted to itself. The OAuth client must be authenticated by the AS using its registered method. This flow **does not prove an end user is logged in**; if an operation requires user consent or permissions, design a proper user authorization or delegation mechanism.

## 2. The Problem: Sharing a Single Service Account

Suppose operations creates a `backend-global` client with broad privileges:

```text
client_id = backend-global
allowed audiences = inventory-api, payments-api, profiles-api
allowed scopes    = inventory:reserve payments:charge
                    payments:refund profiles:export
credential        = same client secret across every service
```

`order-service`, `notification-worker`, and `refund-worker` all receive this secret for deployment convenience:

```mermaid
flowchart LR
    O[order-service] --> S[(Shared credential)]
    N[notification-worker] --> S
    R[refund-worker] --> S
    S --> A[Authorization Server]
    A --> I[inventory-api]
    A --> P[payments-api]
    A --> U[profiles-api]
```

If `notification-worker` is compromised, an attacker can use the shared credential to obtain tokens carrying `payments:refund` or `profiles:export`, even though sending notifications requires neither permission. The system also struggles to tell which service actually performed an action when all three authenticate as one client.

Consequences:

- **Lateral movement:** pivoting from a weaker workload to more sensitive APIs or data.
- **Large blast radius:** rotating credentials requires updating many applications; revoking it can cut off every service at once.
- **No individual accountability:** audit logs show only `backend-global`, obscuring which workload made the request.
- **Inability to enforce least privilege:** granting a permission to one service simultaneously grants it to every service sharing that identity.
- **Mixed trust boundaries:** dev, staging, and production—or separate tenants—can inadvertently share identities and tokens.

Service account isolation replaces shared identities with **distinct identities paired with narrow policies**. No standard dictates “strictly one service account per container”: sensible boundaries depend on trust levels, permitted actions, and deployment topology.

## 3. Along Which Boundaries Should You Isolate?

### 3.1. By Workload and Business Responsibility

Two services with different responsibilities should hold separate identities and permissions:

| Workload | Illustrative OAuth Client / Service Account | Target Resource Server | Typical Scopes |
|---|---|---|---|
| `order-api` | `order-api-prod` | `inventory-api` | `inventory:reserve`, `inventory:release` |
| `billing-worker` | `billing-worker-prod` | `payments-api` | `payments:charge` |
| `refund-worker` | `refund-worker-prod` | `payments-api` | `payments:refund` |
| `notification-worker` | `notification-worker-prod` | `messages-api` | `notifications:send` |
| `analytics-export` | `analytics-export-prod` | `reports-api` | `reports:export` |

Each workload receives only the scopes it genuinely requires. A permission such as `payments:refund` should be restricted to the refund workflow with additional conditions, rather than granted to every service calling `payments-api`.

Isolated trust boundary diagram:

```mermaid
flowchart TB
    subgraph W1[Workload: order-api]
      O[Identity order-api-prod]
    end
    subgraph W2[Workload: refund-worker]
      R[Identity refund-worker-prod]
    end
    A[Authorization Server]
    I[inventory-api]
    P[payments-api]
    O -->|request token inventory:reserve| A
    R -->|request token payments:refund| A
    A -->|T1: aud inventory-api| O
    A -->|T2: aud payments-api| R
    O -->|Bearer T1| I
    R -->|Bearer T2| P
```

Both workloads can run in the same cluster while **sharing zero credentials**, and the AS grants permissions strictly per specific identity.

### 3.2. By Deployment Environment

Production, staging, and development typically have distinct protection requirements, data sensitivity, and release lifecycles. Separate identities and credentials:

```text
order-api-dev       -> inventory-api-dev
order-api-staging   -> inventory-api-staging
order-api-prod      -> inventory-api-prod
```

The AS/resource server must enforce matching audiences, issuers, trust domains, and policies. Do not just append `-prod` to a client ID and assume isolation exists: if environments share a client secret, accept cross-audience tokens, or hold cross-environment cloud IAM permissions, the boundary can still be broken.

Separation can span distinct AS realms/tenants, cloud accounts/projects, namespaces, secret stores, network segments, and policies. Isolation depth depends on risk, yet you must test whether a dev credential can ever acquire a token to call a production API.

### 3.3. By Tenant, Sensitive Resources, and Blast Radius

In multi-tenant systems, a shared service may serve thousands of tenants. An OAuth client per tenant is not always necessary; what matters is that every request carries a **trustworthy tenant context** and the backend enforces resource-level permissions.

Selectable isolation levels:

1. **Per-workload client, tenant enforced at backend:** fits shared-infrastructure services with strict tenant policies.
2. **Dedicated client or workload identity for sensitive tenants:** limits blast radius if one tenant/workload is compromised, trading off operational overhead.
3. **Dedicated trust domain/IAM/AS:** fits when strong regulatory, data, or operational isolation is required.

Never rely on `tenantId` in URLs, self-declared `X-Tenant` headers, or cache keys keyed solely by `sub` to grant permissions. Tenants must bind to verified identities/permissions and be checked against target resources.

### 3.4. For Emergency and Privileged Tasks

Privileged operations such as migrations, bulk exports, rotations, or data recovery require dedicated identities, short-lived permissions, and thorough auditing. Never grant permanent `database:admin` rights to the everyday `order-api` merely because migrations happen occasionally.

Break-glass identities, if used by an organization, must follow separate issuance, monitoring, and revocation procedures, never sharing secrets in regular application deployments.

## 4. Issuing and Validating Access Tokens for a Service Account

### 4.1. Client Credentials with Narrow Permissions

Suppose `billing-worker-prod` is registered with the AS and allowed to request scope `payments:charge` for audience `payments-api`. The client uses its dedicated credential to authenticate with the AS:

```mermaid
sequenceDiagram
    autonumber
    participant B as billing-worker-prod
    participant A as Authorization Server
    participant P as payments-api
    B->>A: Client Credentials + requested resource/scope
    Note over A: Authenticate client + issuance policy
    A-->>B: Access token T, aud=payments-api
    B->>P: POST /charges + Bearer T
    Note over P: Verify token + caller + data permissions
    P-->>B: 201 Created or rejection
```

Illustrative form request, intentionally omitting the specific client authentication mechanism:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=payments%3Acharge
```

In real deployments, the request **must authenticate the client** per AS configuration—such as mTLS, `private_key_jwt`, or a client secret over a protected channel. Parameters specifying resource/audience depend on the AS and support for Resource Indicators (RFC 8707) or an equivalent mechanism; requesting `scope=payments:charge` alone does not guarantee the AS issues a token with the right audience.

Illustrative JWT access token:

```json
{
  "iss": "https://id.example.com",
  "sub": "service-billing-worker-prod",
  "client_id": "billing-worker-prod",
  "aud": ["payments-api"],
  "scope": "payments:charge",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893456000,
  "jti": "charge-req-token-8b2"
}
```

Timestamps are illustrative only. Depending on the issuance profile, `sub` may be the client identifier or another value; backends must rely on identity claims **verified by the AS and specified by the trust contract**, never assuming `sub` always equals `client_id`. This example token lacks a signature and cannot serve as authentication proof.

### 4.2. What Must the Resource Server Check?

When `payments-api` receives `POST /charges`, it must execute layered checks:

1. **Verifiable token:** signed JWTs must have a trusted issuer and key, an allowlisted algorithm, and a valid signature; opaque tokens require introspection/a trusted AS check.
2. **Right destination:** `aud` includes `payments-api` and the token purpose is an access token for this API; reject ID tokens or refresh tokens.
3. **Valid timing:** check `exp`, `nbf`, and other lifetime constraints. Cached keys in JWKS never make expired tokens valid again.
4. **Action-matched scope:** charge operations require `payments:charge`; refunds require `payments:refund`. Parse scopes per AS format and check exact membership.
5. **Authorized caller:** if policy requires only `billing-worker-prod` to create charges, verify the authenticated client identity against an allowlist; scope may be necessary yet insufficient.
6. **Resource constraints:** verify merchant, tenant, order, amount, limits, idempotency, and order state before executing.
7. **Sender constraint if applicable:** mTLS/DPoP-bound tokens must be proven on the receiving hop, not merely present as strings.

A token with `payments:charge` does not mean anyone holding it can charge any merchant. Tenant, account, and business-state rules still belong to `payments-api`.

### 4.3. Separating Audience and Scope

A token `T_payment`:

```text
aud = payments-api
scope = payments:charge
client_id = billing-worker-prod
```

Must never be used to call `inventory-api`, even if a gateway route accidentally forwards requests there. When a service calls multiple APIs, prefer obtaining separate access tokens per resource:

| Access Token | Audience | Scope | Receiving Service |
|---|---|---|---|
| `T_stock` | `inventory-api` | `inventory:reserve` | `inventory-api` |
| `T_charge` | `payments-api` | `payments:charge` | `payments-api` |
| `T_notify` | `messages-api` | `notifications:send` | `messages-api` |

An AS may intentionally issue multi-audience tokens, yet broader usage scope increases impact if leaked. A compromised service must not use broad-audience tokens to move laterally across other APIs.

## 5. Service Account Authentication Methods and Isolation Strength

**Never equate “having separate service accounts” with “being secure”.** If every workload can read every other workload's secrets, identity spoofing remains possible.

| Method | Proof Used by Service | Advantages | Conditions/Risks to Manage |
|---|---|---|---|
| **Client secret** | Shared secret registered at AS | Easy integration, broad compatibility | Static secrets are easily copied; requires separate storage, rotation, and access controls |
| **`private_key_jwt`** | Client signs JWT assertion with private key | No shared secret sent to AS | Private key must be protected; bind client/AS; short assertion TTL; prevent replay |
| **mTLS client authentication** | Client certificate and private key | Authenticates via TLS; fits mesh/PKI setups | Manage certificates, private keys, identity mapping, and rotation |
| **Workload identity federation** | Short-lived platform/trust-domain assertion | Avoids distributing long-lived client secrets | Trust only configured issuer/audience/subject; prevent spoofing and mapping mistakes |
| **SPIFFE/SPIRE or service mesh identity** | Workload identity / X.509-SVID or JWT-SVID per model | Standardized workload identity and internal mTLS | Trust domain, attestation, policies, and OAuth client linking if needed |

A common pattern is **platform-issued short-lived workload proof**, verified by the AS or token exchange service to issue API access tokens. Mapping Kubernetes/cloud identities to OAuth clients must be exact: a Kubernetes service account token itself **does not automatically become** a valid OAuth access token for every API.

### 5.1. Client Secrets: Isolating Secrets by Identity

If selecting client secrets, enforce at minimum:

- Each OAuth client/workload has a **distinct secret**, generated with strong randomness; never share across environments.
- Secrets never appear in images, Git, logs, terminal history, or error responses; fetch via a controlled secret manager/identity platform.
- Secret read permissions belong strictly to the matching workload and authorized operators.
- Maintain **provisioning, testing, rotation, revocation, and auditing** processes; prepare for secret exposure.
- If the AS supports overlapping credential versions for zero-downtime rotation, enforce time bounds and revoke the old secret after cutover.

Never assign different secrets while letting the entire namespace read all secrets. Isolating secret stores and access permissions is core to service account isolation.

### 5.2. Workload Identity Federation: Identifying the Exact Workload

Suppose a workload in namespace `orders` receives a platform-issued assertion with a specific subject:

```text
issuer:   https://cluster-issuer.example.com
subject:  system:serviceaccount:orders:order-api
audience: token-exchange.example.com
expiry:   short-lived
```

The AS/token-exchange service accepts assertions only from trusted issuers, verifies signature, audience, expiry, and exact subject, and then maps to `order-api-prod`. Overly broad mappings like “every service account in the cluster maps to `billing-worker-prod`” break isolation.

Accompanying controls:

1. Restrict which workloads may obtain assertions intended for the AS; never mount tokens into Pods that do not need them.
2. Bind explicit issuer–audience–subject tuples; never accept assertions simply because they were signed by some cluster.
3. Protect metadata/token-exchange endpoints against access and identity spoofing by other workloads.
4. Check lifetimes, revocation capabilities, and proof lifecycles when services are replaced.
5. In multi-tenant or multi-cluster setups, separate trust domains and mapping policies accordingly.

Federation reduces static secret management, yet can still be abused if an attacker controls the legitimate workload itself; narrow audiences, least privilege, and anomaly detection remain necessary.

### 5.3. mTLS: Channel Identity and Token Sender Constraints

**mTLS** authenticates both sides of a TLS connection when certificates are properly configured and verified. It helps ensure connections originate from a certificate-holding workload, yet **mTLS on hop A -> B does not replace token permissions** or API operation policies.

OAuth 2.0 mTLS client authentication and mTLS-bound access tokens (RFC 8705) are related but distinct goals:

- mTLS client authentication uses certificates to **authenticate OAuth clients with the AS**.
- Certificate-bound access tokens tie tokens to certificates, requiring the resource server to verify binding proof on the connection or per the deployed profile.

When gateways/sidecars terminate TLS, determine which hop verifies certificate binding. Never assume forwarding raw `Authorization` headers across proxies preserves proof of key possession. If valid proof cannot traverse hops, token exchange or a proper internal authorization mechanism may be needed.

## 6. Example Kubernetes Service Account Layout

A Kubernetes ServiceAccount is a **platform-level workload identity**. The configuration below only illustrates separating accounts between two deployments; it **does not implement OAuth clients, grant OAuth permissions, or guarantee network isolation**.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: orders
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: refund-worker
  namespace: payments
automountServiceAccountToken: false
```

On the `order-api` deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      serviceAccountName: order-api
      automountServiceAccountToken: false
      containers:
        - name: order-api
          image: registry.example.com/order-api:1.0.0
```

**Why set `automountServiceAccountToken: false`?** If the application does not call the Kubernetes API or use projected service account tokens for federation, avoiding default token mounts shrinks Kubernetes API credential exposure. When workload identity federation via projected tokens is genuinely needed, configure **projections with appropriate audience/expiry** per platform capability and mount them only in workloads requiring them, rather than enabling default mounts everywhere.

Example projection when federation is truly needed (illustrative; must match workload/AS setup):

```yaml
volumes:
  - name: workload-identity
    projected:
      sources:
        - serviceAccountToken:
            path: assertion
            audience: token-exchange.example.com
            expirationSeconds: 3600
```

Such a projected token must be mounted at an appropriate path for the consuming container; the receiver must verify the assertion's issuer/audience/subject, and platform-enforced TTLs may differ from requested values depending on system limits. **This is proof for federation**, not automatically an access token for `payments-api`.

For genuine isolation, combine with:

- **RBAC:** grant Kubernetes API permissions only when needed; restrict Secret reads, Pod creation, and impersonation rights.
- **Network/egress policies:** restrict which services can call APIs and token/metadata endpoints.
- **Secret access policies:** `order-api` must not be able to read `refund-worker`'s keys.
- **Namespace/project isolation:** organize by trust domain and operations without blindly treating namespaces as complete security boundaries.
- **Pod/container security:** restrict host access, volumes, and ability to read other workloads' credentials.

## 7. Issuance Policies per Service Account

A design can be modeled as the relationship chain:

```text
authenticated workload identity
    -> registered OAuth client
    -> allowed audience(s)
    -> allowed scope(s)
    -> resource-server authorization
    -> concrete business resource
```

**Illustrative** policy example, not default configuration syntax for a specific AS/gateway:

```yaml
serviceAccounts:
  order-api-prod:
    workloadSubjects:
      - "system:serviceaccount:orders:order-api"
    allowedTokenRequests:
      - audience: inventory-api
        scopes: [inventory:reserve, inventory:release]

  billing-worker-prod:
    workloadSubjects:
      - "system:serviceaccount:payments:billing-worker"
    allowedTokenRequests:
      - audience: payments-api
        scopes: [payments:charge]

  refund-worker-prod:
    workloadSubjects:
      - "system:serviceaccount:payments:refund-worker"
    allowedTokenRequests:
      - audience: payments-api
        scopes: [payments:refund]

resourceServers:
  payments-api:
    expectedIssuer: https://id.example.com
    expectedAudience: payments-api
    routePolicies:
      - method: POST
        path: /charges
        requiredScopes: [payments:charge]
        allowedClients: [billing-worker-prod]
      - method: POST
        path: /refunds
        requiredScopes: [payments:refund]
        allowedClients: [refund-worker-prod]
```

`allowedClients` conditions are valid only when `client_id` or its equivalent comes from a **verified access token** and trusted AS profile. Never take `X-Client-ID`, body `clientId`, or URL parameters as proof of caller identity.

Distinguish **token issuance permissions** from **API execution permissions**:

- The AS controls **who may request tokens with which audience and scopes**.
- The resource server controls **which actions a token may call**.
- Business logic controls **whether the action is valid on specific data**.

For sensitive actions, combine scopes with caller allowlists or attribute policies. For instance, `payments:refund` may require approval workflows, amount caps, merchant/tenant constraints, and idempotency—even when the token carries the matching scope.

## 8. Spring Security: Checking Scopes and Calling Services

For `payments-api` using Spring Security OAuth2 Resource Server in a Servlet architecture, endpoints can require individual scopes:

```java
@Configuration
@EnableWebSecurity
public class PaymentsSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/charges")
                    .hasAuthority("SCOPE_payments:charge")
                .requestMatchers(HttpMethod.POST, "/refunds")
                    .hasAuthority("SCOPE_payments:refund")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
```

This example shows only scope -> endpoint mapping. Configure `JwtDecoder` with trusted issuer, keys, and allowed algorithms; an **audience validator** must check `payments-api`, as standard resource server configs must not be assumed to automatically enforce every audience/caller policy. When using opaque tokens, configure introspection instead of a JWT decoder per the AS profile.

Binding the service account and data-level permissions can live in the service layer (Java pseudocode):

```java
public ChargeResult createCharge(AuthenticatedCaller caller, ChargeCommand cmd) {
    // Authorization filter already verified the access token and payments:charge scope.
    requireClientId(caller, "billing-worker-prod");
    requireMerchantTenantPermission(caller, cmd.merchantId(), cmd.tenantId());
    requireOrderAndAmountMatch(cmd.orderId(), cmd.amount());
    return charges.createWithIdempotency(cmd.idempotencyKey(), cmd);
}
```

`AuthenticatedCaller` and the `require...` methods are application-designed illustrations. `caller` must be built from verified tokens/identities, never assigned from submitted input. Enforce granular policies when endpoints expose multiple HTTP methods, encoded paths, route rewrites, or direct internal paths bypassing gateways.

## 9. Limiting Lateral Movement Across Multiple Hops

Consider the chain:

```text
frontend -> api-gateway -> order-api -> inventory-api -> payments-api
```

If the initial user token has `aud=order-api`, `order-api` must not forward it to `payments-api` and ask to disable `aud` checks. Likewise, a `client_credentials` token with `aud=inventory-api` must never be reused at `payments-api`.

Distinguish three models:

| Model | Who Is the Primary Subject? | What Does the Backend Receive? | When Is It Appropriate? |
|---|---|---|---|
| **Machine-to-machine** | Calling service account | Access token issued for the client and target API | Automated tasks with independent machine permissions, no user permissions needed |
| **On-behalf-of / token exchange** | User + acting service | New access token with downstream audience/scope per AS policy | Must preserve user authorization context across hops |
| **Trusted internal context** | Authenticated gateway/delegated service | Identity context with guaranteed provenance | Internal systems deliberately delegating auth instead of relaying raw tokens |

OAuth 2.0 Token Exchange (RFC 8693) can support token exchange per AS policy; systems must govern principal, actor, audience, and scope upon issuance. **Never inject a user's `sub` into a `client_credentials` token and treat it as user consent.** That constitutes delegation spoofing.

Every downstream call should use a token with the **exact audience** and **least-privilege scope**. Pair this with network egress policies and downstream allowlists so a compromised workload struggles to reach unrelated APIs. Network policies reduce connectivity; they do not replace backend token and permission verification.

## 10. Per-Account Credential and Token Lifecycles

### 10.1. Separating Credential Lifecycles from Access Token Lifetimes

| Component | Lifecycle | Consequence If Conflated |
|---|---|---|
| Client secret/private key/certificate | Provisioned, rotated, and revoked per service account | Compromised credential can keep minting **new tokens** |
| JWT/opaque access token | Issued by AS with `exp`, audience, scope, and revocation policy | Issued tokens can remain usable until expiry unless invalidated via verification checks |
| Refresh token | Exists in AS-permitted flows; should not be assumed for `client_credentials` | Refresh tokens accidentally sent to APIs or stored unprotected |
| Session/identity assertion | Has platform-enforced TTL and verification policies | Old/other workloads use assertions to spoof service accounts |
| JWKS / introspection cache | Reuses keys or verified status within valid TTL | Accepts stale tokens after revocation or expiry |

**Revoking a client secret does not immediately invalidate all previously issued access tokens.** If resource servers verify JWTs offline only, already-issued tokens may remain valid until `exp`. Incident response must address both blocking new token issuance **and** blocking circulating old tokens.

### 10.2. Acquiring New Tokens and Refreshing

Client Credentials normally uses client authentication to request a fresh access token before expiration; **never assume the AS returns a refresh token**. If a separate refresh flow is used, use refresh tokens strictly with the AS under allowed grants. Never relay ID tokens or refresh tokens to business backends.

Cache access tokens keyed by:

```text
cacheKey = (serviceAccountIdentity,
            trustedIssuer,
            requestedAudience,
            requestedScopes,
            relevantAuthorizationContext)
```

Never pull `refund-worker-prod`'s cached token to serve `billing-worker-prod` simply because both call `payments-api`. Token caches must enforce hard expiration ahead of `exp` and prevent concurrent instances from stampeding token refreshes. Tokens with DPoP/mTLS bindings must also bind to the matching key/certificate on reuse.

### 10.3. Credential Rotation and Emergency Revocation

Scheduled rotation process:

1. Create a new credential for the **exact** service account and store it in a controlled secret store.
2. If the AS supports overlapping old and new versions over a brief window, roll out workloads gradually with the new credential.
3. Test token acquisition for granted audiences/scopes; monitor 401/token endpoint failure rates.
4. Disable the old credential, purge old copies from deployment systems, and confirm no workloads remain on the old version.
5. Assess how long tokens issued prior to rotation remain permitted and whether additional revocation is warranted.

When a credential is **compromised**, prioritize blocking new token issuance, revoking/limiting active tokens via AS mechanisms, restricting network access, and auditing called APIs. Steps may run concurrently depending on severity, yet other services need not rotate credentials if true isolation was maintained.

### 10.4. Revocation and Stolen Tokens

Bearer access tokens can be reused by anyone holding the string until expiration or blocking. Combine:

- **Appropriate access token TTLs** proportional to risk.
- **Narrow audiences and scopes**, limiting abusable APIs/actions.
- **Opaque token introspection** or JWT revocation mechanisms (denylists, state checks) when early revocation detection is required.
- **Sender-constrained tokens** such as mTLS-bound access tokens or DPoP with proper proof verification at the resource server.
- **Protected credential storage**, keeping tokens and secrets out of logs, traces, URLs, and error messages.
- **Anomaly monitoring per service identity**, audience, action, connection origin, and frequency.

If opaque token `active=true` results are cached at gateways/resource servers, cache duration must respect revocation latency budgets; cache hits must never extend validity indefinitely. With signed JWTs, a cached JWKS key never permits ignoring `exp` or `aud`.

## 11. Auditing and Observability per Service Identity

Account isolation enables action attribution:

```text
event: payment_charge_created
authenticated_client: billing-worker-prod
issuer: id.example.com
audience: payments-api
action: payments:charge
tenant: tenant-17
request_id: req-8321
decision: allow
```

This is a conceptual log entry; minimize personal and sensitive data per policy. Never log raw access tokens, refresh tokens, private keys, client secrets, or bearer headers. When token correlation is needed, consider a properly evaluated, key-managed internal fingerprint/HMAC with restricted visibility rather than putting raw tokens in metric labels.

Monitoring should answer:

- Which service accounts request tokens, for which audiences, with which scopes, and at what rate?
- Which APIs receive requests from which identities, for which actions, and on which tenants/resources (within logging bounds)?
- Has a client that normally calls only `inventory-api` started requesting `payments-api` tokens?
- Are old credentials still used after a rotation window?
- Where are `401/403` errors, introspection timeouts, JWKS refreshes, and abnormal token exchanges spiking?

Never trust caller-supplied `X-Service-Name` headers for audit attribution. Logs must rely on verified client identities/tokens or trusted mTLS channels.

## 12. Common Design Mistakes

| Mistake | Risk | Sound Design |
|---|---|---|
| Every service uses `backend-global` | One leaked credential opens privileges across many APIs | Distinct accounts and credentials per workload/trust boundary |
| Distinct client IDs sharing one client secret | One service can impersonate another if AS/mapping allows | Dedicated secrets/keys and dedicated credential access controls |
| Dev and prod share identities/permissions | Lower-environment workloads reach production | Separate environments, issuers/audiences/policies, and credentials |
| Every Pod can read every service's tokens/secrets | Lateral movement and identity spoofing | K8s RBAC, secret access, pod security, and isolation |
| Authorizing solely from `client_id` in request body | Clients self-declare identities | Trust only client IDs/subjects verified by AS/PKI |
| Skipping `aud` check on JWTs | Tokens issued for another API are reused | Every resource server validates its own audience |
| `service:admin` scope used for all actions | Leaked token grants full privileges | Split scopes by service/action |
| Having `payments:charge` allows refunds | Mixes payment and refund privileges | Separate `payments:refund` + approval policies |
| Valid JWT works across all tenants | Cross-tenant access | Tenant/resource authorization in backend |
| Forwarding `aud=order-api` user token to payment API | Token used by wrong recipient | Token exchange/delegation or right-audience access token |
| Revoking secret without addressing issued tokens | Old tokens may remain valid | Revocation policy and time-to-expiry controls |
| Caching tokens by API name alone | Mixing tokens across service accounts | Cache key includes principal, audience, scope, issuer |
| Enabling mTLS while dropping scope/permission checks | Valid services can run any action | Channel auth + token validation + authorization |
| Relaying DPoP/mTLS-bound tokens without proof | Sender constraint lost or mischecked | Valid proof per hop or token exchange |
| Logging `Authorization` headers | Token leakage and replay | Redaction, no credential logging, safe monitoring |
| Sending refresh tokens to resource servers | Exposes ability to mint new access tokens | Refresh strictly with the AS if grant supports it |

## 13. Testing Isolation with Negative Scenarios

Systems should run tests using sample service accounts `order-api-prod`, `billing-worker-prod`, and `refund-worker-prod`:

| Test Case | Action | Expectation |
|---|---|---|
| **Valid identity/permission** | `billing-worker-prod` requests T (`aud=payments-api`, `payments:charge`) then POST /charges | Passes token/scope checks; business logic verifies merchant/tenant/idempotency |
| **Wrong service account** | `order-api-prod` requests scope `payments:refund` | AS denies issuance or grants only permitted rights |
| **Wrong audience** | Token `aud=inventory-api` calls `payments-api` | Resource server rejects with 401 |
| **Missing scope** | `payments:charge` calls POST /refunds | 403, no refund executed |
| **Lookalike scope** | `payments:charge:preview` calls POST /charges | Rejected for `payments:charge` when policy demands exact match |
| **Cross-environment credential** | Dev secret requests prod token or calls prod API | Rejected at AS/API per trust domain design |
| **Cross-service secret** | `order-api` workload reads `refund-worker`'s credential | Secret access blocked |
| **Header spoofing** | Sends `X-Client-ID: refund-worker-prod` | No refund permissions granted |
| **User token without delegation** | End-user token meant for `order-api` calls `payments-api` | Rejected for wrong audience or missing delegation |
| **Cross-tenant** | Right-scoped token requests another tenant's data | Backend denies access to resource |
| **Expired/revoked token** | Past `exp` or introspection `active=false` | 401; does not rely on cached JWKS |
| **Invalid sender constraint** | DPoP/mTLS-bound token lacks valid proof | Rejected |
| **Revoked credential** | Disabled client attempts to request new token | AS rejects; old tokens handled per revocation policy |
| **Backend bypass** | Calls API directly bypassing gateway | Backend still enforces authn/authz |
| **Wrong-principal cache** | Request token for account A, then request for account B | Cache never returns A's token to B |
| **AS/introspection outage** | Unverified new token | Fail closed; never serve past-TTL entries |

Beyond functional tests, **simulate a compromised workload in a test environment** to measure blast radius: can that workload read another service's secrets, obtain sensitive scopes, call APIs in another environment, or cross tenant boundaries? That tests real configuration far more effectively than reading role tables on paper.

## 14. Implementation Checklist

1. **Inventory workloads:** list all services, jobs, workers, cron tasks, and where they run; identify which truly need machine identities.
2. **Define boundaries:** split accounts by responsibility and environment; split further by trust domain/tenant/privilege when required.
3. **Register distinct identities:** OAuth clients or workload identities with owners, purposes, authentication methods, and lifecycle processes.
4. **Define token-issuance policies:** allow each client only matching audiences, scopes, and grants; never treat requested scopes as granted scopes.
5. **Protect credentials:** separate secrets/keys/certs, least-privilege read access, rotation, revocation, and auditing; prefer short-lived proof when supported.
6. **Protect resource servers:** verify issuer, signature/introspection, expiry, token type, audience, scope, service identity, and sender-constraint bindings.
7. **Business authorization:** verify tenant, owner, merchant, amount, state, and idempotency; machine identity never replaces user permissions.
8. **Protect multi-hop flows:** acquire right-audience tokens, use delegation/token exchange when needed, constrain egress, and avoid arbitrary forwarding.
9. **Establish lifecycles:** cap access token lifetimes, protect token caches, manage keys/JWKS/introspection, revocation, and AS-outage handling.
10. **Test negative paths:** wrong account/secret/audience/scope/tenant, expired/revoked tokens, leaked credentials, backend bypasses, and mTLS/DPoP proofs.

### Reasoning Exercises

The system defines `order-api-prod` and `refund-worker-prod` with two distinct private keys. The AS issues:

```text
T1:
  client_id = order-api-prod
  aud       = inventory-api
  scope     = inventory:reserve

T2:
  client_id = refund-worker-prod
  aud       = payments-api
  scope     = payments:refund
```

**Scenario A:** An attacker obtains `T1` and calls `payments-api` to trigger a refund. **Outcome:** `payments-api` must reject it because both audience and scope mismatch. Isolating service accounts limits which resources an attacker can reach with this token.

**Scenario B:** An attacker compromises `order-api-prod` and tries to request a `payments:refund` token from the AS. **Outcome:** The AS must reject per this account's policy; holding `order-api-prod`'s credential does not grant access to `refund-worker-prod`'s identity.

**Scenario C:** An attacker reads **`refund-worker-prod`'s private key** from a shared secret store. **Outcome:** Isolation has been broken at the credential-protection layer, despite having distinct client IDs. Fix secret read permissions, revoke/rotate the exposed key, and inspect already-issued tokens.

**Scenario D:** The AS disables `refund-worker-prod`, yet an unexpired JWT `T2` exists and `payments-api` only verifies offline. **Outcome:** The backend may continue accepting `T2` until `exp` unless revocation or additional state checks exist. Disabling a client must align with resource server revocation strategies.

**Core principle:** *service account isolation works only when identities, credentials, token-acquisition rights, audiences, scopes, and resource permissions are all isolated simultaneously*. Distinct service account names are only the first step; systems must demonstrate that a compromised workload cannot easily borrow another workload's identity or privileges.

### Standard References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) (Client Credentials)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
