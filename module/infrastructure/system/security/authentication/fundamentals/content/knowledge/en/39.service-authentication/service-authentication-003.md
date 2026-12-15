# Service account

## 1. What is a service account?

A **service account** is an identity that does not represent an interactive human user, but rather an application, service, workload, automated job, or technical component that needs to access resources. Examples include a payment service calling a ledger API, a backup job reading object storage, an application sending emails via a provider, or a workload in Kubernetes calling an internal service.

A service account enables the system to identify **which component is calling**, verify that component's credentials, and apply permissions tailored to its task. Depending on the platform, it is often called a non-human identity, workload identity, machine identity, or service principal. While these terms differ in implementation models, they all emphasize that the identity belongs to a workload and has its own lifecycle.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, service accounts connect identity authentication principles with credentials, certificates, tokens, sessions, trust boundaries, and authorization. A secure service account must have an accountable owner, clear purpose, protected credentials, least privilege, lifetime limits, and a revocation process. Creating a technical account and granting it broad, indefinite permissions turns it into a high-impact takeover target.

After this lesson, learners can:

- Distinguish service accounts, service principals, user accounts, and workload identities.
- Define the owner, purpose, and trust scope of a service identity.
- Choose suitable authentication mechanisms: managed identity, federation, certificate, private key, or secret.
- Design secure OAuth 2.0 client credentials and client authentication.
- Distinguish service authentication from API access permissions and delegated user identities.
- Protect secrets, private keys, certificates, and access tokens.
- Manage provisioning, rotation, expiry, revocation, and access reviews.
- Detect exposed credentials, orphaned service accounts, and anomalous behavior.
- Test token audience, scope, replay, impersonation, and privilege escalation.

## 2. How does a service account differ from a user account?

A user account represents a person. Users typically sign in via an interface, interact with MFA/passkeys, and receive sessions to perform actions according to their privileges. A service account represents a software component or workload, typically authenticating automatically without a human entering a password each time.

| Characteristic | User account | Service account |
| --- | --- | --- |
| Subject | Human | Application, service, job, workload, or device |
| Activity | Interactive, possibly via browser/mobile | Automated, typically via APIs or machine-to-machine protocols |
| Common credentials | Password, passkey, security key, MFA | Workload identity, certificate, private key, secret, token |
| Lifecycle | User joiner, mover, leaver | Deploy, scale, rotate, migrate, retire workload |
| Owner | The user themselves and the organization | Accountable team/service owner |
| Permissions | By user roles, groups, and context | By specific task and required resources |
| Monitoring | Logins, sessions, MFA, and user behavior | Token issuance, workload, API calls, key usage, and deployments |
| Recovery | Restoring user control | Rotating/reissuing credentials or restoring workload identity |

Do not create a user account named "service-admin" and share it across multiple applications. Doing so obscures the real actor, prevents audits from knowing which service performed an action, and creates a single credential with a massive blast radius.

### 2.1. A service account is not a shared employee account

A technical account should not be logged into interactively by multiple people sharing the same password. When staff need to operate a service, they use individual user accounts with controlled administrative permissions; the service uses its own workload identity to call APIs.

If a person must perform an action on behalf of a service, record both the human actor and the executing workload/client. Never turn a service account into a way to bypass MFA or share identities.

### 2.2. Service account vs. service principal

Terminology varies by ecosystem:
- A service account is typically a technical account in a directory or platform.
- A service principal is typically the identity representation of an application within a tenant or authorization system.
- Workload identity emphasizes identity tied to a running workload.
- Machine identity may encompass services, devices, certificates, and other non-human entities.

Do not infer semantics from the name alone. You must know which issuer manages the principal, which credentials prove control, and which resource servers trust that identity.

## 3. When are service accounts needed?

Examples:

- **Service-to-service API:** `order-service` calls `inventory-service` to reserve stock.
- **Scheduled job:** a nightly reconciliation job reads transaction data and writes reports.
- **CI/CD workload:** a deployment pipeline needs permissions to update a cluster or cloud resource.
- **Backup agent:** a backup process needs to read source data and write to a backup store.
- **Monitoring/observability:** an agent ships metrics or logs to a monitoring system.
- **Integration:** a connector syncs customers with an external SaaS.
- **Device/workload management:** a device agent fetches configuration and reports status.

Each service account should represent a single workload or clear permission boundary. If two jobs have different purposes and privileges, use two separate identities so one compromised credential does not unlock both.

### 3.1. A single workload may need multiple identities

An application may call multiple systems: reading a queue, writing to a database, and accessing a secret manager. It does not necessarily need one service account holding all permissions. You can issue per-workload identities or separate credentials/roles by task, depending on platform capabilities.

The goal is limiting blast radius. If a component only needs to read a queue, its credentials should not allow deleting a database or creating another administrator.

## 4. Designing identity and ownership

Before creating a service account, define:

- Stable and unique technical name.
- Owner: accountable team or individual.
- Service/application/workload using the identity.
- Environment: development, staging, production.
- Tenant, namespace, or trust domain.
- Purpose and resources requiring access.
- APIs, scopes, roles, and action constraints.
- Credential type, key storage location, and rotation method.
- Creation date, expiration, last used date, and review date.
- Incident, revocation, and retirement procedures.

Conceptual record:

~~~yaml
service_identity:
  id: svc-order-worker-prod
  owner_team: commerce-platform
  workload: order-worker
  environment: production
  purpose: consume-order-events
  issuer: https://identity.example.test
  allowed_audience:
    - inventory-api
  allowed_scopes:
    - stock:reserve
  credential_method: workload-federation
  review_at: 2027-02-01
  status: active
~~~

This is an illustrative example, not a standard schema. Do not store secrets or private keys in inventory metadata. Records should reference protected secret managers, certificate inventories, or workload identity configurations.

### 4.1. Owners are not credential holders

Owners are accountable for purpose, permissions, rotation, and retirement. Owners do not necessarily need to know or read private keys/secrets. Separate metadata administration permissions from credential retrieval permissions, and restrict who can grant additional permissions to the service account itself.

If an owner leaves the team, there must be an ownership handover process. A service account without an owner is a signal requiring review and potentially suspension until accountability is established.

### 4.2. Environments must be isolated

Do not use the same credentials for development and production. Test credentials may be broadly shared or appear in logs; if they share keys with production, a lower-environment incident can lead to a compromise of live systems.

Use separate principals, audiences, scopes, and keys for each environment. Never let staging tokens be accepted by production resource servers.

## 5. Choosing an authentication mechanism for service accounts

Prefer mechanisms that issue short-lived credentials bound to the workload and capable of revocation. The choice depends on the platform, trust boundaries, and resource server protocol.

| Mechanism | How it proves identity | Advantages | Risks/considerations |
| --- | --- | --- | --- |
| **Managed identity** | Cloud platform provides identity to the workload | Reduces static secrets and automates lifecycle | Platform-dependent; must constrain roles and metadata endpoints |
| **Workload identity federation** | Workload proves identity to a trusted issuer and exchanges for a token | Eliminates storing long-lived client secrets | Requires tight binding of issuer, subject, audience, and claims |
| **X.509 client certificate / mTLS** | Workload proves possession of private key matching certificate | Authenticates client at TLS layer, supports certificate-bound access | CA management, expiry, rotation, revocation, and key storage |
| **`private_key_jwt`** | Client signs JWT assertion with private key to authenticate at token endpoint | No shared secret sent in requests | Must protect private key, audience, `jti`, and assertion lifetime |
| **Client secret** | Client sends registered secret to authorization server | Easy integration with legacy systems | Secret can be copied, leaked, and copies are hard to track |
| **HMAC request signing** | Client and server share a key to sign requests | Can protect request-level integrity/freshness | Shared secret on both sides; needs canonicalization and replay protection |
| **API key** | Client sends a key to be identified/authorized per config | Simple for certain APIs | Usually a bearer secret; needs scope, expiry, rotation, and limits |

There is no single choice for every service. If the platform supports managed identity or federation with short-lived tokens, evaluate those before creating static secrets. If the system requires certificates or mTLS, corresponding PKI and certificate lifecycle processes must exist.

### 5.1. Passwords for service accounts

Interactive passwords are generally a poor choice for automated workloads. They easily end up in configuration files, scripts, environment variables, images, or logs. If a legacy system mandates passwords:
- Generate sufficiently strong random passwords, unique per principal.
- Never use default or shared passwords.
- Store in a secret manager with restricted read access.
- Never embed in source code, container images, or repositories.
- Enforce clear rotation and expiration.
- Disable interactive login if supported by the platform.
- Monitor usage outside expected workloads.

Never use creation dates, service names, hostnames, or employee IDs as passwords.

## 6. OAuth 2.0 Client Credentials

The OAuth 2.0 Client Credentials Grant fits confidential clients accessing resources under the client's own identity, not representing an end user. The client authenticates with the authorization server, requests an access token, and uses the token to call the resource server.

~~~mermaid
sequenceDiagram
    participant W as Workload / Client
    participant AS as Authorization Server
    participant RS as Resource Server
    W->>AS: Token request + client authentication
    AS->>AS: Verify client and policy
    AS-->>W: Access token with audience/scope
    W->>RS: API request + access token
    RS->>RS: Validate token and authorization
    RS-->>W: Resource response
~~~

High-level flow:

1. The workload is assigned a client ID and client authentication method.
2. The workload sends a token request to the token endpoint.
3. The authorization server verifies the client credentials.
4. The server checks which audiences and scopes the client is allowed to request.
5. The authorization server issues an access token with bounded lifetime and permissions.
6. The workload sends the token to the resource server.
7. The resource server validates the token and decides permissions on the resource/action.

Client Credentials is not a user login flow. The token represents the client/service. If acting on behalf of a user is required, use an appropriate delegated flow and preserve clear actor/delegation context; do not spoof a service token as a user token.

### 6.1. Client authentication vs. access tokens

Client secrets, `private_key_jwt`, or mTLS can authenticate the client at the token endpoint. The issued access token is then used to access the resource server. These two credential types have different audiences, purposes, and lifecycles.

Do not send the client secret to the resource server in place of an access token. Do not use an access token as a client secret to request another token unless a specific profile defines it.

### 6.2. Tokens must carry appropriate audience and scope

An access token must be issued for the intended resource server or audience. Scopes should reflect the minimum permissions needed. Resource servers must validate issuer, audience, expiry, token type/profile, and permissions; never check only the signature and allow all APIs.

For example, `order-worker` only needs to call the inventory API to reserve stock. Its token must not be accepted by the payroll API or admin API. If the system uses JWTs, audience and claims must be validated per profile. If using opaque tokens, the resource server can introspect status with the authorization server.

### 6.3. Avoid overly broad or long-lived tokens

Access tokens should have lifetimes aligned with risk and refresh/re-acquisition capabilities. Long-lived tokens increase the time an attacker can use them if leaked. Client Credentials can usually request a new token via client authentication when needed; do not issue refresh tokens by default without clear necessity and policy.

Tokens should not contain secrets or unnecessary personal data. Avoid dumping entire internal configurations into claims.

## 7. `private_key_jwt`

With `private_key_jwt`, the client builds a JWT assertion and signs it with a private key registered with the authorization server. The assertion is sent in the token request to authenticate the client.

Typical claims required by the profile:
- **`iss`:** client identifier.
- **`sub`:** client identifier.
- **`aud`:** token endpoint or audience defined by the authorization server.
- **`iat`:** issued-at timestamp.
- **`exp`:** short expiration.
- **`jti`:** unique assertion identifier to prevent replay.

The authorization server validates the signature against the registered public key, audience, expiry, issuer/subject, and replay policy. Assertions should be single-use or bounded by profile; the server can store used `jti` values for an appropriate period.

Private keys must be protected in an HSM, KMS, keystore, or controlled secret manager. Keep private keys out of repositories, images, or logs. When rotating keys, register the new key first, migrate clients, and then revoke the old key after a controlled transition period.

Do not confuse `private_key_jwt` with a JWT access token. The assertion authenticates the client at the token endpoint; the access token is what the authorization server issues to access resources.

## 8. Mutual TLS and certificate-based service identity

**Mutual TLS (mTLS)** allows both client and server to validate certificates during the TLS handshake. The client proves control of the private key matching its certificate; the server verifies the certificate chain and policy.

Typical checks include:
- Certificate chain to a configured trust anchor.
- Validity period and revocation status per PKI policy.
- Subject Alternative Name (SAN) or profile-defined identifier.
- Key Usage and Extended Key Usage matching client authentication.
- Host/service identity and trust domain.
- Private key proof-of-possession during the handshake.
- Mapping the certificate identity to a service principal and permissions.

Do not rely solely on Common Name when the profile uses SAN. A validly signed certificate does not automatically grant permission to call every API. After mTLS, the resource server or gateway must still map the client identity and enforce audience, scope, and authorization.

### 8.1. Certificate-bound access tokens

Some OAuth profiles allow binding an access token to the client's certificate. The resource server then checks that the token is presented alongside the matching certificate, reducing the chance a stolen bearer token can be used from another client.

This mechanism requires proper support across the authorization server, client, and resource server. If a token is a plain bearer token, using mTLS on a separate connection does not automatically make the token certificate-bound.

### 8.2. Certificate lifecycle

Certificates have expiration dates and can be revoked. Ensure you:
- Monitor expiry and renew before expiration.
- Rotate private keys when required by policy.
- Protect CAs, signing keys, and enrollment endpoints.
- Revoke certificates when workloads retire or keys are compromised.
- Update trust bundles and handle CA rollovers.
- Check revocation/status according to PKI capabilities.
- Avoid sharing one certificate across multiple services when separate audits and blast radii are needed.

Sudden certificate expiration can cause production outages. Monitor expiration dates, remaining days, handshake errors, and rotation status.

## 9. Workload identity federation and managed identity

Workload identity federation lets a workload prove its identity to a trusted identity provider or platform, then exchange the assertion for an access token for another resource. The workload does not need to hold a long-lived client secret.

For example, a Kubernetes pod has a projected service account token with a specific audience and lifetime. The workload sends that token to a cloud identity provider; the provider verifies issuer, subject, audience, and policy, and issues a token to access cloud resources.

### 9.1. Federation constraints

Federation configurations must restrict:
- Exact issuer.
- Exact subject or workload identity.
- Expected audience.
- Platform attributes like namespace, service account, repository, or workload attributes.
- Environment and trust domain.
- Assertion lifetime.
- Resources and scopes allowed to receive tokens.

Do not trust every token from the same issuer. A single issuer may serve many workloads; policies must bind specific subjects/audiences so another workload cannot exchange tokens on its behalf.

### 9.2. Kubernetes service accounts

A Kubernetes `ServiceAccount` is an identity for processes in a cluster. Service account tokens can be projected and scoped by audience/lifetime; prefer short-lived tokens issued via modern cluster mechanisms over long-lived static secret tokens.

Practices:
- Disable automatic mounting of service account tokens into pods if the workload does not need them.
- Create dedicated service accounts per workload.
- Use narrowly scoped `Role`/`RoleBinding` or `ClusterRole`/`ClusterRoleBinding`.
- Restrict permissions to create pods, impersonate service accounts, and read secrets.
- Restrict token audience and lifetime.
- Do not share tokens across namespaces or environments.
- Consider workload identity federation to access cloud resources without storing long-lived cloud keys.

### 9.3. Managed identity

Managed identities offload identity and credential lifecycle management to the platform. Applications fetch tokens from a platform-provided mechanism instead of storing client secrets. Even though this reduces secret sprawl, managed identities still require least-privilege authorization and runtime protection.

If an attacker compromises a workload or gains ability to call the metadata endpoint, they can obtain tokens for the identity attached to that workload. Protect against SSRF, and enforce isolation, network controls, process privileges, and narrow managed identity scopes.

## 10. Secret, private key, and token storage

Service account credentials may pass through pipelines, containers, hosts, secret managers, and runtimes. Every copy is a potential point of exposure.

Principles:
- Use an appropriate secret manager or KMS/HSM.
- Grant secret retrieval access only to the intended workload, not all developers or pods.
- Never commit secrets to Git or public configs.
- Never embed secrets in Docker images, packages, build artifacts, or logs.
- Avoid passing secrets on the command line where they can appear in process lists/history.
- Restrict file permissions and memory/process read access.
- Prefer non-exportable private keys when supported by the platform.
- Use short-lived tokens instead of static secrets whenever possible.
- Mask secrets in logs, traces, crash dumps, and support tooling.
- Monitor secret manager access and unusual credential reads.

Environment variables are convenient but often leak via dumps, diagnostics, or runtime configs. If used, evaluate process/container access controls and avoid dumping the full environment. Mount secrets via managed mechanisms with appropriate permissions or use platform-native credential retrieval APIs.

### 10.1. Do not store secrets in source code

Examples of anti-patterns:
- Client secrets hardcoded into committed config files.
- Private keys stored in repositories alongside code.
- Passwords embedded in deployment scripts or command history.
- Tokens printed to the console for debugging.
- Credentials pasted into tickets/chat.

If a secret has been committed or logged, deleting it from the current file is not enough. Rotate/revoke the credential, inspect Git history/artifacts/logs, and assess the scope of exposure.

### 10.2. API keys and bearer secrets

API keys are typically secret values sent with requests. Anyone holding the key can use it within its granted scope. Therefore, enforce scopes, quotas, expiry, rotation, monitoring, and revocation. Never place API keys in URL query strings, as URLs are commonly written to access logs, browser history, and telemetry.

If an API key only identifies the client without request signing or granular token scopes, it does not provide freshness or replay protection on its own.

## 11. Rotation, overlap, and revocation

Rotation replaces an old credential with a new one to reduce risk from exposure or satisfy governance schedules. Good rotation deploys without outages and never leaves two credentials holding broad permissions indefinitely.

A typical process includes:

1. Create a new key/secret/certificate.
2. Register the new public key or credential at the authorization server/resource server.
3. Update workloads to fetch the new credential.
4. Verify tokens/API calls with the new credential.
5. Monitor for errors and confirm all instances have migrated.
6. Revoke the old credential.
7. Verify the old credential is no longer accepted.
8. Log audit records and update inventory.

### 11.1. Bounded overlap

During migration, both old and new keys may be permitted to coexist. The overlap window must be short, have a defined end date, and be monitored for usage. If the old key is compromised, do not keep an overlap merely for convenience; revoke immediately and manage downtime according to the incident plan.

### 11.2. Revocation

When a workload retires, changes team owner, suffers credential compromise, or no longer needs access:
- Disable the principal or credential.
- Revoke certificates/tokens/grants where supported.
- Remove role/group assignments.
- Revoke active sessions or tokens as needed.
- Remove secrets from runtimes, vault references, and pipelines.
- Check replicas, caches, and backups per retention rules.
- Confirm resource servers reject the old credential.
- Retain minimal audit logs for investigation.

Revoking a client secret does not automatically invalidate previously issued access tokens if resource servers validate JWTs locally until `exp`. Design access token lifetimes, introspection, denylists, or revocation events when early revocation is needed.

## 12. Authorization and least privilege

Authentication answers which service is calling. Authorization decides what that service can do on specific resources.

A policy may evaluate:
- Service principal and issuer.
- Environment and tenant.
- Audience/resource server.
- Scope or role.
- Resource ID and action.
- Network/device/workload posture when applicable.
- Purpose and transaction context.
- Time and account status.

Examples:
- `billing-worker` may publish events to `billing-events`.
- `report-job` may only read aggregated tables.
- `order-service` may only call the inventory reserve API.
- `backup-agent` may read sources and write to the backup destination; it cannot delete old backups without separate permission.

Do not grant wildcard permissions like `admin` or full access just to avoid updating policies frequently. If broad permissions are needed for a special task, use temporary roles, approvals, and auditing.

### 12.1. Confused deputy

A confused deputy happens when a broadly privileged service is exploited to act on behalf of a less-privileged caller. For example, an API gateway receives a user request and calls downstream using a privileged service account without forwarding/checking the user context, allowing the user to access unauthorized data.

Mitigations:
- Separate service identity from end-user identity.
- Enforce authorization at both the gateway and resource services.
- Propagate authenticated delegation context when required.
- Limit service token scopes.
- Never use service credentials to bypass user permissions.
- Bind resources/actions to both caller and transaction.

### 12.2. Client Credentials is not On-Behalf-Of

Client Credentials represents a service accessing resources under the client's own authority. If a service must call downstream on behalf of a user, use an appropriate delegated/OBO flow or token exchange supported by the platform, keeping actor and subject distinct. Never inject arbitrary user claims into a service token.

## 13. Service accounts in distributed environments

A microservices system has many services calling one another. Each service should authenticate individually to its target services; do not use a single shared API key for the entire cluster.

~~~mermaid
flowchart LR
    A[order-service identity] -->|token audience inventory| B[inventory-api]
    A -->|token audience payment| C[payment-api]
    D[report-job identity] -->|read-only token| E[reporting-store]
    F[backup-agent identity] -->|backup scope| G[backup-storage]
    H[CI workload identity] -->|deploy scope| I[deployment API]
~~~

A single service can request separate tokens for each audience/resource. Do not issue a single catch-all audience token able to hit every API unless strictly justified.

### 13.1. Network trust does not replace authentication

Just because a request originates from a private subnet, cluster, or IP allowlist does not mean it comes from a legitimate service. Network controls are an additional layer. Services must still prove identity via tokens, certificates, or workload identity per policy.

### 13.2. East-west traffic

Internal service-to-service traffic may traverse a service mesh. Mesh mTLS authenticates workloads and encrypts connections, but authorization policies must still define which service may call which method/path. Never assume every workload inside the same cluster is trusted.

## 14. Monitoring and service account inventory

Service accounts can run for years after everyone has forgotten which application owns them. Inventory and telemetry help detect orphaned identities, excessive privileges, or abused credentials.

Track:
- Service identities lacking an owner or with an inactive owner.
- Unrotated or soon-to-expire credentials.
- Service accounts unused for extended periods.
- Unusual token issuance or scope changes.
- API calls from unexpected workloads, regions, or environments.
- Spikes in authentication failures.
- Out-of-schedule secret manager access.
- Unexpected certificate chains/issuers.
- Principals with admin or wildcard permissions.
- Retired workloads whose identities remain active.

Do not automatically delete an account simply for low usage; scheduled jobs may run infrequently. Owners must confirm schedules and purpose before suspending/revoking.

### 14.1. Audit fields

An audit event can record:
- Service principal ID and owner/team.
- Workload, environment, namespace, or trust domain.
- Issuer, client ID, key/certificate reference.
- Audience, scope, and resource/action.
- Token issuance time and request timestamp.
- Source workload/node/region per policy.
- Authentication result and authorization decision.
- Correlation ID, reason code, and response status.

Never log client secrets, private keys, full access tokens, refresh tokens, or raw credential material. When event correlation is needed, use a token ID or protected keyed reference.

## 15. Threat model for service accounts

| Threat | How it happens | Controls |
| --- | --- | --- |
| **Secret leakage** | Secret appears in Git, image, log, or pipeline | Secret manager, scanning, rotation, and revocation |
| **Overprivileged identity** | Service account holds broader permissions than needed | Least privilege, scope/resource restrictions, and review |
| **Shared credential** | Multiple services share the same key | Distinct identities per workload and environment |
| **Workload impersonation** | Attacker spoofs issuer/subject or workload | Federation trust conditions, mTLS, and identity binding |
| **Token theft/replay** | Access token stolen and reused | Short-lived tokens, sender constraints, TLS, and replay controls |
| **SSRF to metadata endpoint** | Workload tricked into calling managed identity token endpoint | SSRF defense, egress controls, and narrow scopes |
| **Confused deputy** | Privileged service acts for an under-privileged caller | Delegation context, downstream authorization, and token exchange |
| **Stale identity** | Service retired while account/credentials remain active | Inventory, owner review, and automated retirement |
| **Certificate expiry/compromise** | Cert expires or private key leaks | Expiry monitoring, rotation, revocation, and HSM/KMS |
| **Federation misconfiguration** | Overly broad trust for issuer or subject | Exact issuer/subject/audience allowlists |
| **CI/CD compromise** | Pipeline hijacked to obtain deploy credentials | Short-lived federation, protected environments, and approvals |
| **Kubernetes token exposure** | Service account token mounted too broadly or long-lived | Projected tokens, audience, TTL, and automount controls |
| **Environment crossover** | Dev credentials used in production | Separate principals/keys/audiences per environment |
| **Insider misuse** | Operator extracts secrets or escalates own permissions | Separation of duties, auditing, and privileged access management |

## 16. Example: `order-service` calling the inventory API

Suppose `order-service` needs to reserve inventory stock upon receiving a new order. The service does not represent an end user in this internal call; it calls the API under its own workload identity.

Flow:

1. The platform assigns a dedicated workload identity for `order-service` in production.
2. The identity is tagged with owner `commerce-platform` and purpose `reserve stock`.
3. The workload obtains a short-lived assertion from its trusted environment or uses managed identity.
4. `order-service` sends a token request to the authorization server, authenticating via federation or client certificate.
5. The authorization server validates issuer, subject, audience, and policy.
6. The server issues a short-lived access token scoped exclusively to the inventory API with `reserve` scope.
7. `order-service` calls the inventory API over TLS/mTLS per configuration.
8. The inventory API verifies the token, audience, expiry, and scope.
9. The API checks order/resource and quantity limits per business policy.
10. The request is audited under the service principal and correlation ID.
11. When `order-service` retires or its credentials are compromised, the identity is disabled/revoked and active tokens are handled per revocation strategy.

~~~mermaid
sequenceDiagram
    participant O as order-service
    participant ID as Workload Identity Provider
    participant AS as Authorization Server
    participant INV as inventory-api
    O->>ID: Request workload assertion
    ID-->>O: Assertion with issuer/subject/audience
    O->>AS: Token request + client proof
    AS->>AS: Verify federation/client authentication
    AS->>AS: Check audience and scope policy
    AS-->>O: Short-lived access token
    O->>INV: Reserve request + access token
    INV->>INV: Verify issuer, aud, exp, scope
    INV->>INV: Authorize order and stock operation
    INV-->>O: Reservation result
~~~

If the API must perform an operation governed by the ordering user's permissions, authenticated delegation context must be carried and checked downstream. The `order-service` token alone does not prove a user has rights over every order.

## 17. Testing service authentication

| Test case | Expected result |
| --- | --- |
| Workload with valid identity | Receives token with granted audience/scope |
| Non-existent client ID | Token endpoint rejects |
| Wrong client secret | Client authentication fails; no token issued |
| `private_key_jwt` assertion with bad signature | Rejected |
| Expired assertion or `jti` replay | Rejected per replay policy |
| Correct federation issuer but wrong subject | Rejected |
| Wrong federation audience | Rejected |
| Token audience belongs to another API | Resource server rejects |
| Expired token | Resource server rejects |
| Missing scope permission | API denies action |
| Untrusted certificate chain | TLS/client authentication fails |
| Expired/revoked certificate | Rejected per PKI policy |
| Private key does not match certificate | Proof-of-possession fails |
| Certificate-bound token used from another client | Binding rejected |
| Dev credential calling production | Rejected by environment/audience policy |
| Disabled service account | No token issued or credential rejected |
| Secret rotation overlap | New key works; old key revoked on schedule |
| Secret manager unavailable | Fails per policy, no fallback to hardcoded secrets |
| Wrong Kubernetes token audience | Federation provider rejects |
| Pod does not need token | Token is not automounted |
| SSRF targeting metadata endpoint | Fails to obtain out-of-policy tokens |
| Service account without owner | Inventory alerts and requires remediation |
| Confused deputy scenario | Downstream validates actor/subject and resource |
| Log inspection | No raw secrets or bearer tokens |

## 18. Review checklist

| Question | Sign of good design |
| --- | --- |
| Are owner and purpose clear? | Team, workload, and accountability documented |
| Is identity unique per workload? | No sharing credentials across services |
| Are dev/staging/prod separated? | Separate principals, keys, audiences, and scopes |
| Are managed identity/federation preferred? | Static secrets minimized where platform supports |
| Is client authentication appropriate? | `private_key_jwt`, mTLS, or secret chosen by risk |
| Do tokens have narrow audience/scope? | Resource servers accept only tokens intended for them |
| Is token lifetime appropriate? | Short-lived with a revocation strategy |
| Are secrets/private keys protected? | Secret manager, KMS/HSM, and least privilege |
| Is certificate lifecycle managed? | Expiry, rotation, CA trust, and revocation |
| Is workload federation constrained? | Exact issuer, subject, audience, and environment |
| Are Kubernetes identities restricted? | Projected tokens, TTL, audience, RBAC, and automount |
| Is authorization separated from authentication? | Valid principals still pass resource/action policy |
| Is confused deputy prevented? | Delegation context and downstream authorization |
| Is rotation verified? | Bounded overlap, revocation, and old-key testing |
| Are inventory and access reviews in place? | Owner, last used, expiry, and stale accounts |
| Are auditing/alerts present? | Token issuance, scope, key usage, and API behavior |
| Does retirement revoke completely? | Principal, credentials, grants, sessions, and roles handled |
| Are negative tests included? | Wrong issuer/audience/scope, replay, expiry, and key mismatch |

### Self-check scenarios

**Scenario 1:** Two microservices run in the same cluster. Can they share one service account for simplicity?

**Answer:** No, if they have different tasks or permissions. Separate identities limit blast radius and pinpoint which service made a request.

**Scenario 2:** A service holds a valid client secret. Can it call every API in the system?

**Answer:** No. The secret only authenticates the client to the authorization server. Issued tokens need proper audience/scope, and the resource server still enforces authorization.

**Scenario 3:** A JWT access token has a valid signature and audience set to the reporting API, while the request hits the payroll API. Should it be accepted?

**Answer:** No. Every resource server must validate its own audience; a valid signature does not mean a token applies to every API.

**Scenario 4:** A service uses mTLS. Can API permission checks be skipped?

**Answer:** No. mTLS authenticates the client at the connection layer. The API must still verify principal, resource, action, and scope.

**Scenario 5:** A Kubernetes pod does not need to call APIs outside or inside the cluster. Should its service account token be automounted?

**Answer:** No. Disable automount when the workload does not need a token; this reduces credential exposure in runtime and theft risk.

**Scenario 6:** A team deleted a committed client secret from the repository after discovering the leak. Is remediation complete?

**Answer:** No. You must rotate/revoke the secret, inspect Git history and artifacts/logs, determine exposure window/scope, and review any resulting tokens or access.

**Scenario 7:** A service account has had no requests in 90 days. Should it be deleted immediately?

**Answer:** Not blindly. It could belong to a quarterly job or standby failover. Check with the owner, review schedules, purpose, and dependencies before suspending/retiring.

## 19. Key takeaways

**A service account is an identity for an application, service, or workload to authenticate when accessing resources.** It needs an owner, purpose, trust scope, and dedicated permissions. Never share it with employees or unrelated workloads; each environment and responsibility needs an appropriate identity.

Prefer managed identities, workload federation, certificates/mTLS, or `private_key_jwt` when suitable to minimize static secrets. If secrets/API keys must be used, store them in a secret manager, restrict scopes, rotate, and revoke. OAuth Client Credentials authenticates the client and issues an access token; resource servers must still validate issuer, audience, expiry, scope, and authorization. Inventory, auditing, access reviews, and retirement workflows prevent orphaned service accounts and credential abuse.
