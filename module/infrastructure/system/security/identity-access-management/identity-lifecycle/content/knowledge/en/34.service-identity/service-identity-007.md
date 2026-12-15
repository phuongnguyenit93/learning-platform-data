# Service-to-Service Auth – Authenticating Between Services in IAM Identity Lifecycle Management

## Learning Objectives

After this lesson, learners can:

- Explain **service-to-service authentication (S2S auth)** and why systems must identify, authenticate, and authorize **workload identities** rather than only human users.
- Distinguish **authentication, authorization, token issuance, token validation, transport encryption, identity provisioning**, and **accountability** within a service-to-service call.
- Choose appropriately among **OAuth 2.0 client credentials, token exchange, workload identity federation, mutual TLS (mTLS), machine certificates, and SPIFFE/SPIRE** based on trust boundaries.
- Validate **issuer, subject/client identity, audience, scope, signature/keys, lifetime, tenant, token binding, and authorization policy** at the receiving API.
- Understand risks such as **service impersonation, secret leakage, token replay, confused deputy, cross-tenant access, stale credentials, lateral movement, and residual privileges**.
- Connect **Kubernetes `ServiceAccount`, cloud managed identity, service mesh, Java/Spring Security**, CI/CD, and secret management to the identity lifecycle.
- Design **ownership, purpose, inventory, creation, rotation, revocation, decommissioning, auditing, and reconciliation** for non-human identities.
- Apply **Joiner–Mover–Leaver**, IdP/SSO, SCIM, RBAC/ABAC, and user account governance to the service ecosystem without conflating humans with workloads.

## 1. What is service-to-service auth?

**Service-to-service authentication** is the process by which a **receiving service verifies the identity of the calling service or workload**, deciding whether it is genuinely a trusted entity within the communicating environment.

For example, an e-commerce platform has these components:

- **Order Service** creates orders and asks **Inventory Service** whether stock is available.
- **Payment Service** updates payment status in **Order Service**.
- **Reporting Job** reads data from **Data API** to compile reports.
- **CI/CD Pipeline** calls **Deployment API** to release applications.
- **Identity Provisioning Connector** calls **SaaS Administration API** to create, update, and revoke accounts.

A request like:

~~~text
Order Service --[authenticated API call]--> Inventory Service
~~~

raises at least four questions:

1. **Who sent it?** Is it genuinely Order Service running in a trusted environment?
2. **To the right recipient?** Did Order Service verify Inventory Service to avoid sending tokens/data to an imposter?
3. **What is it allowed to do?** Only read stock, or also adjust inventory quantities?
4. **Is it still valid?** Are the workload's identity, credential, policy, environment, and owner relationship still permitted to operate?

**Successful authentication does not automatically imply authorization.** A workload with a valid identity must still be denied if it calls the wrong action, wrong tenant, wrong audience, or exceeds its business purpose.

Within the **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`** module, S2S auth ties directly to **non-human identity lifecycles** running alongside human Joiner–Mover–Leaver. **IdP/SSO** primarily handles user authentication and identity federation, **OAuth 2.0/mTLS/workload federation** secures machine-to-machine exchanges, **RBAC/ABAC/PBAC** defines service permissions, and **SCIM/APIs and reconciliation** govern the actual state of permissions and accounts at target systems.

### 1.1. Wrong vs. right examples

~~~text
INSECURE:
  Inventory API exposed on internal network.
  Any IP inside the app subnet can modify stock.
  All services share one non-expiring static API key.

MORE SECURE:
  Order Service has a dedicated workload identity.
  Inventory API verifies the caller's token/certificate.
  Token targets only Inventory API with matching scope.
  Adjusting inventory requires separate policy/approval.
  Short-lived credentials, rotated and owned.
  Audit records caller, action, resource, decision, and outcome.
~~~

This is a mental model, not a single mandatory design for every platform.

## 2. How do human identity and service identity differ?

| Aspect | Human identity | Service/workload identity |
| --- | --- | --- |
| **Subject** | Employees, contractors, partners | Applications, containers, jobs, pipelines, servers, functions |
| **Provisioning source** | HRIS, contracts, identity proofing | Workload registry, deployment controller, cloud IAM, platform inventory |
| **Authentication method** | Passkey, MFA, SSO, session | mTLS certificate, OAuth client credentials, workload assertion/token |
| **Lifespan** | Tied to working relationship | Minutes to application/project lifecycle |
| **Owner** | User/manager/sponsor | Operations team, technical owner, and sometimes separate resource owner |
| **Key risks** | Account takeover, role creep after Mover/Leaver | Leaked secrets, spoofed workloads, token replay, orphaned rights |
| **Revocation flow** | Disable account, remove groups, revoke sessions | Decommission principal, revoke trust/credentials/roles, stop workload |
| **Evidence** | Login, approval, `identityId` | Principal ID, deployment/job ID, audience, artifact, request trace |
| **Change triggers** | HR Joiner/Mover/Leaver | Workload create/migrate/retire and owner Mover/Leaver |
| **Permission governance** | IGA, RBAC/ABAC, access review | IAM/PBAC, machine-identity inventory, access review, secret lifecycle |

### 2.1. One service does not necessarily equal one account

An application may run multiple instances, each holding short-lived credentials from the same **logical workload identity**. Conversely, one application may use multiple identities for distinct purposes: reading databases, publishing messages, or calling cloud APIs.

Distinguish:

- **Application/service name:** logical service name, e.g., `order-service`.
- **Workload principal ID:** identity recognized by authorization systems, e.g., workload in the production namespace.
- **Runtime instance identity:** a specific pod/VM/process holding short-lived credentials.
- **Client registration:** OAuth client recognized by the authorization server.
- **Human owner:** team or individual accountable for lifecycle and permission changes.

Never use display names or hostnames as the sole proof of identity.

### 2.2. A service account is not a shared employee account

Never log into production using a service account just because it holds high privileges. Interactive privileged access has PAM/MFA/JIT and separate human attribution; service identities must be managed for workload purposes.

## 3. Authentication, authorization, and encryption are three separate layers

| Layer | Question | Example |
| --- | --- | --- |
| **Peer authentication** | Is the connection truly to the right server/client? | TLS server verification, mTLS |
| **Caller/workload authentication** | Which principal is attached to the request? | OAuth access token or mTLS client certificate |
| **Authorization** | Can the principal execute this action on this resource? | Scope + RBAC/ABAC/tenant policy |
| **Confidentiality/integrity in transit** | Can data be eavesdropped/tampered in transit? | Properly configured TLS |
| **Credential issuance** | Who issues secrets, certs, or tokens, and on what basis? | Workload identity provider, CA, authorization server |
| **Revocation/lifecycle** | When workload/owner changes, are rights removed? | IAM revoke, certificate expiry, trust-policy update |
| **Audit/accountability** | Can we trace principal and action? | Request logs, trace ID, caller identity, authz decision |

**HTTPS/TLS only secures transport and authenticates the server when properly checked**. It does not inherently prove the caller is Order Service. Conversely, a valid Bearer token does not guarantee the caller verified server TLS properly or is allowed to read arbitrary objects.

### 3.1. Do not assume the internal network is a zone of absolute trust

A compromised pod or VM can reach many internal services. If an API relies solely on IP/subnet or an unprotected `X-Service-Name` header, an attacker can impersonate another component.

S2S authentication should exist at **appropriate trust boundaries**, even inside internal networks, especially for admin APIs, sensitive data, multi-tenant systems, and cross-account/cloud calls.

## 4. Service-to-service reference architecture

~~~mermaid
flowchart LR
    CI["CI/CD + workload registry"] --> ID["Identity issuance / attestation"]
    OWN["Service owner / IAM governance"] --> ID
    ID --> AS["Authorization server / Identity provider"]
    ID --> CA["Certificate authority / SPIFFE control plane"]
    A["Service A: caller"] --> TOKEN["Short-lived token / certificate"]
    AS --> TOKEN
    CA --> TOKEN
    TOKEN --> A
    A -->|"TLS, identity proof, API request"| PEP["Service B: API gateway / PEP"]
    PEP --> PDP["PDP: policy RBAC/ABAC/PBAC"]
    PIP["Identity, tenant, resource, approvals"] --> PDP
    PDP --> PEP
    PEP --> DATA["Protected resource/action"]
    PEP --> LOG["Audit, metrics, trace"]
    ID --> LOG
    LOG --> REC["Reconciliation & lifecycle"]
~~~

This diagram illustrates **logical roles**, not a requirement that every service use OAuth and mTLS simultaneously. A platform may use **mTLS-only**, **OAuth-only over TLS**, **workload federation**, or a combination.

### 4.1. Key authoritative sources

- **Workload inventory/registry:** whether the workload is real, who owns it, its purpose, and which environment it runs in.
- **Identity issuer/trust anchor:** who receives certificates/tokens and based on what evidence.
- **Resource owner:** which scopes/actions API/data owners permit.
- **Policy source:** who defines RBAC/ABAC and which version is active.
- **Runtime verifier/PEP:** where requests are checked and actions blocked.
- **Observed target permissions:** roles/ACLs/trust actually present in APIs/cloud/SaaS.

### 4.2. "Having a credential" does not mean "deployed properly"

A client holding an OAuth secret can still use it from an external machine if the secret leaks, unless sender constraints, environment/trust policies, and monitoring prevent it. Credential issuance must bind to **valid workloads**, not just whoever submitted a ticket for a secret.

## 5. Lifecycle of an S2S call

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Service A
    participant W as Workload identity provider
    participant AS as Authorization server
    participant B as Service B / PEP
    participant P as Policy/PIP
    participant AUD as Audit

    A->>W: Prove workload context
    W-->>A: Workload credential/assertion
    A->>AS: Request access token for Service B
    AS->>AS: Verify client/workload and granted scope
    AS-->>A: Short-lived access token
    A->>B: TLS + bearer/PoP token + resource request
    B->>B: Verify TLS/token issuer/audience/expiry/key
    B->>P: Evaluate caller, action, resource, tenant
    P-->>B: PERMIT / DENY + obligations
    B->>AUD: Identity + decision + outcome
    alt PERMIT and obligations satisfied
        B-->>A: Protected API result
    else DENY / invalid credential
        B-->>A: Reject per API contract
    end
~~~

This illustrates **token-based authentication**. In an mTLS-only model, fetching an OAuth token may be omitted; in a token-exchange model, an exchange step occurs.

### 5.1. Who is the caller in logs?

Log the **authenticated workload principal** (verified from token/certificate), not just `User-Agent`, `X-Service-Name`, or a caller-asserted header. If human delegation is involved, include the **on-behalf-of subject** with separate constraints.

## 6. OAuth 2.0 client credentials grant

**Client credentials** is an OAuth 2.0 mechanism allowing an authenticated client to request an **access token representing the client's own permissions** when accessing an API, typically fitting **machine-to-machine / daemon / batch jobs** requiring no interactive user.

### 6.1. Illustrative flow

~~~text
Service A -> Authorization Server:
  POST /oauth2/token
  grant_type=client_credentials
  scope=inventory.read

  The client must authenticate using a server-supported mechanism
  such as private_key_jwt, mTLS client auth, or client secret.

Authorization Server -> Service A:
  access_token = opaque-or-JWT
  token_type = Bearer
  expires_in = 300

Service A -> Inventory API:
  Authorization: Bearer <access_token>

Inventory API:
  Verify token, issuer, audience, expiry, scope
  Evaluate resource/action/tenant policy
~~~

This is a descriptive request, not copy-paste instructions for a specific authorization server. Scope, audience parameters, client-authentication mechanisms, and response fields depend on the profile/provider.

### 6.2. Core security points

- Each client has a **stable client identity** with owner, purpose, and environment.
- Clients receive **exact required scopes**, never the entire API.
- Tokens are **short-lived, audience-bound**, and stored in protected memory when possible.
- Token endpoints protect **client authentication** and enforce rate limiting.
- Receiving APIs independently verify **issuer, audience, signature/active status, expiry, scopes/roles**.
- Never put client secrets/tokens in logs, URLs, telemetry, or container images.
- Token caches must respect expiry and never share tokens across tenants/audiences.
- When the workload retires, revoke clients/trust/grants and handle live credentials.

### 6.3. Client credentials are not employee OIDC logins

**OpenID Connect (OIDC)** adds a user authentication layer with ID tokens. In S2S client credentials, the key artifact is normally an **OAuth access token** for calling a resource server. **Never substitute an ID token for an access token**, and never treat a workload's `sub` like an SSO-authenticated human user.

### 6.4. Avoid embedding client secrets in applications

Static client secrets remain supported on some platforms. Yet wherever **private_key_jwt, workload identity federation, mTLS, or managed identity** fits, distributing static secrets can be reduced.

The choice depends on the threat model and vendor capabilities; no single method is universally optimal across every system.

## 7. OAuth access tokens: JWT, opaque, and introspection

An access token can be a signed **JWT** or an **opaque string** requiring status lookup via the authorization server/introspection. Never assume a token is a JWT merely because it contains three dot-separated parts in all cases.

### 7.1. Illustrative JWT access token

~~~json
{
  "iss": "https://identity.example.invalid/",
  "sub": "workload:orders-prod",
  "aud": "https://inventory.example.invalid",
  "iat": 1795380000,
  "nbf": 1795380000,
  "exp": 1795380300,
  "scope": "inventory.read",
  "client_id": "orders-service-prod",
  "tenant": "tenant-a",
  "jti": "token-instance-illustrative"
}
~~~

This JSON only illustrates **claims**, not a signed JWT, and timestamps are sample values. Claim names and semantics depend on the token profile/provider. **Never trust claims just because a client sends JSON with standard-looking keys.**

### 7.2. API-side token checks

| Check | Why it is required |
| --- | --- |
| **Token integrity/signature** | Prevent forged or tampered tokens |
| **Trusted issuer (`iss`)** | Accept tokens only from configured issuers |
| **Expected audience (`aud`)** | Block tokens minted for other APIs from being reused |
| **Expiry/validity (`exp`, `nbf`)** | Reject expired or not-yet-valid tokens |
| **Algorithm/key policy** | Reject weak algorithms, `none`, or untrusted header-specified keys |
| **Client/principal identity** | Tie the token to an authorized workload ID |
| **Authorized scope/action** | Token rights must suffice without replacing resource policies |
| **Tenant/environment** | Block cross-tenant or staging-to-production tokens |
| **Sender constraint, if present** | Bind tokens to matching keys/certificates |
| **Revocation/freshness** | Handle revoked tokens / stale credentials per risk |
| **Authorization policy** | Verify action, resource owner, classification, SoD, and approvals |

**A valid signature only proves the token was signed by a trusted key and left untampered.** It **does not prove the caller holds permission** for any arbitrary operation.

### 7.3. JWKS and key rotation

For asymmetrically signed JWTs, APIs typically fetch public keys from the **configured issuer's JWKS**. Ensure you:

- Never fetch JWKS from URLs supplied via untrusted requests/`jku`.
- Restrict allowed algorithms and key types.
- Cache keys with TTL/refresh strategies and network bounds.
- Support controlled key-rotation overlap.
- Follow runbooks on key compromise (never cache indefinitely).
- Never fall back to `PERMIT` across services when keys cannot be verified.

### 7.4. Opaque tokens and introspection

With opaque tokens, the resource server can call a trusted introspection endpoint to check **active status, audience, scope, subject, and metadata**. This supports centralized status checks while increasing dependency on authorization server availability/latency.

There is no absolute default choice between JWT and opaque tokens: weigh **availability, revocation, caching, privacy, latency, and privilege sensitivity**.

## 8. Token exchange and on-behalf-of

An A → B → C call chain can occur **on behalf of a user** or **on behalf of another workload**. If B forwards A's/the customer's token verbatim to C, it can cause **token replay, audience mismatch, or confused deputy**.

### 8.1. Distinguishing contexts

- **App-only:** B calls C with B's own permissions, carrying no user identity.
- **Delegated/on-behalf-of:** B is allowed to call C because a user delegated permission per policy.
- **Service chaining:** A calls B, B calls C; B must prove authority to C.
- **Impersonation:** one system is permitted to act as another subject under special mechanisms; must be tightly controlled.

**OAuth 2.0 Token Exchange (RFC 8693)** is one mechanism usable for exchanging tokens to appropriate audiences/subjects/actors, though provider support and delegation constraints depend on implementation.

### 8.2. Illustrative pattern

~~~text
User -> API A:
  User token aud = API-A

API A -> Authorization Server:
  Token exchange, resource/audience = API-B,
  subject/actor context per policy

Authorization Server -> API A:
  Downstream token aud = API-B, minimal scope

API A -> API B:
  Downstream token

API B:
  Verify token and delegation chain/policy
~~~

**API B should not accept tokens meant for API A**, even when issuer and signature are valid. Nor does a valid token exchange expand the user's/actor's permissions beyond policy.

### 8.3. Confused deputy

**Confused deputy** occurs when a highly privileged service is exploited by a low-privilege caller to execute an unauthorized action.

For example, A holds permission to read any file from an object store, whereas the user may only view `tenant-a` files. If A skips tenant/resource authorization and uses its service privilege to read `tenant-b` objects, A's S2S authentication to the object store **may succeed completely while the system suffers an authorization flaw**.

Bind **actor, target resource, audience, tenant, action, and delegation context**, rather than relying solely on strong service credentials.

## 9. mTLS – mutual authentication with certificates

**Mutual TLS (mTLS)** is a TLS variant where the **client also presents a certificate** for the server to verify (in addition to the server certificate). Properly configured, both sides authenticate **peer identity** at the connection layer.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Service A
    participant B as Service B
    A->>B: TLS ClientHello
    B-->>A: Server certificate + client certificate request
    A->>A: Verify server certificate, name and trust
    A->>B: Client certificate + proof of private key possession
    B->>B: Verify client certificate, trust, name/identity and policy
    Note over A,B: Mutually authenticated TLS channel established
    A->>B: Application request
    B->>B: Map peer identity -> API authorization
    B-->>A: Response / DENY
~~~

This diagram simplifies the TLS handshake and can vary by TLS version/library. **mTLS does not grant application permissions**. The receiver still must map SAN/identity to a workload principal and check actions/resources.

### 9.1. Protecting certificate identities

Verify:

- Certificate chain leads to an allowed CA/trust bundle.
- Validity window, certificate policy, and suitable key usage/EKU.
- Expected server name or peer identity verified accurately.
- Allowed SAN URI/DNS or namespace identity; never trust every certificate signed by a CA without checking identity.
- Private keys are protected and not shared across non-equivalent workloads.
- Rotation/revocation or short-lived cert workflows are tested.
- Proxies/sidecars do not permit plaintext bypass connections.

### 9.2. Why not check only "certificate signed by our CA"?

An internal CA can issue certificates for many workloads. If Inventory API accepts **any certificate** signed by that CA without checking caller ID, a low-privilege workload can access it as a trusted service.

**Trust anchors** prove credential origin, whereas **authorization policies** must check whether the identity is permitted on the specific resource.

### 9.3. TLS termination and proxy headers

If mTLS terminates at an ingress/sidecar, the backend may not see the client certificate directly. In that architecture:

- Trust forwarded identities only from **verified proxies over protected channels**.
- Prevent external clients from sending `X-Client-Cert` or `X-Authenticated-Workload` and having the backend trust them.
- Restrict backends to accept traffic only from trusted proxies or equivalent authentication.
- Audit both **peer identity at the proxy** and **workload identity passed to the PEP**.
- Test for direct backend bypasses skipping the proxy.

## 10. SPIFFE and SPIRE for workload identity

**SPIFFE** provides an infrastructure-agnostic workload identity model, typically using URI-formatted **SPIFFE IDs** to represent identities within a trust domain. **SPIRE** is an implementation that attests nodes/workloads and issues identities/credentials under this model.

Illustrative examples:

~~~text
spiffe://example.internal/ns/orders/sa/order-api
spiffe://example.internal/ns/inventory/sa/inventory-api
~~~

These are **illustrative SPIFFE IDs** only. Actual path formats depend on registration/configuration; never assume every SPIFFE ID must follow `/ns/.../sa/...`.

### 10.1. Conceptual components

- **Trust domain:** trust boundary governing identity issuance.
- **Workload attestation:** proving a workload/runtime qualifies for an identity.
- **SVID:** credential carrying a SPIFFE identity; may be **X.509-SVID** or **JWT-SVID** per use case.
- **Workload API:** interface delivering short-lived credentials to authorized workloads.
- **Trust bundle:** keys/certificates for verifying peer identities.
- **Registration/selectors:** mapping environment attributes to workload IDs.

### 10.2. Benefits and limitations

- Eliminates configuring separate passwords per service.
- Supports consistent identity across pods/containers/VMs by design.
- Short-lived credentials and automated rotation reduce long-term exposure.
- mTLS paired with SPIFFE IDs gives clear identities in service meshes.

However:

- **Workload attestation** can be abused if selectors or runtime boundaries are flawed.
- A compromised CA/trust bundle has severe impact.
- Properly issued credentials do not mean API policies are right.
- Cross-domain trust requires explicit federation configuration; never trust all trust domains by default.
- Node compromise, privilege escalation, certificate/token renewal, and service retirement still require handling.

**SPIFFE/SPIRE does not replace IGA, owner approval, authorization, or auditing.**

## 11. Kubernetes ServiceAccount and workload identity

Kubernetes provides **`ServiceAccount`** as an in-cluster identity. Pods can receive **projected service account tokens** with audience/lifetime per supported mechanisms; Kubernetes API access is governed by RBAC, whereas calling external systems depends on federation and target IAM.

### 11.1. Distinct layers

~~~text
Kubernetes ServiceAccount:
  namespace = payments
  name = settlement-worker

Kubernetes RBAC:
  what is allowed against the Kubernetes API?

External cloud/API federation:
  issuer + service account subject + audience
  -> mapped external workload principal
  -> target IAM roles/scopes
~~~

**Holding a Kubernetes ServiceAccount does not mean permission to access cloud storage, databases, or external services.**

### 11.2. Things to protect

- Separate `ServiceAccount`s per workload/namespace as needed; avoid sharing `default` across components with differing risks.
- Restrict RBAC permissions, especially sensitive verbs and access to `secrets`.
- Do not auto-mount service account tokens in pods that **do not need** Kubernetes API calls or external federation; evaluate `automountServiceAccountToken`.
- Restrict who can create pods, select `serviceAccountName`, or read mounted tokens.
- Cloud IAM connections must bind issuer, subject, audience, namespace/service account, and environment.
- Avoid granting overly broad cloud roles to an entire namespace without considering workload attestation.
- Check lifecycle when pods/`ServiceAccount`s are deleted: **are external IAM roles/trusts revoked?**

### 11.3. When an attacker compromises a pod

If a pod is compromised, an attacker can use **the credentials granted to that pod**, even if short-lived. Therefore:

- Workload identity enables attribution, **it does not stop malware from exercising valid permissions during their lifetime**.
- Apply least privilege, image/runtime hardening, network policies, egress controls, resource authorization, and monitoring.
- Short-lived tokens shorten future exploitation windows without blocking immediate abuse on their own.
- Revocation must account for already-issued external access tokens, caches, and token exchanges.

## 12. Cloud managed identity and workload identity federation

Clouds commonly offer **managed identity, instance/service roles, or workload identity federation** so workloads receive tokens via environment attestation instead of storing long-lived credentials in code.

### 12.1. Principle

~~~text
Runtime attested by cloud/platform
  -> Requests token for specific audience/resource
  -> Platform/authorization server issues short-lived token
  -> Workload calls API with that token
  -> API checks identity and IAM policy
~~~

Exact mechanisms vary across providers; follow platform documentation for issuer, audience, subject/trust conditions, token lifetimes, and role assignments.

### 12.2. Do not turn metadata endpoints into uncontrolled credential paths

Some cloud runtimes issue tokens via a metadata endpoint/agent. If an app is vulnerable to **SSRF**, suffers process compromise, or shares an environment with privileged components, attackers can steal or misuse credentials.

Required controls:

- Platform-supported metadata endpoint protections.
- Process/container hardening and access controls on metadata calls.
- Least privilege on roles/workloads.
- Trust segmentation across tenants and environments.
- Monitoring for anomalous API behavior.
- Never mint tokens for unnecessary audiences.

### 12.3. Federation does not mean trusting an entire CI/CD provider

A trust policy checking only the issuer while accepting every repository/branch/job from that provider can expose broad cloud privileges to the wrong workloads. Bind **verified subject/claims, repository/project, environment, branch/ref, or deployment context** depending on provider support and risk.

When a pipeline changes owners, a repo moves orgs, or a project decommissions, IAM must review **federated trusts and role assignments**, not merely delete a CI/CD secret.

## 13. Service mesh and sidecar identity

A **service mesh** can manage mTLS, issue workload certificates, enforce traffic policies, and capture telemetry across service instances. This standardizes transport security, yet has clear boundaries.

### 13.1. Frequently overlooked boundaries

- Sidecars handle mTLS, yet backend apps may leave endpoints open to connections bypassing the sidecar.
- Mesh policies allow service A to call B, yet **do not know which tenant's record A is reading**.
- Egress traffic to external SaaS may fall outside mesh mTLS coverage.
- Admin paths, cronjobs, WebSockets, or async messages may require separate checks.
- The mesh certificate-issuance plane can become a critical trust component.
- "Strict mTLS" inside a namespace does not prove backends enforce **business authorization**.

### 13.2. Defense in depth

A helpful layered model:

1. **Mesh/network layer:** peer workload authentication, encryption, network boundaries.
2. **Gateway/API layer:** token/audience checks, rate limits, policies, and tenant routing.
3. **Application/business PEP:** action/resource/owner checks and domain-specific constraints.
4. **Data layer:** row-level/tenant isolation and appropriate database permissions.
5. **Audit/reconciliation:** reconciling identities, policies, and actual access.

Do not duplicate identical logic everywhere if it introduces bugs, yet keep clear **which layer prevents bypasses**.

## 14. Static secrets, client certificates, and short-lived tokens

| Mechanism | Advantages | Risks and conditions |
| --- | --- | --- |
| **Static API key** | Simple legacy integration | Easily copied, poor attribution, often lacks audience/expiry |
| **OAuth client secret** | Widely supported by IdPs | Requires secret store, rotation, leak prevention in logs/code |
| **Private-key JWT client auth** | Avoids sending shared secrets on every token call | Protect private key, replay controls, key registration/rotation |
| **mTLS certificate** | Strong peer auth when chain/identity are verified | PKI, renewal, trust policy, and proxy handling |
| **Short-lived JWT access token** | Fast offline validation, clear scope/audience per profile | Replay until expiry, key/JWKS caching, harder revocation |
| **Opaque token + introspection** | Centralized active-status checks | Depends on introspection availability/latency |
| **Managed/workload identity** | Reduces static secrets in apps | Depends on runtime attestation, cloud/platform trust, role mapping |
| **SPIFFE X.509-SVID** | Workload identity and mTLS per trust domain | Must manage CA, attestation, workload API, and authorization |

Systems can combine them—for instance, **mTLS client authentication at the token endpoint** issuing **sender-constrained access tokens** for API calls.

### 14.1. Do not create a universal ranking

You cannot declare "mTLS is always better than OAuth" or vice versa across all APIs. mTLS identifies peers at the connection layer; OAuth tokens convey audience/scopes/delegation at the API layer. Design around **threat model, ecosystem, proxy hops, rotation capability, authorization granularity, and operational complexity**.

## 15. Bearer tokens and proof-of-possession

**Bearer tokens** share a key property: **whoever holds the token can use it** within whatever scope the resource server accepts, unless extra constraints apply.

An access token leaked via logs/traces or a compromised host can be replayed before expiration.

### 15.1. Sender-constrained tokens

Some systems support **token binding/sender constraints**, such as:

- **OAuth mTLS certificate-bound access tokens:** resource server verifies the token binds to the matching client certificate.
- **DPoP (Demonstrating Proof-of-Possession):** client proves possession of the token-bound key via an HTTP-request proof; must verify method, URL, time/`jti`/replay controls, and profile constraints.

Exact support depends on provider, client, and API. Never invent custom binding claims and treat them as standards.

### 15.2. Sender constraints still have limits

If an attacker compromises **both the workload process and the private key**, they can use the token right inside that environment. Sender constraints mitigate certain **off-host token exfiltration/replay** scenarios; they do not replace runtime hardening and least privilege.

## 16. Authorization: what is the service permitted to do?

An authenticated service should hold **scoped permissions**, never wildcards simply because it is an internal component.

### 16.1. RBAC/ABAC/PBAC policy pattern

~~~text
PERMIT inventory.stock.read WHEN
    caller.workloadId == "orders-prod"
    AND caller.environment == "production"
    AND caller.token.audience == "inventory-api"
    AND caller.hasScope("inventory.read")
    AND caller.tenantId == resource.tenantId
    AND NOT caller.securityBlocked
    AND resource.lifecycleStatus == "ACTIVE"
ELSE DENY
~~~

Illustrative pseudocode. Attributes like `workloadId`, environment, scope, and tenant must originate from **verified credential/trust sources or trusted contexts**, never untrusted headers/bodies.

### 16.2. Separate roles for read and write

| Principal | Allowed permissions | Should NOT have |
| --- | --- | --- |
| `orders-prod` | `inventory.read` on assigned tenant | `inventory.admin` or unauthorized stock edits |
| `settlement-prod` | `payment.status.write` on valid orders | System-wide customer data export |
| `reporting-batch` | `aggregate.read` within reporting window | `user.role.grant` |
| `deploy-pipeline` | `deployment.create` in approved environment | Org-wide `secret.admin` |
| `identity-provisioner` | `user.create/update/disable` on in-scope apps | Self-grant superadmin or delete audit logs |

### 16.3. Tenant isolation

A workload holding a token for `tenant-a` **must not simply request `tenant=b` in a URL and access `tenant-b` data**. The backend PEP must resolve allowed tenants from trusted policy/ownership and inspect the actual resource.

**A client credentials token with a broad API scope does not determine per-tenant entitlements.**

### 16.4. Service owner is not automatically resource owner

The team operating Order Service controls Order deployments, yet cannot grant themselves API export rights over all Finance data. **Resource owner approval** and corresponding authorization governance are required.

## 17. Non-HTTP S2S scenarios

Service-to-service auth also appears in **message queues, event streaming, database connections, gRPC, file transfers, and batch protocols**.

### 17.1. Message brokers

~~~text
Publisher -> Broker -> Topic -> Consumer
~~~

Distinguish:

- **Producer authentication:** who may publish to the topic?
- **Producer authorization:** which events and tenants may it publish?
- **Consumer authentication:** which consumer group/workload may subscribe?
- **Consumer authorization:** which topics/partitions/scopes may it read?
- **Message authenticity:** does the consumer trust the event source through the broker?
- **Replay/idempotency:** can old events trigger new privileged actions?
- **Dead-letter/retry:** authorization decisions must check current state if events affect permissions.

A broker authenticating a producer connection does not guarantee **event payloads avoid spoofing users** or prevent consumer misuse.

### 17.2. gRPC

gRPC commonly uses TLS/mTLS and metadata for tokens or identities. If proxies forward identities to backends, protect metadata just like HTTP headers.

### 17.3. Databases

A service may connect to databases using **managed identity, certificates, or database accounts**. Beyond authentication, database roles/row-level policies must constrain tables, schemas, tenants, and operations; never grant DBA rights to ordinary applications.

### 17.4. Batch and file transfers

Automated SFTP or ETL pipelines also have service identities, key lifecycles, source/destination authorization, logging, owners, and expirations. Never assume lacking a REST API removes the need for S2S authentication.

## 18. Java/Spring Security example: protecting a resource server

In Java, an API using **Spring Security OAuth 2.0 Resource Server** can validate access tokens from a trusted authorization server. The snippets below show a **design skeleton**, not a complete standalone application.

### 18.1. Authenticating tokens before business logic

~~~java
// Modern Spring Security-style example.
// Requires compatible issuer/JWK config, validators, and dependencies.
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class InventoryApiSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(requests -> requests
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(resource -> resource
                .jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
~~~

This example requires an authenticated identity, **which is not yet enough to enforce exact audience, scopes, tenant, and resource permissions**. Configure appropriate `JwtDecoder`/validators; never treat `.authenticated()` as "permitted for every API."

### 18.2. Validating issuer and audience explicitly

~~~java
// Additional imports/beans depend on Spring Security version.
@Bean
JwtDecoder jwtDecoder(
        @Value("${security.trusted-issuer}") String issuer,
        @Value("${security.inventory-audience}") String audience) {

    NimbusJwtDecoder decoder = JwtDecoders.fromIssuerLocation(issuer);

    OAuth2TokenValidator<Jwt> defaultChecks =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audienceCheck = jwt ->
        jwt.getAudience().contains(audience)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Unexpected access token audience",
                    null
                )
            );

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            defaultChecks,
            audienceCheck
        )
    );
    return decoder;
}
~~~

This code demonstrates **issuer, signature/key, lifetime, and audience** checks; verify library versions and **actual JWT access-token profiles**. For opaque tokens, use appropriate introspection instead of a JWT decoder.

### 18.3. Authorizing by service, action, and tenant

~~~java
@Service
class InventoryQueryService {

    @PreAuthorize(
        "@servicePolicy.canReadInventory(authentication, #tenantId)"
    )
    public InventoryReport readStock(String tenantId, String sku) {
        // Data query must bind to the exact permitted tenant.
        return inventoryRepository.findReport(tenantId, sku);
    }
}
~~~

The `servicePolicy` bean and data types are illustrative only. Checking `tenantId` from the request is insufficient; **compare against allowed tenants derived from verified identity and policy**, and scope database queries accordingly.

### 18.4. Common mistakes in Java resource servers

- Checking only JWT signature and allowing all actions.
- Accepting tokens from the right issuer whose **audience belongs to another API**.
- Failing to constrain scopes or mapping a `scope` to an overly broad admin role.
- Trusting `X-Caller-Service` instead of the authenticated principal.
- Checking routes only at the HTTP layer while background jobs invoke business methods directly.
- Letting method security get bypassed via self-invocation or alternate call paths.
- Sharing secrets between test and prod.
- Logging raw bearer tokens to debug.
- Checking only user claims in delegated calls while ignoring the **workload actor**.

**APIs need PEPs across all sensitive execution paths**, not only standard HTTP controllers.

## 19. Java/Spring: properly requesting outbound tokens

When a Java service calls another API, use **Spring Security OAuth2 Client**, credential providers, or platform workload identity SDKs.

### 19.1. Conceptual flow

~~~text
Standard outbound request:
  1. Identify target API and required scope.
  2. Client resolver picks the right client registration/workload identity.
  3. Fetch token from trusted source for exact audience/resource.
  4. Verify token is unexpired; cache safely if supported.
  5. Call HTTPS API with verified server identity.
  6. Keep tokens out of URLs, logs, and exceptions.
  7. Handle 401/403, timeouts, and retries per policy.
~~~

### 19.2. Java client pseudocode

~~~java
// PSEUDOCODE: CredentialProvider/AuthorizedToken are illustrative abstractions.
class InventoryClient {
    private final CredentialProvider credentials;
    private final HttpClient client;

    InventoryResponse fetchStock(String tenantId, String sku) {
        AuthorizedToken token = credentials.forAudienceAndScope(
            "inventory-api",
            "inventory.read"
        );

        URI endpoint = trustedInventoryUri(tenantId, sku);

        return client.get(endpoint)
            .bearerAuth(token.value())
            .withTlsServerVerification()
            .executeAndDecode(InventoryResponse.class);
    }
}
~~~

Methods like `.bearerAuth()` or `.withTlsServerVerification()` are **pseudocode**, not a specific Java HTTP client. Production code needs frameworks/SDKs properly supporting token acquisition and TLS.

### 19.3. Key outbound rules

- Select tokens for the **exact target API**; never reuse one global token across downstreams.
- Never forward Authorization headers across redirects to non-allowlisted hosts.
- Protect tokens from accidental logging, URLs/queries, metrics, and memory dumps where feasible.
- Retry side-effecting requests only when **idempotency** is designed.
- If a client credential/token is revoked, **never fall back** to a broader shared service account.
- Attach `traceId`/`requestId`, yet never treat `traceId` as identity proof.
- Validate TLS hostname/certificates; never disable certificate validation to fix connection errors.

## 20. Identity issuance, secret stores, and certificate lifecycles

S2S credentials must be issued **to the right workload from an authoritative source**, with explicit creation, distribution, rotation, and revocation controls.

### 20.1. Credential lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ATTESTING: Verify workload and owner
    ATTESTING --> DENIED: Policy/attestation fail
    ATTESTING --> ISSUED: Valid workload and scope
    ISSUED --> ACTIVE: Loaded by expected runtime
    ACTIVE --> RENEWING: Before expiration
    RENEWING --> ACTIVE: New credential validated
    ACTIVE --> REVOKED: Compromise/decommission
    ACTIVE --> EXPIRED: Time limit reached
    EXPIRED --> [*]
    REVOKED --> [*]
    DENIED --> [*]
~~~

States are a logical model, not a standard across all certificate authorities or token issuers.

### 20.2. Credential issuance and distribution

- Identify workloads from trusted **platform attestation, cloud identity, or client registrations**.
- Never treat a service name in request JSON as proof of a real workload.
- Restrict who can create client secrets, sign assertions, or register certificates/roles.
- Keep private keys/secrets in KMS, vaults, keystores, or suitable platform mechanisms.
- Never embed secrets in source repositories, container images, public config files, or CI build logs.
- Separate production, staging, development, and trust domains.
- Record issuer, principal, owner, purpose, target audience, permissions, and expiry.
- Maintain reasonable **rotation overlap** to avoid outages when swapping keys/certificates.
- Monitor unused credentials, overdue rotations, or credentials issued outside approved platforms.

### 20.3. Rotation does not revoke every token

If an OAuth client secret rotates, **previously issued access tokens** may remain valid until expiry or separate revocation. Likewise, old certificates may linger in caches/trust stores until expiry or active rejection.

Govern **client secrets, private keys, certificates, trust bundles, access tokens, and sessions** as related yet distinct objects.

### 20.4. Key compromise

When a private key or client secret leaks:

1. Identify scope and which workloads use the credential.
2. Raise an alert/incident; preserve evidence.
3. Block or restrict the principal/credential per capability.
4. Rotate/reissue, update trust, audit audience and role assignments.
5. Check whether already-issued tokens remain accepted.
6. Investigate API access/privilege changes and lateral movement.
7. Restore availability under control and monitor post-incident.

Do not rush to delete evidence or swap one secret and close the incident while **residual tokens/roles** persist.

## 21. Failure modes: when issuer, verifier, or PKI fails

Production S2S systems must balance **security and availability** when credentials cannot be issued or checked.

| Incident | Risk | Handling |
| --- | --- | --- |
| **Authorization server outage** | Cannot fetch new tokens | Cache still-valid tokens per policy; bounded retry |
| **JWKS endpoint unreachable** | Cannot update verification keys | Cache trusted keys per TTL and policy; never skip verify |
| **PIP/entitlement service error** | Missing attributes for decisions | Deny/indeterminate for sensitive actions per policy |
| **Certificate renewal failure** | Expiry breaks connections | Early alerts, fix pipeline, controlled overlap |
| **Trust bundle mismatch** | Valid peers rejected or wrong trust | Safe versioned rollout/rollback |
| **Clock skew** | Tokens/certs rejected prematurely or past expiry | Sync clocks; small bounded leeway |
| **Workload identity endpoint error** | Cannot obtain runtime credentials | Fix issuer/agent; never hardcode bypasses |
| **Proxy identity headers spoofed** | Caller impersonates another workload | Accept only from trusted proxies with network/trust boundaries |
| **Token introspection timeout** | Cannot verify active status | Fail-safe by risk; never `PERMIT` unconditionally |
| **Version-skewed trust rollout** | One region still trusts revoked principal | Track convergence; block sensitive actions as needed |

### 21.1. Fail closed does not mean blindly shutting down the enterprise

For APIs handling highly sensitive data, when callers cannot be verified, actions should normally be blocked. For systems with strict operational-safety needs, organizations can design dedicated **emergency compensating controls**.

Key point: **never auto-`PERMIT`** simply because a token service or PDP is unreachable. Require runbooks, owners, and explicit risk conditions.

### 21.2. Avoid circular dependencies

If Service A needs a token to call the authorization server, yet the authorization server depends on A to mint tokens, recovery from an outage may deadlock. Analyze bootstrapping, roots of trust, and failure domains.

## 22. Service identity inventory and governance

IAM cannot manage service identity lifecycles without knowing **which principals exist and what they are used for**.

### 22.1. Recommended inventory

| Field | Example | Meaning |
| --- | --- | --- |
| **`principalId`** | `workload:orders-prod` | Unique ID within issuer/trust domain |
| **`principalType`** | `WORKLOAD` | Distinct from `HUMAN` |
| **`issuer`/`trustDomain`** | `cluster-prod` | Identity source |
| **`application`/`serviceId`** | `order-service` | Logical workload |
| **`environment`** | `production` | Partitioning |
| **`ownerTeam`** | `commerce-platform` | Accountable party |
| **`technicalOwnerIdentityId`** | `person-501` | Links owner to JML |
| **`resourceOwner`** | `inventory-platform` | Owner of target API/secret |
| **`purpose`** | `read stock before checkout` | Business justification |
| **`allowedAudience`** | `inventory-api` | Prevents token reuse |
| **`approvedScopes`** | `inventory.read` | Permissions |
| **`credentialTypes`** | `workload-federation` | Authentication mechanism |
| **`createdAt`/`lastUsedAt`** | Timestamp | Lifecycle; check unused |
| **`credentialExpiry`** | Per actual credential | Rotation alerts |
| **`decommissionAt`** | Per project | Timely revocation |
| **`riskTier`/classification** | `MEDIUM` | Control policy |
| **`approvalRefs`** | Ticket/decision | Traceability |
| **`observedPrincipals`** | Account/role at API/cloud | Reconciliation |

### 22.2. One service can hold multiple trust relationships

For example, `orders-prod` calls Inventory API, publishes to Kafka, and reads cloud secrets. It may need **three separate role/credential sets**, rather than one key holding all three when separation is feasible.

### 22.3. Human owners have JML; principals have their own lifecycle

When a technical owner resigns, the workload may still need to run. **Revoke the departing person's access, transfer ownership, and audit trust/secrets**, rather than reflexively deleting the production workload. When the application itself retires, revoke **the workload principal and dependent roles**.

## 23. Joiner: appointing service identity administrators

**Joiner** in HRIS typically signals an employee starting work. It **does not directly grant production permissions to workloads**, yet affects who can administer service principals.

### 23.1. When someone joins the platform team

1. Identity proofing and HRIS confirm `identityId`, `workerType`, and `effectiveAt`.
2. IdP/SSO provisions the employee account, MFA/passkey, and suitable roles.
3. IAM/IGA determines eligibility to administer **client registrations, KMS, vaults, and cloud trust policies**.
4. Resource owners/security approve sensitive rights and enforce SoD.
5. The employee receives permission to create or rotate workload credentials only when genuinely needed.
6. Audit logs tie service-identity changes to the **human identity**.
7. Workloads continue using **dedicated machine principals**, never the employee's user token as a long-lived credential.
8. Reconciliation confirms no user privileges or client secrets were granted prematurely outside workflow.

### 23.2. New hire creates a workload

Creating a new repo/pipeline does not automatically grant cloud admin permissions. Require **workload registration, owner, business purpose, target scopes, environment, and approval** before issuing trust/roles.

### 23.3. Preboarding is not service admin

Having an SSO account prior to `employment effectiveAt` does not grant access to read vault secrets or create clients with production privileges.

## 24. Mover: ownership and workload rights when staff change roles

**Mover** can shift technical owners, teams, projects, repositories, or deployment pipelines. Those shifts may render **trust policies and credentials** inappropriate.

### 24.1. Scenario

~~~text
Before:
  Technical owner A belongs to platform-team
  A holds rights to create client credentials / view vault
  Workload orders-prod holds role inventory.read

After Mover:
  A transfers to finance-team
  Workload owner transfers to platform-team/B
  Orders service still needs inventory.read

Requirements:
  - Revoke A's service-identity administrative rights
  - Hand off owner, approval, and rotation responsibility
  - Audit credentials previously accessed by A
  - Workload orders-prod keeps running within approved scope
~~~

### 24.2. Do not confuse owner Mover with workload permissions

The service may still need to call Inventory API. **Do not automatically revoke all service permissions just because an owner transferred**, if doing so causes an unnecessary outage. Yet never leave the former owner able to mint keys, edit trust, or elevate roles.

### 24.3. When the workload moves environments

Migrating a workload from on-premises to Kubernetes or dev cluster to prod is a **workload identity migration**, not just an HR Mover. You must:

- Provision principals/trust fitting the new environment.
- Ensure external API rights cover only the approved tenant/environment.
- Adopt short-lived credentials instead of arbitrarily copying static secrets to prod.
- Confirm any parallel rollout window does not over-expand permissions.
- Remove old trust/roles after cutover and reconciliation.
- Inspect logs, caller IDs, and credential usage in the old environment.

## 25. Leaver: revoking administrator access and residual credentials

**Leaver** of someone who managed service identities introduces risks of **known secrets, trust-policy edit rights, and stale service account owners**.

### 25.1. Items to address

- Remove the departing account from IAM admin, cloud IAM, KMS/vault, client registration managers, and CI/CD permissions.
- Identify workload credentials the departing person was allowed to view, download, copy, or mint.
- Rotate/rekey/revoke per risk without causing unplanned outages.
- Revoke permissions to edit OIDC federation trusts, SPIFFE registrations, and Kubernetes `ServiceAccount` bindings.
- Reassign owner, responders, and alert routing.
- Check personal tokens, sessions, and access keys still valid.
- Reconcile observed entitlements for both **human principals** and **workload principals**.
- Retain historical audit records of the service owner for investigation rather than purging with the account.

### 25.2. Technical service accounts do not disappear when the IdP disables a person

Example:

~~~text
18:00 HRIS: A becomes Leaver
18:01 IdP: A disabled
18:05 A can no longer log into IAM portal

HOWEVER:
  A previously copied client-secret remains valid
  workload client still holds role read.secret
  CI pipeline uses tokens issued by the service account
~~~

A's offboarding is **incomplete** if paths remain to use credentials tied to capabilities A controlled. Evaluate and revoke appropriately without disrupting valid workloads.

### 25.3. When the service principal itself retires

When the project/application ends, **decommission the workload identity**: remove OAuth clients, trust, cert issuance, cloud IAM roles, K8s `ServiceAccount` bindings, DB accounts, secrets, and network/ACLs. Never just stop the pod and let the principal linger indefinitely.

## 26. Workload Join–Change–Retire lifecycle

Alongside human JML, model a dedicated lifecycle for non-human identities:

~~~mermaid
flowchart TD
    REQ["Register workload + owner/purpose"] --> CHECK["Verify identity proof, risk and approvals"]
    CHECK --> ISSUE["Issue principal/credential"]
    ISSUE --> ACTIVE["Operate with limited scope"]
    ACTIVE --> CHANGE["Change deployment/owner/scopes"]
    CHANGE --> REVIEW["Reapprove changes and rotate trust"]
    REVIEW --> ACTIVE
    ACTIVE --> RETIRE["Project retired or workload removed"]
    RETIRE --> REVOKE["Revoke clients, tokens/trust, keys, roles"]
    REVOKE --> RECON["Readback target access / reconciliation"]
    RECON --> Q{"Any residual access?"}
    Q -->|"Yes"| EX["Exception + remediation owner"]
    Q -->|"No"| DONE["Close identity lifecycle + archive audit"]
    EX --> RECON
~~~

### 26.1. Distinguishing states

| State | Meaning |
| --- | --- |
| **REGISTERED** | Principal/workload recorded |
| **APPROVED** | Owner/policy approved scope |
| **PROVISIONED** | Issuer/target created credential/trust |
| **ACTIVE** | Workload operating within valid bounds |
| **SUSPENDED** | Temporarily barred from use |
| **ROTATING** | Controlled credential/trust transition |
| **DECOMMISSIONING** | Removing permissions and accounts |
| **REVOKED** | Source processed revocation |
| **VERIFIED_REMOVED** | Target confirmed zero effective rights in scope |
| **EXCEPTION** | Cannot verify or residual access remains |

**Sending a revoke command differs from blocking effective access.** An external SaaS app may still accept already-issued tokens or retain local roles until synced.

## 27. Delegation and service-to-service on behalf of a user

Some systems execute operations **on behalf of a user**—for instance, an employee uses a portal to view reports and Service A calls Service B to retrieve data.

### 27.1. Two subjects must be distinguished

~~~text
Human subject:
  person-1042
  from an authenticated SSO/OIDC login

Workload actor:
  portal-service-prod
  authenticated with its own identity

Action:
  report.read on resource-811

Authorization:
  is the subject permitted to read that report?
  is the workload permitted to call reporting API?
  do tenant/resource align for both?
~~~

Never check only the service's rights and skip the user's rights, nor skip workload authentication just because the user token is valid.

### 27.2. Never pass user ID via a plain header

If API B trusts `X-User-Id=person-1042` sent by Service A without a delegated token or trusted proxy contract, a compromised service can impersonate any user.

Use an **issuer/PDP-accepted delegation mechanism**, with signed/protected token audiences, scopes, or decision contexts and auditing.

### 27.3. When a user hits Mover/Leaver mid-workflow

A background job starts while the user is `ACTIVE`, yet executes after the user hits Leaver. If the job still holds rights to run sensitive operations **on the user's behalf**, policy must decide validity based on current state, approvals, and business need.

Do not assume every job must cancel when its requester leaves: business-approved system tasks can continue under a service owner. However, **personal delegated authority** must not be reused indefinitely once its basis ends.

## 28. IdP/SSO, SCIM, and service-to-service auth

### 28.1. Distinct roles

| Component | How can it participate? | What it cannot do alone |
| --- | --- | --- |
| **IdP/SSO** | Authenticates users, issues tokens, or manages clients per platform | Automatically grant machines access to all APIs on user login |
| **OAuth authorization server** | Authenticates clients, issues access tokens per grant | Enforce resource row-level rights if API skips PEP |
| **SCIM** | Provisions/deprovisions certain Users/Groups in SaaS | Issue/revoke all workload certificates/tokens everywhere |
| **Cloud/K8s identity provider** | Issues runtime workload credentials | Validate business owners/approvals without governance integration |
| **RBAC/ABAC/PBAC** | Defines permissions by principal, action/resource/context | Automatically rotate secrets when principals are revoked |
| **PAM/secrets manager** | Protects credentials and privileged workflows | Prove old tokens at targets are already invalidated |
| **Reconciliation** | Compares desired/observed/effective access | Replace runtime enforcement |

### 28.2. Do not ascribe missing capabilities to SCIM

Some platforms provide separate mechanisms for provisioning service principals; SCIM schemas/endpoints typically focus on Users/Groups. Never assume **SCIM disabling a user** revokes OAuth clients, workload identities, X.509 certificates, or cloud roles.

Inventory each connector and the target system's actual **create/update/disable/revoke/verify** capabilities.

### 28.3. Federation and SSO do not mean the same thing

Human SSO reduces repeated logins. **Workload identity federation** lets a system trust workload identity assertions from another trust domain to issue credentials per policy. Even though both use tokens/federation concepts, **provisioning flows and lifecycles** differ.

## 29. Audit: proving caller, permissions, and outcomes

A good audit event answers:

- Which workload actually called the API?
- Which issuer minted the credential/token, and for which audience?
- Which action did the request attempt on which resource and tenant?
- Was the authorization decision `PERMIT`/`DENY`/`INDETERMINATE`, and under which policy version?
- Did the actual operation commit successfully?
- Who owns the workload, and which approval authorized the grant?
- If called on behalf of a user, how do the human subject and actor relate?
- During an incident, can it be traced to a deployment/job/artifact?

### 29.1. Illustrative event example

~~~json
{
  "eventId": "s2s-req-7742",
  "traceId": "trace-20261123-77",
  "callerPrincipalId": "workload:orders-prod",
  "callerType": "WORKLOAD",
  "issuerRef": "trusted-workload-issuer",
  "clientId": "orders-service-prod",
  "audience": "inventory-api",
  "grantedScopes": ["inventory.read"],
  "tokenRef": "nonsecret-token-correlation-ref",
  "targetService": "inventory-api",
  "action": "inventory.stock.read",
  "resourceRef": "sku-412",
  "tenantRef": "tenant-a",
  "ownerTeam": "commerce-platform",
  "policyRevision": "inventory-access-v9",
  "decision": "PERMIT",
  "enforcementOutcome": "EXECUTED",
  "evaluatedAt": "2026-11-23T10:15:00+07:00"
}
~~~

This is illustrative JSON, not a standard schema. `tokenRef` must be a **non-authenticating correlation reference**, never a raw token, secret, or replayable string.

### 29.2. Decision differs from execution

~~~text
Authentication = SUCCESS
Authorization  = DENY
Business action = NOT_EXECUTED
~~~

And:

~~~text
Authentication = SUCCESS
Authorization  = PERMIT
Database write = FAILED
Business action = NOT_COMMITTED
~~~

Never collapse `authenticated=true` or `PERMIT` into **the business operation succeeded**.

### 29.3. Preventing log leakage

Never log:

- Bearer access/refresh tokens.
- Client secrets, private keys, session cookies.
- Full replayable signed assertions unless strictly required.
- Secret-store details, customer data, or PII irrelevant to investigations.

Record **`principalId`, safe token fingerprint/reference, issuer, audience, outcome, and correlation ID** where sufficient; apply retention/encryption, log-read permissions, and SoD.

## 30. Reconciliation: detecting residual service permissions

**Reconciliation** compares **desired state** from owners/policies against **observed state** in authorization servers, cloud IAM, K8s, SaaS, and API resources; for high-risk rights, check **effective access**.

### 30.1. Three state layers

~~~text
DESIRED:
  Workload orders-prod is ACTIVE, owner commerce-platform.
  Only inventory.read on tenant-a.
  Credentials/trust limited to production environment.

OBSERVED:
  OAuth client active with inventory.read + inventory.write.
  Old client secret still enabled.
  K8s ServiceAccount for retired staging deployment still exists.

EFFECTIVE:
  Can the staging credential still obtain production tokens?
  Does Inventory API allow inventory.write?
  Are old tokens accepted after revocation?
~~~

### 30.2. Drift classification

| Drift | Example | Action |
| --- | --- | --- |
| **ORPHANED_WORKLOAD** | Unowned principal still `ACTIVE` | Assign owner/triage, restrict and revoke per risk |
| **EXTRA_SCOPE** | Client holds unapproved `inventory.write` | Remove grant, check for abuse |
| **TRUST_POLICY_DRIFT** | Trust accepts any repo/provider | Narrow issuer/subject/audience |
| **CREDENTIAL_RESIDUAL** | Old secret stays valid after rotation | Revoke and inspect tokens |
| **ENVIRONMENT_CROSSOVER** | Staging principal holds prod permissions | Block trust and roles |
| **TOKEN_RESIDUAL** | Issued token works after decommission | Review TTL/introspection/session strategy |
| **OWNER_GAP** | Service owner Leaver without handoff | Transfer owner, audit custody |
| **UNEXPECTED_AUDIENCE** | Token works at unintended API | Fix verifier/policy |
| **AUTHN_BYPASS** | Endpoint trusts spoofed headers | Fix PEP/trusted proxy |
| **AUDIT_GAP** | API skips logging principal/decision | Add telemetry |
| **UNKNOWN** | Unable to read target state via API | Raise exception; never mark `MATCH` |

### 30.3. Never "fix drift" by granting more permissions

If observed roles diverge from desired due to conflicting source data, never add wildcard permissions just to "get the service working again." Verify **owner, source of truth, resource scope, and approval**, then remediate safely.

### 30.4. Block permissions before full technical cleanup

If a connector lags in revoking roles, the **resource PEP** can apply emergency blocklists/trust-policy edits or emergency denies if architecture permits. Still verify no bypass paths remain via tokens, caches, or alternate APIs.

## 31. Incident response: when a workload is compromised

### 31.1. Indicators

- Tokens/secrets appear in repositories or CI logs.
- Service B observes a caller identity invoking actions outside its purpose.
- Production tokens used from unexpected environments.
- Unusual rates of data retrieval or cloud API calls.
- Signs of token/certificate replay from two different runtimes.
- Retired services still calling APIs.
- Unapproved key rotation or trust bundle modifications.

### 31.2. Response workflow

1. Log incident, caller principal, issuer, audience, targets, and timestamps.
2. Identify owner and affected APIs/tenants.
3. **Contain:** block principal/token/certificate/trust or downgrade roles as supported.
4. Assess availability impact; use pre-approved fallbacks if needed.
5. Rotate/reissue secrets/certs/token trust; audit keys and old sessions/tokens.
6. Inspect event logs, deployment records, artifact provenance, and executed actions.
7. Check lateral movement, newly granted roles, secondary service accounts, and network changes.
8. Rebuild workload from trusted sources; fix SSRF/attestation/secret-leakage flaws.
9. Reconcile desired/observed/effective access.
10. Close the incident with evidence and action items, not merely when HTTP requests stabilize.

### 31.3. Do not attribute every action to a single developer

One workload principal is deployed by multiple people and triggered by multiple automations. Audits must distinguish **the executing service principal**, **the pipeline/run launching the workload**, **the deploy approver**, and **the accountable owner**. Never assume the latest code committer directly initiated every API call.

## 32. Case study: Order Service calling Inventory and Payment

Suppose a system has:

- **Order API** receiving user requests via OIDC SSO.
- **Inventory API** holding multi-tenant stock.
- **Payment API** handling sensitive operations.
- **Kubernetes** running services; cloud IAM using workload identity federation.
- **IGA/CI/CD** governing owners, environments, permission changes, and auditing.

### 32.1. Initial state

~~~text
orders-prod principal:
  namespace = commerce-prod
  authorized audience = inventory-api
  scope = inventory.read
  tenants = tenant-a

payments-prod principal:
  audience = payment-api
  scope = settlement.status.update
  dedicated owner/payment approval

orders-staging principal:
  environment = staging
  NO production Inventory API permission
~~~

### 32.2. Valid request

1. Order Service authenticates via workload identity.
2. Acquires an access token for Inventory API with exact audience/scopes.
3. Connects over TLS or mTLS per environment.
4. Inventory verifies token/peer identity and tenant-bound policy.
5. Inventory returns stock for the authorized tenant.
6. Audit records workload principal, resource, action, and outcome.

### 32.3. Cross-tenant attack

The `orders-prod` pod is compromised and attempts to read `tenant-b`. Even with a valid token, **Inventory's PEP must `DENY`** because `tenant-b` lies outside the workload's and/or authorized user's permissions.

**Outcomes to verify:** zero `tenant-b` data returned; audit logs authenticated caller and `DENY` reason; never report merely "token valid."

### 32.4. Token substitution

An attacker takes Order's token intended for Inventory and sends it to Payment. Payment must reject due to **audience mismatch** and missing scope, even though issuer/signature are valid.

### 32.5. Technical owner Mover

The engineer owning Order transfers teams. Order workload still needs to call Inventory, yet the departing owner must lose rights to create secrets, edit trust, or register clients. IAM transfers ownership, audits previously accessible credentials, and verifies role assignments.

### 32.6. Retiring a staging workload

The staging project closes. K8s pods are deleted, yet external OAuth clients/trust policies linger. Reconciliation spots the orphaned principal and finishes revocation. **Stopping pods is not enough to remove S2S permissions**.

### 32.7. Investigation chain

When Inventory spots anomalous requests, SOC correlates:

~~~text
authenticated workload identity
 -> client registration / trust
 -> namespace, deployment, job/run
 -> cloud API and Inventory audit
 -> tenant/resource action
 -> resource policy
 -> service owner and incident timeline
~~~

This separates legitimate traffic, token replay, and misconfiguration.

## 33. Service-to-service security test matrix

| Test case | Condition | Expected |
| --- | --- | --- |
| Valid issuer/audience/scope token | Legitimate workload, right resource | `PERMIT` if business policy also allows |
| Expired token | `exp` in the past | Reject authentication |
| Not-yet-valid token | `nbf` in the future | Reject per time policy |
| Wrong issuer token | Issuer outside allowlist | Reject |
| Wrong audience token | API-A token sent to API-B | Reject |
| Forged signature token | Signature tampered | Reject |
| JWT `alg=none` | Unsigned in a signed-only profile | Reject |
| JWKS URL from untrusted header | Caller tries pointing to own key | Do not fetch/trust |
| Read scope used for write | `inventory.read` calls update | `DENY` |
| Tenant-a reads tenant-b | Caller/subject lacks permission | `DENY` |
| Header spoofing | `X-Service-Name=admin` | Does not replace trusted identity |
| Leaked client secret | Credential used from unexpected origin | Alert, contain, rotate per policy |
| Revoked static secret | Token endpoint receives old secret | Reject client auth |
| Token issued before revoke | Still unexpired | Per revocation/TTL policy; check residual |
| mTLS cert from trusted CA but wrong workload | Caller outside allowlist | `DENY` authorization |
| Expired mTLS cert | No longer valid | Reject TLS/peer |
| Server TLS hostname mismatch | Client hits spoofed endpoint | Fail connection |
| TLS verification disabled | Client MITM'd in test | Test fails; fix config |
| Wrong trust domain | Foreign SPIFFE ID domain | Not accepted by default |
| K8s default `ServiceAccount` | Pod needing no API access | No broad rights / unneeded mounts |
| Compromised K8s pod | Runtime token abused | Least privilege, detect, contain |
| Staging principal calls prod | Environment mismatch | Reject |
| CI federation right issuer, wrong repo | Claim outside trust policy | Reject |
| Cloud metadata SSRF | App tries fetching out-of-scope token | Hardening, policy, and alerts |
| Delegated human token wrong audience | A forwards token verbatim to B | Reject |
| User Leaver while async job runs for user | Relationship no longer valid | Revalidate delegation per policy |
| Owner Leaver | Workload stays `ACTIVE`; old admin rights remain | Revoke human rights; govern workload independently |
| Workload retired | Client registration still active | Detect and revoke |
| Introspection timeout | Cannot verify token active | Fail-safe per risk |
| PDP/PIP outage | Cannot resolve tenant/role | Never auto-permit sensitive actions |
| Key rotation | Old/new public keys overlap safely | Zero outage while rejecting revoked keys |
| Bypass gateway/mesh | Direct backend call | Blocked or enforced at backend |
| Background job bypasses HTTP controller | Direct business method invocation | Policy still enforced |
| Replay message event | Old event triggers grant | Idempotency/state-version guard |
| Orphan service identity | Unowned yet holds roles | Exception, triage, and revoke |
| Resource owner did not approve write | Client asks for write scope | Do not grant / do not execute |

### 33.1. What end-to-end tests must prove

~~~text
Workload registered and approved
 -> issuer attests correct runtime
 -> credential/token minted with expected audience/scope
 -> TLS/mTLS peer verified
 -> API PEP authenticates correct workload
 -> PDP checks resource/tenant/action
 -> target allows or rejects actual operation
 -> audit correlates actor, owner, decision, outcome
 -> decommission revokes trust/credential/role
 -> readback verifies no residual effective access
~~~

Do not test only that Service A calls API B and gets HTTP 200. **Negative tests** covering audience, tenant, credentials, roles, and retirement are what prove protective boundaries.

## 34. KPIs and operational observability

| Metric | Meaning | Pitfall to avoid |
| --- | --- | --- |
| **Workload identity ownership coverage** | % of principals with verified owners | Counting hostnames as owners |
| **Static credential exposure** | Long-lived secrets or secrets in code/logs | Assuming a vault alone eliminates all risk |
| **Credential rotation/renewal success** | Keys issued/swapped on time without outages | Counting only job runs |
| **S2S authentication failure rate** | Issuer/audience/cert/`exp` errors by cause | Lumping into opaque 500 errors |
| **Unauthorized action denial rate** | Out-of-policy requests blocked | Treating every `DENY` as a system bug |
| **Wrong-audience token incidents** | Tokens sent to wrong APIs | Skipping audience validation |
| **Cross-tenant policy violations** | Wrong-tenant accesses caught | Skipping resource-level authorization |
| **Residual client/trust count** | Clients, certs, secrets lingering post-retire | Deleting only pods |
| **Privilege drift** | Observed permissions exceeding desired | Fixing errors with wildcards |
| **Orphaned principals** | Workloads lacking valid owners/purpose | Letting them persist indefinitely |
| **Revocation-to-enforcement latency** | Time until API actually blocks access | Measuring only revoke-request dispatch |
| **Token/key compromise detection** | Time to spot abnormal credential use | Missing actor/audience auditing |
| **AuthZ audit completeness** | Records principal, resource, decision, outcome | Logging raw bearer tokens |
| **Federation trust policy coverage** | Trust pinned to exact issuer/subject/environment | Trusting an entire CI provider |
| **API PEP coverage** | Sensitive endpoints/jobs enforce permissions | Protecting only HTTP ingress |

Segment KPIs by **production, data classification, tenant, owner, and risk tier**, rather than hiding sensitive principals behind one aggregate number.

## 35. Service-to-service auth implementation checklist

| Verification question | Expected evidence |
| --- | --- |
| Does the workload have a stable ID separate from users? | Principal registry, issuer/`sub` |
| Have owner/purpose/environment been verified? | Inventory and approval refs |
| Does every API document its trust boundary? | Architecture, threat model |
| Does the client authenticate to the right token endpoint/issuer? | Client credential settings |
| Does the API verify signature/token active status and issuer? | JWT/introspection tests |
| Does the API verify `aud` specific to that API? | Audience validation |
| Are scope/action/resource and tenant checked? | RBAC/ABAC/PBAC tests |
| Are ID tokens blocked from acting as access tokens? | Negative tests |
| Is server TLS hostname/CA verified? | TLS configs and tests |
| If using mTLS, are SAN/trust domain checked? | Certificate policy |
| Are sidecar/proxy identity headers protected? | Network isolation, backend auth |
| Is JWKS fetched from trusted issuers and cached safely? | Key rotation tests |
| Are issuer/PDP/PIP outages handled fail-safe? | Fault tests and runbooks |
| Are short-lived tokens/certs used where appropriate? | Expiry, renewal configs |
| Does rotation/revocation avoid residual credentials? | Lifecycle evidence |
| Are static secrets kept out of code/logs? | Secrets management review |
| Does CI/CD federation bind repo/environment? | Trust policy tests |
| Does K8s `ServiceAccount` hold minimal scope? | RBAC and pod token mount audit |
| Are managed identities protected from shared-runtime overprivilege? | Cloud IAM review |
| Are cross-tenant and staging→prod paths blocked? | Negative authorization tests |
| Is confused deputy prevented in delegated calls? | Token exchange/actor tests |
| Are client tokens kept off untrusted redirects? | HTTP client tests |
| Do async events have trusted producers and replay controls? | Broker ACLs, idempotency |
| Do database/service accounts hold narrow roles? | DB grants, readback |
| Is there a workflow for owner Mover/Leaver? | Human JML + custody review |
| Is there a workflow for workload migration/decommissioning? | Principal/role revoke workflow |
| Are service principals outside SCIM governed? | Inventory and native connectors |
| Are caller, action, resource, decision, outcome audited? | Logs/traces with privacy controls |
| Are orphaned workload principals detected? | Reconciliation dashboard |
| Is effective access measured post-revoke/rotation? | End-to-end verification |
| Is there an incident runbook for compromised tokens/keys? | Tested response playbook |
| Are PEP-bypassing endpoints/background jobs tested? | Coverage tests |

## 36. Common misconceptions

1. **"Inside the internal network, services don't need authentication."** Compromised workloads can still move laterally.
2. **"HTTPS proves which service is calling."** Standard TLS authenticates the server; callers need their own proof.
3. **"A validly signed JWT makes any permission valid."** Audience, scope, tenant, and resource authorization still apply.
4. **"A trusted token issuer is enough."** Tokens issued for another API must not be accepted.
5. **"OAuth client credentials means authenticating a user."** It normally represents client/workload permissions.
6. **"OIDC ID tokens can call any API."** Resource servers need the right access token/profile.
7. **"One shared client secret across all microservices is easier to govern."** Destroys isolation and expands blast radius.
8. **"An mTLS certificate from a trusted CA permits all API actions."** Peer identity and application policies must still be checked.
9. **"SPIFFE/SPIRE replaces RBAC/ABAC."** They supply identities/credentials, not business authorization decisions.
10. **"Service mesh strict mTLS protects every route."** Backends, egress, and side channels still need checks.
11. **"A Kubernetes ServiceAccount automatically holds cloud permissions."** External rights require separate federation/target IAM.
12. **"Cloud managed identity means zero credential risk."** Compromised pods/processes can still abuse granted rights.
13. **"Short-lived tokens can never be replayed."** Bearer tokens remain usable until expiry.
14. **"Sender-constrained tokens block attackers who steal the private key too."** They do not fully protect once both key and process are compromised.
15. **"SCIM disabling a user removes all service principals."** Workload identities have independent lifecycles.
16. **"When someone hits Leaver, workloads they created must be deleted immediately."** Revoke the departing person's rights and hand off valid services.
17. **"Rotating a client secret instantly invalidates all access tokens."** Depends on token validation/revocation mechanics.
18. **"Deleting the worker pod deletes the OAuth client."** Trust, roles, and secrets can still persist.
19. **"Forwarding an `X-User-Id` header counts as on-behalf-of delegation."** Requires delegated identity/trusted context.
20. **"AuthN success means business execution succeeded."** Authorization and business operations are independent steps.
21. **"High-privilege Service A can do anything for a user."** Confused deputy must be stopped at the PEP.
22. **"No human logs in, so workloads don't need auditing."** Owners, principals, pipelines, and API actions still require trails.
23. **"Requests from the same IP come from the same service."** IP addresses are not stable identities.
24. **"If the PIP is unreachable, just PERMIT for availability."** Fail-safe behavior per risk is required.
25. **"Granting permissions via IGA is enough; no readback needed."** Reconciliation must verify observed and effective access.

## 37. Self-assessment questions

1. How does S2S authentication differ from user SSO and resource authorization?
2. How do workload principal ID, service name, runtime instance, and owner team differ?
3. Why does an HTTPS connection not automatically authenticate the caller?
4. When is the OAuth 2.0 client credentials grant typically used?
5. How do access tokens differ from OIDC ID tokens in purpose?
6. Which elements of a JWT access token must an API verify before processing?
7. Why is checking issuer alone without audience dangerous?
8. Does a valid JWT signature mean permission to access `tenant-b` data?
9. Compare offline JWT validation and opaque-token introspection for availability/revocation.
10. What does mTLS authenticate, and what must still be checked at the application layer?
11. Why might a certificate from an internal CA still be denied from calling a sensitive API?
12. How do SPIFFE ID, SVID, and workload attestation relate?
13. Does a Kubernetes `ServiceAccount` automatically grant access to cloud object storage?
14. Which claims must workload identity federation verify to constrain CI/CD?
15. Why do short-lived tokens not eliminate SSRF or pod-compromise risks?
16. Which class of replay attacks do sender-constrained tokens mitigate?
17. How can confused deputy occur in an A → B → C call chain?
18. Why must user identities not be passed via unprotected headers?
19. Is `.authenticated()` alone secure enough for a Java resource server?
20. During a service owner's Mover, what must be revoked and what may continue?
21. When someone who held a client secret hits Leaver, why is disabling their IdP account insufficient?
22. Why must trust/roles/tokens be removed after retiring a workload rather than merely stopping pods?
23. Does SCIM necessarily manage every workload principal?
24. Which fields should S2S audit events store, and what data must be avoided?
25. Distinguish `DESIRED`, `OBSERVED`, and `EFFECTIVE` permissions for service identities.
26. When the authorization server or JWKS is unavailable, how should an API behave?
27. Give three negative tests for audience mismatch, cross-tenant access, and stale credentials.
28. When suspecting a compromised workload, what is a sound sequence for containment and recovery?
29. Why must a backend job bypassing the HTTP gateway still enforce policies?
30. Which KPIs demonstrate a service identity lifecycle with minimal residual access?

## 38. Key takeaway

**Service-to-service auth** is the mechanism for **authenticating workload identities when they call APIs, message brokers, databases, or other services**. A sound design simultaneously **verifies peer/caller, protects transport channels, validates tokens/certificates for exact issuer–audience–time–trust, enforces action/resource/tenant policies, and retains traceable audits**. Options such as **OAuth 2.0 client credentials, token exchange, mTLS, SPIFFE/SPIRE, Kubernetes `ServiceAccount`s, and cloud workload identity federation** offer different capabilities; **no single mechanism replaces full authorization or lifecycle governance**.

Within **Joiner–Mover–Leaver** identity management, humans change roles and administrative rights over **service identities**, while workloads follow their own **register–issue–operate–rotate–retire** lifecycle. **IdP/SSO** serves users and trust issuers, **SCIM/APIs** can govern parts of accounts/entitlements, **RBAC/ABAC/PBAC and PEPs** check current permissions, and **reconciliation** verifies credentials, trust, roles, and effective access after changes. **Never confuse a valid token with valid authorization, stopping a workload with revoking a principal, or owner Leaver with deleting a live production service.** The goal is **the right workload, right target, right action, right time, clear ownership, and proof that zero residual access remains once the need ends**.
