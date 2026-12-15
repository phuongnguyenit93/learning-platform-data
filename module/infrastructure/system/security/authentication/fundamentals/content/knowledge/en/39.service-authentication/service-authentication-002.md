# Workload identity — Secure authentication between services and processes

An order processing service needs to call a payment service. The payment service must know which workload sent the request, whether the request originated from a trusted deployment environment, and what actions that workload is allowed to perform. If both services share a static API key copied into environment variables, anyone who obtains the key can impersonate either service. When the key leaks, the operations team has to hunt down every copy, replace the key in many places, and hope no old worker was missed.

**Workload identity** is an identifier assigned to an application, service, job, container, VM, or running process so that other systems can verify which workload is calling. This identity has a lifecycle, scope, and trust source; it is issued based on evidence about the workload and its execution environment and is typically used to obtain short-lived credentials such as certificates or tokens. Workload identity enables services to authenticate mutually without embedding a shared long-lived secret in each application.

This lesson belongs to the **Service authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It connects workload identity with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Learners will understand how to model trust boundaries, prevent service spoofing, replay, and privilege abuse between services, and design secure, rotatable, and revocable workload authentication flows.

## 1. Learning outcomes

After this lesson, learners can:

- Explain workload identity and distinguish human principals from machine/service principals.
- Describe the identity lifecycle for services, containers, VMs, serverless functions, batch jobs, and CI/CD workloads.
- Design stable identifiers that are unique within a trust domain and map cleanly to deployment environments.
- Explain how workloads prove identity via attestation, managed identities, certificates, or token federation.
- Model service-to-service authentication using mTLS and OAuth 2.0 client credentials/workload federation.
- Understand SPIFFE ID, trust domain, SVID, and the architectural role of SPIRE.
- Use short-lived credentials, narrow audiences, and least privilege instead of shared static secrets.
- Distinguish authentication, authorization, and workload attestation.
- Defend against token theft, identity spoofing, confused deputy, metadata service abuse, and misconfigured trust.
- Design rotation, revocation, auditing, and incident response when a workload or deployment environment is compromised.
- Write test criteria for identity issuance, binding, token audience, mTLS, federation, and deprovisioning.

## 2. What is workload identity?

A workload is software executing a task: an API service, background worker, container, Kubernetes pod, virtual machine, serverless function, scheduled job, build agent, or host process. A workload identity is the identifier representing that workload when it interacts with other systems.

A workload identity can describe:

- **Which workload:** service, application, job, or component name.
- **Within what scope:** organization, tenant, environment, namespace, cluster, or cloud account.
- **Deployed by whom:** authorized deployment controller, orchestrator, cloud platform, or pipeline.
- **Running where:** runtime/host/container context to the degree needed for verification.
- **Allowed to do what:** permissions assigned at the authorization layer, independent of proving identity.
- **Valid for how long:** operational lifetime, credential lifetime, and revocation rules.

For example, a checkout service can be represented by a structured identifier:

~~~text
spiffe://prod.example/ns/commerce/sa/checkout
~~~

This is an illustrative SPIFFE ID. The trust domain identifies the identity-issuing domain; the path represents the workload according to organizational conventions. Specific names must be designed to be unique within the trust domain and stable across restarts while still distinguishing environment, namespace, or workload where needed.

### 2.1. Workload identity differs from hostname and service name

Hostnames, DNS names, IP addresses, Kubernetes service names, or container names help route and locate services. They do not by themselves prove a request comes from an authorized workload. An attacker can spoof a hostname header, run a container with the same name, or hijack an IP that was previously in use.

Workload identity must be verified using credentials/evidence issued by a trusted authority—such as a certificate with an appropriate subject/SAN, a token with valid issuer/audience/subject, or a managed identity attested by the cloud platform.

### 2.2. Workload identity differs from API keys

Static API keys are typically bearer secrets: whoever obtains the key can use it with the permissions attached to it. Workload identity aims to issue credentials based on workload identity and state, with short lifetimes, optional binding to keys or environments, and centralized revocation through an authority.

API keys may still appear in legacy systems or external integrations. If their use is unavoidable, enforce per-workload keys, narrow scopes, storage in a secret manager, rotation, and clear ownership. Never share a single key across all services.

## 3. Human identity vs. workload identity

Humans and workloads are both principals, but their proof mechanisms and lifecycles differ:

| Attribute | Human identity | Workload identity |
| --- | --- | --- |
| Subject | Users, employees, administrators | Service, pod, VM, job, function, agent |
| Evidence | Password, passkey, MFA, certificate, identity proofing | Runtime attestation, managed identity, certificate, federated token |
| Interaction | Can perform challenges, consent, or recovery | Typically automated; no human entering an OTP each time |
| Lifecycle | User onboarding, role change, offboarding, recovery | Deploy, scale, restart, rotate, migrate, decommission |
| Credentials | May be bound to a personal authenticator | Typically issued automatically, short-lived, and workload-bound |
| Authorization | User roles/groups/permissions | Service roles, audiences, scopes, resource policies |
| Recovery | Proofing, recovery codes, account support | Re-attestation, redeploy, re-issue identity, or revoke workload |

Do not use an employee's account or engineer's password as a long-term identity for a service. When an employee leaves, services must continue running under organization-managed workload identities; workload ownership and administration must be handed over separately.

## 4. Lifecycle of a workload identity

A workload identity can transition through these states:

~~~text
DEFINED -> ATTESTED -> ACTIVE -> ROTATING -> ACTIVE
                    \-> SUSPENDED
                    \-> REVOKED
                    \-> DECOMMISSIONED
~~~

### 4.1. Define

The organization defines:

- Unique name/ID and trust domain.
- Responsible owner/team.
- Environment, tenant, namespace, or cloud account.
- Business purpose and required dependencies.
- Credential type, issuer, and lifetime.
- Minimum required permissions.
- Deploy, rotate, revoke, and decommission procedures.

Identities should be created through controlled workflows (IaC, deployment controller, or identity platform). Do not let workloads choose an arbitrary principal and ask the authority for broad permissions.

### 4.2. Attest

The identity authority needs evidence that the workload is running in an authorized environment and that the identity request originates from that workload. Evidence may include:

- A Kubernetes service account token or pod metadata verified through an authoritative API server.
- A cloud instance identity document or managed identity assertion.
- VM/host attestation, node identity, or TPM-backed key when required by the threat model.
- A CI/CD workload token whose issuer and claims are checked.
- A runtime agent/attestor checking namespace, service account, image, node, or deployment policy.

Attestation is not a self-declared header. The authority must verify signatures, issuer, audience, freshness, subject, and necessary environmental attributes. If an attacker compromises a node/control plane or workload runtime, attestation can be affected; trust boundaries must reflect this.

### 4.3. Issue

After attestation and policy checks succeed, the authority issues identity credentials, typically:

- Short-lived X.509 certificates for mTLS.
- JWT/SVID or federated tokens with a narrow audience.
- Cloud access tokens from a managed identity endpoint.
- Credentials referencing non-exportable keys in an HSM/TPM or secure enclave if supported by the platform.

Do not issue permanent secrets when short-lived credentials can be issued. Credentials must bind to the exact workload principal and appropriate lifetime.

### 4.4. Use, rotate, and revoke

Workloads use credentials to authenticate to other services. As a credential nears expiration, an agent or client fetches a new credential and transitions safely. When a workload is compromised, its owner changes, a deployment is deleted, or policy changes, the authority must stop issuing new credentials and revoke existing ones within SLA.

### 4.5. Decommission

When a service/job no longer exists:

- Disable identity issuance for that workload.
- Revoke any still-valid certificates/tokens/grants per policy.
- Remove role bindings, trust mappings, secrets, and obsolete configurations.
- Remove the workload from allowlists/attestation policies.
- Keep minimal audit/tombstone records so old credentials cannot be reactivated.
- Confirm resource servers reject old credentials.

Deleting a deployment does not automatically delete API keys copied into CI/CD, secret stores, or other hosts. Lifecycle inventory and cleanup are required.

## 5. Workload identity issuance architecture

A typical architecture comprises the workload, runtime/orchestrator, attestation authority, identity issuer, and resource server:

~~~mermaid
flowchart TD
    W[Workload starts] --> R[Runtime / orchestrator]
    W --> A[Identity agent or SDK]
    A -->|Attestation request| I[Identity authority]
    R -->|Signed runtime evidence| I
    I --> P{Policy and trust validation}
    P -->|Allowed| C[Issue short-lived credential]
    P -->|Denied| D[Reject issuance]
    C --> A
    A --> W
    W -->|mTLS or token| S[Target service]
    S --> V[Validate identity and credential]
    V --> Z[Authorization policy]
    Z -->|Allowed| X[Execute operation]
    Z -->|Denied| Y[Reject request]
~~~

### Components

- **Workload:** application/process needing an identity.
- **Runtime/orchestrator:** platform deploying and managing the workload.
- **Attestor:** component gathering/verifying runtime environment evidence.
- **Identity authority/issuer:** decides whether a workload qualifies for an identity and issues credentials.
- **Agent/SDK:** fetches credentials, tracks expiration, and provides them to clients.
- **Resource server:** validates credentials, principal, and request context.
- **Authorization engine:** checks what actions a principal may perform on which resources.
- **Audit/monitoring:** records issuance, validation, rotation, revocation, and policy decisions.

Do not let a client send a service name in a header and have the resource server trust it as an identity. The resource server must validate credentials or assertions issued by a trusted authority.

## 6. SPIFFE and SPIRE conceptually

SPIFFE (Secure Production Identity Framework For Everyone) defines how to name and provision identities for workloads in distributed systems. SPIRE is an implementation/runtime system that verifies workloads and issues SPIFFE Verifiable Identity Documents (SVIDs).

### 6.1. SPIFFE ID

A SPIFFE ID is a URI of the form:

~~~text
spiffe://trust-domain/path
~~~

- **Trust domain:** the domain responsible for issuing and managing identities.
- **Path:** workload identification structure per organizational policy.

Examples:

~~~text
spiffe://prod.example/ns/payments/sa/ledger
spiffe://staging.example/ns/payments/sa/ledger
~~~

These two IDs represent two workloads with the same logical name in different trust domains. Separating environments prevents staging credentials from being accepted in production.

### 6.2. SVID

SPIFFE has two common SVID forms:

- **X.509-SVID:** a certificate used in TLS/mTLS to prove workload identity.
- **JWT-SVID:** a JWT carrying a SPIFFE ID, used in protocols requiring token-based assertions.

X.509-SVID is typically well-suited when service-to-service communication runs over TLS. JWT-SVID may suit certain APIs or environments without direct mTLS, but requires proper audience, expiry, and replay protection. JWT-SVID is a bearer token unless additionally constrained; a JWT signature alone must not be assumed to prevent replay.

### 6.3. SPIRE and workload attestation

Conceptually, SPIRE can:

1. Authenticate nodes/agents registering with the server.
2. Receive evidence about workloads from runtime/plugin attestors.
3. Match evidence against registration entries and policies.
4. Issue SVIDs to authorized workloads.
5. Renew identities/credentials based on lifetime.

Specific attestor details and deployments depend on the platform. Attributes such as namespace, service account, image digest, node identity, or process selectors must be chosen according to the threat model; do not rely on a single easily spoofable attribute as sole proof.

## 7. Cloud managed identity and workload federation

Cloud platforms provide workload identity mechanisms so applications can obtain credentials without embedding long-lived access keys in source/config. Names and implementation details vary by provider, but the general principle is:

1. The workload runs in a cloud environment or trusted external environment.
2. The workload proves its runtime identity using signed metadata/credentials/assertions.
3. The identity service validates issuer, subject, audience, tenant/account, conditions, and policy.
4. The workload receives a short-lived access token or temporary credential.
5. The resource server validates the token and authorization.

### 7.1. Managed identity

A managed identity is a platform-managed identity for a VM, app service, function, container, or workload. The platform handles part of credential issuance/rotation; the application retrieves tokens through a supported endpoint/SDK.

Advantages:

- Reduces the need to store client secrets/API keys in applications.
- Credentials have lifetimes and are platform-managed.
- Roles/policies can be assigned directly to the workload identity.
- Audit trails exist at the identity provider/resource platform.

Limitations:

- Overly broad role configurations still cause major impact.
- If an attacker compromises the workload runtime, they can call the managed identity endpoint with the workload's permissions.
- Metadata endpoints must be protected from SSRF and unauthorized workload access.
- Identities must be separated by environment/resource; do not share one identity across all services.

### 7.2. Workload identity federation

Federation allows an identity provider to trust tokens from another issuer—such as a CI/CD platform or Kubernetes cluster—and exchange short-lived assertions for cloud access tokens. Trust policies must constrain:

- Exact issuer and proper TLS/JWKS trust.
- Specific subject claims (repository, workflow, namespace, service account, or workload identity).
- Audience matching the token exchange endpoint.
- Appropriate tenant/account/project and environment.
- Conditions on branch, deployment environment, or workload context when needed.

Do not trust all tokens just because the issuer is a well-known provider. If a trust policy accepts any repository, branch, or service account, an attacker can run a workload elsewhere and obtain production credentials.

### 7.3. Federation example in CI/CD

A production deployment pipeline needs to access a cloud registry and cluster:

1. The CI platform issues a short-lived OIDC assertion for the job.
2. The cloud identity provider verifies issuer, signature, audience, subject, and workflow conditions.
3. Token exchange issues a short-lived access token for the deploy role.
4. The role is only allowed to update the required cluster/namespace or registry.
5. The token expires after the job; no long-lived service account key is stored in the repository.

If an attacker modifies the workflow, compromises the repository, or alters branch protection, the trust policy can be abused. Protecting source control, workflow permissions, environment approvals, and deployment identities is part of workload authentication.

## 8. Service-to-service authentication with mTLS

mTLS is TLS in which both client and server authenticate the other party's certificate. With workload identity, the client certificate proves the calling workload; the server certificate proves the target service.

### Conceptual flow

1. Workload A receives a short-lived X.509 certificate from an identity authority.
2. Workload A opens a TLS connection to service B.
3. Service B presents its server certificate; A checks the trust chain, SAN/hostname, and validity.
4. A presents its client certificate; B verifies the chain, issuer, validity period, and workload identity.
5. B maps the identity to a principal and applies authorization policy.
6. Both sides protect traffic within the TLS session.

### 8.1. Verifying the right identity

Do not just check that a certificate has a valid signature. Verify:

- Chain to a configured CA/trust bundle.
- Validity period (`notBefore`/`notAfter`).
- Subject Alternative Name (SAN) or URI SAN containing the workload identity per policy.
- Key usage/extended key usage matching client/server authentication.
- Certificate status/revocation per PKI capabilities.
- Trust domain and mapping to the expected principal.

Do not use Common Name as the sole identifier when modern profiles require SAN. Do not accept certificates from a CA trusted more broadly than intended merely because the chain validates.

### 8.2. TLS termination and proxies

If mTLS terminates at a service mesh sidecar or gateway, the backend may not directly observe the client certificate. The proxy must forward the identity over a protected internal channel, with proxy authentication and without allowing external clients to set identity headers. Clearly define which client the proxy represents and on what basis the backend trusts the proxy.

### 8.3. Certificate rotation

Short-lived credentials reduce key exposure time, but rotation needs sensible overlap:

- The agent fetches a new certificate before the old one expires.
- Clients/servers reload certificates without dropping active connections outside policy.
- Trust bundles are distributed and updated securely.
- Old certificates are rejected after expiry/revocation within SLA.
- Private keys remain non-exportable from protected storage if supported by the platform.

## 9. Service-to-service authentication with tokens

OAuth 2.0 client credentials or workload identity federation are commonly used when workloads need access tokens for APIs.

### 9.1. Client credentials

In the traditional model, a confidential client authenticates with the authorization server using a client secret or private key and requests an access token. Static client secrets can be copied; prefer private-key authentication, mTLS, or federation if supported by the platform.

Tokens need:

- Trusted issuer.
- Specific target API/resource server audience.
- Minimum scopes/permissions.
- Appropriately short expiry.
- Clear client/subject identity.
- Sender constraint when required by the threat model.

### 9.2. Audience and confused deputy

Audience ensures a token is only accepted by the intended resource server. If API A accepts a token meant for API B, an attacker can use a valid token in the wrong place. Every resource server must validate its own audience, not just the signature.

A confused deputy occurs when a broadly privileged service is persuaded to act on behalf of an insufficiently privileged caller. Services must distinguish the caller's identity from the workload's own identity; when calling downstream, explicitly decide whether to use workload authority or delegated user authority—never conflate the two principals.

### 9.3. Delegated user context vs. workload context

A backend may call an API on behalf of a user or under the service's own authority:

- **Workload identity:** "This is the reporting service calling."
- **User/delegated identity:** "The service is acting on behalf of user X."

When both are needed, tokens/authorization contexts must explicitly express caller, subject, and delegation. Do not elevate a user's permissions just because the backend holds broad privileges; enforce policies on both the user and the workload.

## 10. Secretless authentication and short-lived credentials

Secretless does not mean credential-less. It means the application does not have to keep a long-lived static secret in source code/config; the runtime obtains temporary credentials from an identity platform based on trusted evidence.

### Benefits

- Reduces secret sprawl across repositories, container images, CI/CD, and config files.
- Credentials expire automatically, narrowing the abuse window if stolen.
- Centralized issuance, policy, auditing, and revocation.
- Can bind identities to workloads/environments rather than just an API key string.

### Limitations

- A compromised runtime can still use its current credentials.
- Misconfigured identity authorities or trust policies can issue credentials to an attacker's workload.
- Short-lived tokens do not automatically prevent replay within their validity window.
- Identity provider availability affects credential issuance/renewal.
- Caching, clock skew, rotation, and outages must be controlled.

Do not write short-lived credentials into logs or pass them unnecessarily through multiple services. Also avoid creating a long-lived bootstrap secret to fetch short-lived credentials if safer node attestation, managed identity, or federation can be used.

## 11. Authorization: identity does not imply permission

Authentication answers "which workload is calling?" Authorization answers "what is that workload allowed to do on this resource?" Attestation answers "does runtime environment evidence meet the conditions to issue an identity?"

For example:

- Identity: checkout service in the production namespace.
- Authentication: certificate/token proves the workload owns that identity.
- Authorization: checkout is allowed to call the payment authorization endpoint with a specific scope.
- Attestation: the workload is running in a namespace/image/node meeting approved policy.

Do not grant admin privileges just because a workload has a valid identity. Apply least privilege, resource-specific scopes, environment separation, and action-level policies. Review permissions periodically as services change responsibilities or dependencies.

### 11.1. Principal mapping

The resource server should map the identity from verified claims/SANs to an internal principal. Do not use display names, DNS aliases, or arbitrary headers as principals. Mappings must include namespace/trust domain so two workloads with the same name in different organizations are not conflated.

### 11.2. Tenant isolation

In multi-tenant SaaS, workload identities must distinguish platform services from tenant-managed services. Tokens must bind tenant/audience and authorization must enforce tenant context. Prevent a global service identity from inadvertently gaining read access to every tenant's data.

## 12. Attack patterns and countermeasures

| Threat | How it happens | Controls |
| --- | --- | --- |
| Static secret theft | API key/client secret extracted from repo, image, or env | Managed identity/federation, secret manager, scanning, rotation |
| Workload impersonation | Attacker spoofs service name/namespace/header | Signed credentials, attestation, principal mapping |
| Token theft/replay | Token copied and reused | Short TTL, audience, sender constraint, replay detection, revocation |
| Metadata SSRF | Workload tricked into calling cloud metadata endpoint for credentials | Metadata protection, egress controls, IMDS hardening, workload isolation |
| Overbroad federation | Trust policy accepts too many issuers/subjects/branches | Exact issuer/subject/audience, conditions, review and audit |
| Confused deputy | Service uses its own broad permissions for an unprivileged caller | Caller/subject separation, delegation policy, least privilege |
| Trust bundle compromise | CA/root or JWKS trust replaced | Protected distribution, pinning/policy, rotation, audit |
| Node/control-plane compromise | Attacker spawns workloads or steals attestation context | Harden orchestrator, admission control, node identity, segmentation |
| Credential leakage in logs | Token/certificate/private key written to telemetry | Redaction, secret scanning, access control, retention |
| Stale identity after decommission | Workload deleted but token/key remains active | Identity inventory, revocation, short TTL, validator confirmation |
| Cross-environment confusion | Staging credentials accepted in production | Trust domain/audience/environment separation |
| Supply-chain compromise | Image or build pipeline tampered with | Image signing/verification, provenance, protected CI/CD, attestation |

### 12.1. Metadata service abuse

Some cloud platforms serve temporary credentials over a metadata/identity endpoint. If an application has SSRF or an attacker controls request routing, they may try to reach that endpoint from the workload. Countermeasures include:

- Enforcing session/token-based metadata protocols if supported by the platform.
- Blocking SSRF to link-local/metadata addresses and controlling redirects/DNS resolution.
- Restricting egress and allowing only authorized workloads to call the endpoint.
- Preventing proxies from forwarding metadata responses to external clients.
- Scoping workload roles narrowly and monitoring anomalous requests.

Blocking the metadata address at a single layer is insufficient if the application has a proxy or alternative network path; defense in depth is required.

### 12.2. Supply chain and image identity

If identity issuance relies on mutable image names or tags, an attacker can push a malicious image under the same tag to receive production identity. Use image digests, signatures/provenance, and deployment policies; control who can edit pipelines, registries, and admission rules. Attestation must verify legitimate deployment provenance, not just a container name.

## 13. Rotation, revocation, and incident response

Workload credentials are typically short-lived, yet identities and permissions may persist longer. During an incident, both credentials and related bindings/permissions must be revoked.

### When a workload is compromised

1. Identify the workload identity, trust domain, environment, and credential family.
2. Prevent the workload from minting new credentials by suspending/revoking identity issuance.
3. Revoke active certificates/tokens and associated sessions/grants.
4. Isolate affected pods/VMs/nodes or pipelines.
5. Audit permissions used by the workload and downstream resources accessed.
6. Rotate keys/secrets if there are signs of exposure.
7. Redeploy from verified images/provenance or provision a fresh workload identity.
8. Restore minimum permissions, monitor activity, and record audit trails.

### Revocation propagation

Certificates, JWTs, and cloud access tokens have different revocation mechanics. Certificates may rely on CRL/OCSP or trust bundles; opaque tokens can be introspected; self-verifying JWTs may remain valid until expiry if resource servers do not check revocation state. Define SLAs for each validator and never claim instant revocation without an actual mechanism.

### Decommissioning and orphan cleanup

When a service is deleted, locate related API keys, certificates, federation subjects, role bindings, cloud service accounts, secrets, token grants, mesh registrations, and CI/CD variables. Revoke at the issuer, propagate to validators, verify rejection of old credentials, and then delete copies per retention rules. Keep minimal tombstones/references so stale events do not recreate decommissioned identities.

## 14. Example flow: checkout calling payment service

An e-commerce architecture has a checkout service and a payment service. Checkout needs to call payment's authorize endpoint, but must not directly access card data or administrative operations.

### Design

1. Checkout is declared with an identity in the production trust domain.
2. The runtime attestor verifies the pod/VM runs in the approved namespace and service account.
3. The identity issuer mints a short-lived X.509-SVID or an access token with audience set to payment API.
4. Checkout opens an mTLS connection or sends the token per the chosen protocol.
5. Payment validates the issuer/trust chain, workload identity, audience, expiry, and scope.
6. Authorization policy allows checkout to call only the authorize endpoint within defined business limits.
7. Payment audits the caller principal and transaction reference; it does not log credentials.
8. Credentials rotate automatically; if checkout is compromised, the authority revokes its identity/certificate and payment rejects requests within SLA.

### Separating caller from service permissions

If checkout processes an order for user Alice, payment needs to know both the checkout workload and the relevant user/transaction context. Never use checkout's own permissions to bypass Alice's limits. Use delegated tokens or separate transaction authorization to keep both principals distinct.

## 15. Pseudocode: validating workload tokens

Conceptual example for a resource server. In production, use well-maintained OAuth/JWT or SPIFFE/TLS libraries; never hand-roll signature verification:

~~~ts
async function authorizeWorkloadRequest(request) {
  const token = extractBearerToken(request);
  if (!token) return deny("MISSING_CREDENTIAL");

  const claims = await verifyTokenWithTrustedIssuer(token, {
    allowedIssuers: configuredWorkloadIssuers(),
    expectedAudience: "payment-api",
    allowedAlgorithms: configuredAlgorithms(),
    requireExpiry: true
  });
  if (!claims.valid) return deny("INVALID_TOKEN");

  const principal = mapVerifiedWorkloadIdentity({
    issuer: claims.iss,
    subject: claims.sub,
    trustDomain: claims.trust_domain
  });
  if (!principal) return deny("UNKNOWN_WORKLOAD");

  const policy = await authorizationPolicy.evaluate({
    principal,
    action: request.action,
    resource: request.resource,
    tenant: request.tenant
  });
  if (!policy.allowed) return deny("INSUFFICIENT_PERMISSION");

  return allow({ principalRef: principal.safeReference });
}
~~~

This is pseudocode, not a specific API. Signatures, issuer, audience, expiry, not-before, key rotation/JWKS trust, and claim semantics must be validated. If a token is sender-constrained, verify the DPoP/mTLS binding on the actual request. Never trust `trust_domain` or `subject` sent separately by a client outside the verified token. Authorization must check tenant/resource/action and never infer permission solely from a valid token.

## 16. Acceptance and testing criteria

| Scenario | Expected outcome |
| --- | --- |
| Validly attested workload | Issuer mints short-lived identity credential per policy |
| Client sends service name in header | Resource server does not treat that header as identity |
| Token has valid signature but wrong audience | Resource server rejects |
| Token from untrusted issuer | Rejected |
| Staging workload calls production API | Rejected due to trust domain/audience/policy mismatch |
| Valid workload identity but missing scope | Authentication succeeds; authorization denied |
| Expired token | Rejected; workload fetches fresh credential via authority |
| Revoked credential | Validator rejects within defined SLA |
| Decommissioned workload | Cannot obtain new credentials; old credentials rejected |
| Overly broad federation subject | Caught in policy review; only approved subjects/workflows can exchange |
| CI job from disallowed branch | Not granted production role/token |
| SSRF targeting metadata endpoint | Network/runtime controls prevent out-of-scope workloads from obtaining credentials |
| Workload token replayed from another client | Sender constraint or risk/replay controls detect/mitigate as designed |
| mTLS certificate has wrong workload SAN | Rejected even if chain leads to trusted CA |
| TLS terminates at proxy | Backend only trusts identity assertions from an authenticated proxy |
| Trust bundle rotation | Valid credentials keep working during controlled overlap; old CA retired on schedule |
| Temporary identity authority outage | Active workloads follow credential TTL/cache policy; no fallback to uncontrolled static secrets |
| Stale or replayed attestation evidence | Issuer rejects per freshness/nonce/policy |
| Two workloads with same display name in different trust domains | Mapped to distinct principals |
| Workload calls another tenant | Authorization denies at tenant boundary |
| Audit log recorded | Contains principal/action/resource/result; no tokens/private keys/secrets |

### Operational metrics

Track active/orphaned workload identities, short-lived credential ratio, identity issuance latency, issuance/attestation failures, certificate expiry/revocation lag, token audience rejections, federation exchanges by issuer/subject, overly broad service permissions, secret scan findings, and decommissioning time. Slice by service/environment to spot unusual shared identities.

## 17. Self-check exercise

A platform has three workloads: checkout, payment, and reporting. Checkout calls payment to authorize transactions; reporting is only allowed to read aggregated data. All three run on Kubernetes in staging and production. A CI/CD pipeline also needs credentials to deploy.

Tasks:

1. Design workload IDs for each service by trust domain, namespace, and service account.
2. Identify the attestation evidence to verify before issuing credentials.
3. Choose when to use X.509-SVID/mTLS versus federated access tokens.
4. Define issuer, audience, subject, and scopes for the payment/reporting APIs.
5. Explain how to isolate staging from production and constrain CI/CD workflow trust.
6. Describe the risks of metadata SSRF, token theft, confused deputy, and image supply-chain compromise.
7. Design rotation/revocation when checkout is compromised.
8. Write test cases proving valid tokens with wrong audience/tenant/scope are still rejected.

**Evaluation hint:** a strong solution assigns distinct principals per workload/environment, attestation from trusted sources, short-lived credentials, narrow audiences, least-privilege authorization, rotation/revocation procedures, and auditing. Never rely on service names or network location as standalone proof of identity.

---

**Remember:** workload identity tells you **which service/process is calling** based on credentials issued by an authority and trusted runtime evidence. Create distinct principals per workload and environment, use attestation/federation/managed identity to issue short-lived credentials, verify issuer–subject–audience, and bind mTLS/DPoP when needed. Authentication only confirms the workload; authorization must still restrict actions, resources, and tenants. When a workload is compromised or decommissioned, halt issuance, revoke credentials, propagate state to all validators, and verify old credentials are rejected.
