# What is Identity in Secure Architecture

An employee belonging to tenant A successfully logs in to an invoice management platform. The API receives a valid access token, creates a report export job, and places it onto a queue. A worker then runs using a service account that has read permissions across multiple tenants' databases. If the worker takes `tenantId` from the caller-supplied message, it could export tenant B's invoices even though **both employee A's login and the TLS connection are valid**. Conversely, if the system does not record who initiated the job, the audit log only shows "report-worker-prod downloaded the file" and cannot determine the person accountable for the business action.

This scenario shows that **identity** in a secure architecture is not merely a username, email, or token. Identity design must answer: **who or what is acting; what evidence verifies the identity; what scope the identity belongs to; on whose behalf it is acting; what permissions may be used; and how the system reacts when identity or permissions change**.

The lesson **"What is Identity in Secure Architecture"** belongs to the **Identity design** chapter of the **Secure Design Principles** module. Its goal is to establish a clear identity model to apply **least privilege, secure defaults, defense in depth, and fail secure**, identify **trust boundaries**, reduce impersonation risks, and evaluate architecture before implementation.

After this lesson, learners will be able to:

1. Distinguish between **identity, identifier, principal, credential, claim, authentication, authorization, session**, and **capability**.
2. Identify identities of **humans, workloads, services, devices, partners, tenants, and automated actors**.
3. Determine authoritative sources and trust boundaries when propagating identity across APIs, gateways, queues, workers, and third parties.
4. Design authentication and authorization based on **subject – action – resource – context** instead of trusting an arbitrary role or header.
5. Analyze **federation, delegation, impersonation, identity lifecycle, permission revocation, and auditing**.
6. Write invariants, negative tests, and an ADR for a multi-tenant SaaS system.

## 1. Identity: What Does Identity Represent?

In a software architecture, **identity** is a structured representation of an entity that the system distinguishes when **receiving requests, granting permissions, recording accountability, or communicating**. The entity may be a user, service, workload instance, device, integration, organization, or another non-human actor.

Identity typically exists **within a specific namespace and trust domain**. A user with ID `42` at identity provider X is not automatically user `42` at Y. A service named `payment-worker` in staging is not automatically `payment-worker` in production. Two tenants can share the same username string without being the same subject.

### 1.1. Identity Is Not Just an Identifier String

Values such as email, username, `userId`, or certificate subject can **help reference** an identity; they do not by themselves prove that the request sender actually owns or is authorized to use that identity.

For example:

- A client sends JSON containing `userId = admin-1`: that is **an assertion/claim**, not yet authentication.
- A browser carries a server-verified session cookie: the system can establish an **authenticated principal** according to session policy.
- A workload presents a certificate issued by a trusted internal CA and passes identity checks: the receiver can verify the **workload principal**.
- A valid support employee invokes a feature to view a customer's invoice: the **support employee** has been authenticated, but the system still needs to decide **whether they are permitted to view that specific invoice**.

**Core point:** identity is the foundation for security decisions, not a replacement for security decisions.

### 1.2. Identity Is a Trust Relationship

An architecture should specify which party **issues/verifies an identity**, which party **trusts that assertion**, and under what conditions. "User is logged in" is not detailed enough if an API accepts tokens from multiple issuers, a gateway can be bypassed, or a worker consumes messages from multiple producers.

## 2. Terminology to Distinguish

| Term | Meaning | Example | Do Not Confuse With |
|---|---|---|---|
| **Identity** | Representation of an entity within a trust domain. | Employee A's account, service `report-worker-prod`. | Permission to operate on all assets. |
| **Identifier (ID)** | Value referencing an entity within a namespace. | `issuer + subject`, workload ID. | Proof that the caller is that entity. |
| **Principal** | Identity used by the system as the subject in a security context. | User principal of a request; service principal of a worker. | Self-declared `userId` string from a body. |
| **Credential** | Material/evidence supporting authentication. | Passkey, certificate/private key, session token. | The entire identity or full authorization. |
| **Claim/attribute** | Assertion about a subject or context. | `role`, `email_verified`, tenant membership. | Permanent truth or always-fresh data. |
| **Authentication (AuthN)** | Verifying identity via the chosen mechanism. | Verifying a session, certificate, or token. | Permission to read an invoice belonging to another tenant. |
| **Authorization (AuthZ)** | Deciding who may perform which action on which resource. | A is permitted to download report `A-17`. | Only checking whether the user is logged in. |
| **Session** | Authenticated interaction state within a scope and time window. | Browser session cookie. | The durable identity of a person. |
| **Capability** | Operation permission represented by an object/credential usable within a scope. | File download URL with TTL, scoped API token. | Identity of the holder of the capability. |
| **Delegation** | Granting bounded authority for one party to act on behalf of another. | Worker is permitted to export for an approved job. | Handing over all of the user's credentials. |
| **Impersonation** | A principal acting under another's identity/context via an authorized mechanism. | Customer support workflow with clear audit. | Modifying an `X-User-Id` header directly. |

### 2.1. Distinguishing "Who Is Executing" and "Who Is Requesting"

In a distributed system, the **actor/requester** may be user A, while the **executor** is worker W. The fact that W has technical permission to read the database only reflects W's capability; **it does not prove A's request is authorized**. Both identities must be preserved in design, decisions, and auditing.

### 2.2. One Person Can Have Multiple Principals

A person may use a personal account, a privileged administrative account, and identities across multiple organizations. They should not be automatically merged into one solely because their email matches. The architecture must describe how **account linking** is performed with verification, scope limits, and audit trails when switching roles.

## 3. Types of Identity in Secure Architecture

| Type | Entity | Common Verification | Design Risks |
|---|---|---|---|
| **Human identity** | Employee, customer, admin, support. | IdP/session, MFA/passkey. | Account takeover, overly broad roles, tenant confusion. |
| **Workload/service identity** | API, worker, job, function, pod. | mTLS certificate, workload token, platform identity. | Shared secrets/roles, service spoofing, lateral movement. |
| **Machine/device identity** | Managed admin device, IoT, dedicated client host. | Device certificate/key, endpoint management. | Compromised device, over-trusting attestation. |
| **Application/client identity** | OAuth client, integration app, plugin installation. | Client credentials, certificate, and registration. | Confusing client identity with end-user authorization. |
| **Organization/tenant identity** | Enterprise customer, data and policy scope. | Directory, tenant registry, federation relationship. | Cross-tenant permission mixing; wrong issuer/domain mapping. |
| **Automation/bot identity** | Scheduled job, agent, CI/CD pipeline. | Workload identity, job-specific credential. | Bots using user accounts or long-lived admin privileges. |
| **External partner identity** | Payment provider, webhook sender, B2B API caller. | Signed webhook, mTLS, scoped credential. | Treating sender authenticity as proof of business validity. |

### 3.1. Do Not Call Everything Non-Human a "Generic Service Account"

Each type has distinct requirements for scope, lifecycle, and ownership. A CI job deploying to production should not use the same credential as a report-reading worker. A plugin installed by tenant A should not have permissions on tenant B's documents. Narrow task-specific identities reduce the **blast radius** when a credential is exposed.

### 3.2. Production and Staging Identities

Having the same name does not mean equivalent principals. Environments should be separated via issuer, project/account, trust domain, workload identity, or corresponding policy conditions. Staging credentials must not by default invoke production services or production KMS keys.

## 4. Why Is Identity the Foundation of Security Decisions?

A design may encrypt transport well yet not know **who** is making the request. A design may know `userId` yet not know **what is permitted**. A design may have the right policy yet have the worker ignore the original actor at execution time.

Identity supports multiple goals:

- **Authentication:** detecting a spoofed caller.
- **Authorization:** binding permissions to a subject within a tenant/resource scope.
- **Least privilege:** granting the right capability to the right principal.
- **Segregation of duties:** separating requester, approver, and executor.
- **Audit/accountability:** linking requester, approver, executor, and outcome.
- **Revocation:** halting or restricting use of a credential or permission.
- **Trust boundaries:** identifying when an identity assertion crosses into another domain.
- **Incident containment:** knowing which credential/identity to disable or rotate upon compromise.

**Without a clear identity model, many other controls can only operate on untrusted character strings.**

### 4.1. Core Model for Every Action

~~~text
Verified subject
  + Requested action
  + Authoritative resource information
  + Context and constraints
  + Policy decision
  -> Enforcement at the point of side effect

Example:
  subject = (issuer=corp-idp, sub=user-A)
  action = invoice.downloadPdf
  resource = (invoice=B-93, tenant=B, version=7)
  context = (activeTenant=A, session strength=MFA, request time=...)
  decision = DENY
  enforcement = do not serve file, do not issue URL, do not create export
~~~

Every component must have an **authoritative source**. If `activeTenant` is taken solely from the client body, the outcome can be wrong even when the policy engine has no bugs.

## 5. Identity Model: Identifiers, Namespaces, and Stability

A common mistake is using email or username as a global security key. Emails can change, be recycled, be reassigned, differ across systems, or be issued by IdPs under different policies.

### 5.1. Identity Keys Need Explicit Scope

With a trusted issuer, the pair **(issuer, subject)** is usually preferable to email as a stable reference to a principal issued by that issuer, depending on the contract and identity linking mechanism. In multi-tenant SaaS, a **tenant membership ID or account link ID** may also be needed to distinguish roles and scope.

~~~json
{
  "identityKey": {
    "issuer": "https://idp.example.test",
    "subject": "opaque-subject-704"
  },
  "accountLinkId": "acct-link-29",
  "activeTenantId": "tenant-a",
  "roleAssignmentsVersion": 18
}
~~~

This is an illustrative structure, **not a mandatory standard token**. `activeTenantId` must be determined from a valid selection and authoritative membership, not by blindly trusting a client-supplied parameter.

### 5.2. System Identity and Business Identity

- **External identity:** account at a partner IdP.
- **Local account identity:** user record managed by the SaaS.
- **Tenant membership:** relationship between an account and a tenant along with organization-scoped roles.
- **Application principal:** normalized authenticated context for services to process a request.

Mapping across layers must have a **secure linking/unlinking workflow**, never auto-merging solely because two emails match.

### 5.3. Reference IDs Are Not Secrets by Themselves

`userId`, `jobId`, or `tenantId` may be known in advance or guessed. Do not treat a long or hard-to-guess object ID as a substitute for authorization. Using a **bearer capability** such as a presigned URL is different: possession can grant bounded access, so its scope, TTL, and forwarding risk must be managed.

## 6. Authentication: What Evidence Verifies a Principal?

Authentication turns an identity assertion into **context that the receiver can trust at a defined assurance level**. The quality of the result depends on the credential, verification process, device, timing, and risk.

### 6.1. Common Factors

- **Something you know:** password or memorized secret.
- **Something you have:** hardware key, passkey, authenticator, or key-holding device.
- **Something you are:** biometric characteristic used in an appropriate mechanism.

Multi-factor authentication (MFA) can improve resistance to account takeover, though not all MFA methods provide the same level of phishing resistance. **Passkeys/FIDO2 or authentication mechanisms bound to origin and asymmetric keys**, when properly implemented, can resist certain phishing attacks better than OTPs that are easily relayed.

### 6.2. Strong Authentication Does Not Grant Broader Permissions

A user who passes MFA is still restricted to resources within their permissions. An admin account using MFA can still abuse privileges without approval workflows, least privilege, and auditing.

### 6.3. Identity Proofing Differs from Login

**Identity proofing** is the process of establishing/verifying a person's identifying information when creating or recovering an identity, depending on the assurance level. **Authentication** only checks that the current caller satisfies an accepted login mechanism. An account logging in with a passkey does not automatically mean legal identity or enterprise role has been absolutely verified.

### 6.4. Recovery Is a Sensitive Login Path

Password reset, MFA recovery, email change, IdP linking, or device transfer flows can be weaker than normal login. Reviews must determine who can trigger them, what evidence is required, link TTL, takeover controls, notifications, and audit logging.

## 7. Session Identity on Web and Mobile

When a user logs in, the system typically establishes a **session** or issues tokens with a defined lifecycle. A session is not "the user's name" but evidence of authenticated state within a context.

### 7.1. Cookie Sessions

A browser design can use session cookies with appropriate attributes:

- **Secure:** restricts the cookie to HTTPS connections.
- **HttpOnly:** restricts JavaScript access to the cookie.
- **SameSite:** helps mitigate certain cross-site request scenarios.
- **Appropriate domain/path scope:** avoid issuing cookies to unnecessary domains or subdomains.
- **Session lifecycle:** idle timeout, absolute timeout, logout, rotation upon privilege change, and revocation capability.
- **CSRF/XSS defenses:** cookie flags do not replace comprehensive CSRF or XSS protections.

Do not store raw session tokens in URLs, logs, crash reports, or analytics. A stolen session lets an attacker use the identity without knowing the password.

### 7.2. When a User Switches Tenants or Elevates Privileges

User A's session may validly belong to tenants A and B, but the **active tenant** must be checked against membership and the operation. Do not allow a `tenantId` parameter or subdomain to automatically turn into permissions. When transitioning to sensitive operations, **step-up authentication** or policy-based approval may be required rather than issuing a long-lived admin session.

### 7.3. Do Not Use Browser Sessions as Credentials for Every Backend

In distributed systems, forwarding a user's session cookie to queues/workers or partners creates credential exposure risks and audience misuse. Workers need **their own workload identity** together with server-verified requester context, or a properly scoped delegation mechanism.

## 8. Token Identity: OAuth, OpenID Connect, and Claim Verification

In an API ecosystem, there may be access tokens, ID tokens, refresh tokens, and other credentials. **Each type has a different purpose and audience**.

### 8.1. Roles of OAuth 2.0 and OpenID Connect

- **OAuth 2.0** is a delegated limited-access framework; an access token represents authorization for a resource server according to the authorization server's model.
- **OpenID Connect (OIDC)** adds a user authentication layer on top of OAuth 2.0, where the ID token conveys authentication information to the client under the OIDC contract.
- **Access tokens** are intended for APIs/resource servers within the issued scope; they may be opaque or another format depending on the system.
- **ID tokens** should not be accepted by a resource API as access tokens merely because they are JWTs containing a `sub` field.
- **Refresh tokens** are sensitive credentials for obtaining new tokens per policy; do not place them in logs, events, or URLs.

### 8.2. Conceptual Claims Example

~~~json
{
  "iss": "https://idp.example.test",
  "sub": "opaque-user-704",
  "aud": "invoice-api",
  "exp": 1800000000,
  "iat": 1799996400,
  "scope": "invoice:read",
  "tenant_hint": "tenant-a"
}
~~~

This example **only illustrates field meanings** and does not assert that the token is currently valid. `tenant_hint` is an informational hint, not a substitute for authoritative membership/ownership. Nor does `scope = invoice:read` **allow reading all invoices across all tenants**.

### 8.3. Token Verification Is a Security Boundary

The receiver must verify according to **its own protocol, issuer, and trust configuration**:

1. Accepted token source and token type.
2. Signature or appropriate introspection; do not accept arbitrary attacker-chosen algorithms.
3. Issuer matching the configured trusted domain.
4. Audience including the receiving resource API.
5. Expiry, not-before, and time conditions with bounded clock skew.
6. Scopes/claims mapped to permissions for the right operation.
7. Verification keys sourced from a trusted configured JWKS/trust anchor with safe rotation/caching.
8. Token revocation, account disablement, and freshness policies.
9. Resource, tenant, and state authorization **after** the token is authenticated.

Never interpret a base64-decoded JWT payload as authenticated information **before** verifying the token's validity and origin.

### 8.4. Never Let a Token Choose Its Own Verification Method

A dangerous flaw is trusting token headers to freely choose the key download URL, issuer, or algorithm. Implementations should use an **allowlist configuring issuers, token types, algorithms, and key sources** appropriate to the library; never use untrusted token content to route to arbitrary keys or endpoints.

## 9. Workload Identity: Non-Human Identity

A service receiving a request often needs to know **exactly which service is calling**, independent of the originating user.

For example, `report-api-prod` calls `export-worker-prod`; the worker calls the DB. If all workloads share one admin API key, compromising a single service can impact the entire system.

### 9.1. Ways to Establish Workload Identity

Depending on the platform and threat model:

- Certificate and private key bound to the service/workload, verified via mTLS.
- Platform-issued workload identity (for example, via a controlled metadata/identity provider).
- Short-lived workload tokens with appropriate issuer/audience/scope.
- Dedicated service accounts and roles per workload.
- A workload identity framework such as SPIFFE/SPIRE where applicable, with appropriate trust domains and issuance policies.

**A service name in a header is not a verified workload identity.** Nor does a TLS connection with a valid server certificate automatically authenticate the client without a client authentication mechanism.

### 9.2. Each Workload Needs Task-Scoped Permissions

| Workload | Task | Permissions to Scope | Should Not Have by Default |
|---|---|---|---|
| `report-api` | Authenticate users, create export jobs. | Metadata, scoped job/outbox write access. | Directly signing transactions or reading payment KMS keys. |
| `export-worker` | Read approved jobs and generate files. | Domain-scoped DB read, output storage under designated prefix. | DB superuser or modifying user roles. |
| `webhook-receiver` | Verify partner events. | Access to event registry/status. | Granting itself admin privileges on callers. |
| `payment-signer` | Sign approved instructions. | KMS Sign on assigned key, business validation. | KMS Decrypt for all keys or IAM modification rights. |
| `audit-writer` | Write audit events. | Schema-constrained append. | Deleting logs or backups. |
| `CI deployer` | Deploy predefined scope. | Deploy permissions scoped to environment/application. | Changing trust roots or granting itself cloud-admin. |

### 9.3. Static Credentials vs. Short-Lived Identities

Long-lived shared static credentials increase the risk of being copied into images, repositories, logs, or developer machines. Short-lived identities reduce the window of abuse and facilitate rotation, but do not by themselves eliminate the risk of a token being stolen while still valid. They must be combined with **scope, audience, runtime permissions, and revocation/containment capabilities**.

## 10. Identity at Trust Boundaries: A Different Hop, a Different Assertion

Distributed systems typically have multiple boundaries:

~~~mermaid
flowchart LR
    U["Human user A"]
    B["Browser / client"]
    G["Gateway: verify session/token"]
    API["Invoice API: PEP"]
    POL["Policy decision"]
    Q["Queue: authenticated producer"]
    W["Worker: workload identity W"]
    DB[("Multi-tenant DB with scoped role")]
    ST[("Private object storage")]
    U --> B
    B -->|"B1: token + invoiceId"| G
    G -->|"B2: trusted principal context"| API
    API -->|"actor, action, resource"| POL
    API -->|"B3: approved job reference"| Q
    Q -->|"B4: delivery + jobId"| W
    W -->|"B5: workload auth + scoped query"| DB
    W -->|"B6: output write"| ST
~~~

**Each boundary asks a different question:**

- **B1:** Does the browser present valid login evidence? Who controls the `invoiceId` input?
- **B2:** Does the backend receive gateway-verified identity context or merely accept a spoofable `userId` header?
- **B3:** Is user A authorized to create a job for that specific invoice/resource?
- **B4:** Does the consumer trust that the message came from the right producer, and is the job still existent/valid?
- **B5:** Which tables/tenants is worker W allowed to query? Were user A's permissions properly checked?
- **B6:** Which job/tenant does the output file belong to, who may download it, and when?

### 10.1. Do Not Pass "Trust" Intact Across Multiple Hops

Gateway authentication of the user does not make the entire JSON body trustworthy. Queue authentication of the producer does not prove `approved=true` in the payload is a genuine approval. DB acceptance of the workload identity does not prove every query targets resources the user is authorized to access.

### 10.2. Identity Boundaries Do Not Always Align with Process Boundaries

A monolith may handle both user identities and privileged system operations, so logical enforcement boundaries are still required. Conversely, two separate microservices sharing the same admin credential may fail to establish a **real privilege boundary**.

## 11. Multi-Tenancy: Identity and Membership Are Not the Same

Multi-tenant SaaS must clearly distinguish:

1. **User identity:** which user or account is accessing?
2. **Tenant identity:** which organization/data scope is involved?
3. **Membership:** does this user have a valid association with that tenant?
4. **Role within the tenant:** what permissions is the user assigned in the target organization?
5. **Resource ownership:** which tenant/owner does the actual object belong to?
6. **Action:** do read, export, approve, share, and delete carry distinct permissions?

Never equate "user A belongs to tenant A" with "user A can view all objects in A", much less with "user A has permissions in B".

### 11.1. An Authorization Decision Example

~~~text
User identity:
  issuer = corporate-idp
  subject = employee-42

Local account:
  account = acct-73

Membership:
  acct-73 in tenant-A: role = report-reader
  acct-73 in tenant-B: no membership

Requested action:
  export invoice B-93 owned by tenant-B

Result:
  DENY, even though the user is logged in and knows the exact invoiceId.
~~~

### 11.2. Email Domains Do Not Automatically Prove Membership

Do not automatically place a user into a tenant whose email domain matches a company domain without properly designed domain verification, federation mapping, and account linking workflows. An email might be an alias, an invited external customer, or an account that changed organizations.

### 11.3. Tenant in DB and Cache

Tenant identity must have a consistent trusted source throughout: resource metadata from the DB, membership from an authoritative store, and verified request context. DB roles/RLS, query constraints, cache keys, and object storage policies must be evaluated against the **actual tenant**. Do not rely on a client-declared `tenantId` as sole proof.

## 12. Identity- and Policy-Based Authorization

**Authentication** confirms the caller's identity; **authorization** decides whether a specific action is permitted. This separation of responsibilities must be clear in the architecture.

### 12.1. RBAC, ABAC, and ReBAC

- **RBAC:** permissions by role, e.g., `report-admin`.
- **ABAC:** permissions based on trusted attributes, e.g., department, contract status, MFA assurance level.
- **ReBAC:** permissions based on user–resource relationships, e.g., owner/editor of a document.

A system can combine all three. **A role is a contextual attribute of an identity**, not a permanent capability valid on every resource.

### 12.2. PDP, PEP, and Attribute Sources

- **PDP (Policy Decision Point):** evaluates subject/action/resource/context and returns a decision.
- **PEP (Policy Enforcement Point):** blocks or allows side effects according to a valid decision.
- **PIP (Policy Information Point):** trusted attribute sources such as roles, memberships, owners, and state.
- **PAP (Policy Administration Point):** where policies are administered, reviewed, and deployed.

These can be modules within one service or a distributed system. **Separating decision from enforcement does not mean the PEP may bypass decisions when the PDP fails**.

### 12.3. Trusted vs. Untrusted Attributes

| Attribute | Authoritative Source | Insufficient Assertion |
|---|---|---|
| `subjectId` | Verified token/session and trusted mapping. | Body `userId` or arbitrary header. |
| `activeTenant` | Membership and server-verified selection. | Query `tenant=admin`. |
| `resourceTenant/owner` | Authoritative DB metadata. | `resourceOwner` in payload. |
| `approval state` | Workflow/transaction record. | `approved=true` in queue. |
| `workload service` | Platform identity/mTLS per policy. | `serviceName="payment-signer"`. |
| `role/group` | Directory/role store or valid claim per policy. | `isAdmin=true` from client. |
| `authorization decision` | Trusted PDP/contract bound to the request. | JSON `effect=ALLOW` sent by caller. |

## 13. Designing Tamper-Resistant Principal Context

A well-designed API normalizes verified identity before entering business logic, though **programming-language types do not by themselves prove trust provenance**.

### 13.1. Anti-Pattern: Headers as Identity

~~~typescript
// INSECURE: skips authentication and header provenance.
async function exportReport(req: HttpRequest) {
  return reportService.export({
    userId: req.headers["x-user-id"],
    tenantId: req.headers["x-tenant-id"],
    reportId: req.params.reportId
  });
}
~~~

If a backend can be called directly or the gateway fails to strip spoofed headers, users can claim to be another user or tenant.

### 13.2. Context with Provenance

~~~typescript
type VerifiedPrincipal = Readonly<{
  issuer: string;
  subject: string;
  accountId: string;
  sessionId: string;
  activeTenantId: string;
  authnMethods: readonly string[];
}>;

type ReportAction = "report.read" | "report.export";

async function requestReport(
  principal: VerifiedPrincipal,
  action: ReportAction,
  reportId: string
) {
  // principal may only be constructed by the server-side authentication boundary;
  // reportId comes from the caller and must still be treated as untrusted input.
  const resource = await reportRepo.getAuthorizationMetadata(reportId);
  if (!resource) return { status: 404 };

  const result = await authorization.evaluate({
    subject: { issuer: principal.issuer, id: principal.subject },
    accountId: principal.accountId,
    action,
    resource: {
      id: resource.id,
      tenantId: resource.tenantId,
      ownerId: resource.ownerId,
      version: resource.version
    },
    context: { activeTenantId: principal.activeTenantId }
  });

  if (result.effect === "DENY") return { status: 404 };
  if (result.effect !== "ALLOW") return { status: 503 };

  return reportService.performWithinDecision(principal, resource, result);
}
~~~

**This is illustrative code, not a production implementation.** Inputs, claims, issuer/audience, obligations, exceptions, post-race rechecks, data-plane permissions, and how `result` binds to the actual operation all require verification. An object matching the `VerifiedPrincipal` shape cannot be treated as "verified" if a caller can instantiate it via JSON.

### 13.3. Separating Requester and Executor in the Contract

For async jobs, the operation needs at least two distinct references:

~~~json
{
  "jobId": "export-172",
  "requestedBy": {
    "issuer": "https://idp.example.test",
    "subject": "user-A",
    "accountId": "acct-A"
  },
  "executorWorkload": "export-worker-prod",
  "resource": {
    "kind": "report",
    "id": "A-17",
    "tenantId": "tenant-A",
    "version": 4
  },
  "action": "report.export",
  "expiresAt": "2026-12-03T07:00:00Z"
}
~~~

This is a server-managed record model; placing the whole structure in a queue message editable by any producer is not recommended. **The validity of the record depends on its authoritative source, write permissions, version, expiry, and how the worker verifies it**.

## 14. Identity Propagation Across Gateways and Service-to-Service Calls

When service A calls service B, distinguish:

- **Transport identity:** service A owns the connection's certificate/workload credential.
- **End-user identity:** user U logged in and initiated the original request.
- **Delegated authority:** bounded authority A may exercise on U's behalf when calling B.
- **Execution identity:** B runs under its own service principal.
- **Business authorization:** whether B is permitted to perform the action on this resource.

An `X-User-Id: U` string does not prove delegation. If trusted proxy headers are used, ensure only trusted proxies can set them, ingress strips client-supplied values, the channel to the backend is protected, and there is no bypass path around policy.

### 14.1. Ways to Propagate Context

- API B independently verifies an access token whose audience is B and whose scope matches.
- A uses an IdP-issued token exchange/delegation mechanism binding subject, actor, audience, and scope per protocol.
- A calls B with workload identity; B fetches the server-side approved job/resource context and evaluates the requester's permissions under policy.
- A gateway constructs an authenticated context trusted by the backend over a well-designed protected channel.

Each approach has tradeoffs in revocability, latency, permission scope, and auditing. **Do not forward refresh tokens or broad user bearer credentials to every downstream service for convenience.**

### 14.2. Confused Deputy

If B has permission to read all tenants and A can ask B to read any `reportId` via a self-declared `userId` header, B is using its own privileges to act beyond the caller's authority. That is an example of **confused deputy**. Cut off this path using **actor/resource authorization, narrow delegation, and least-privilege IAM**.

## 15. Delegation, Impersonation, and Account Switching

### 15.1. Valid Delegation Needs Scope

A user authorizing a worker to generate a report on their behalf does not need to hand over a password or session cookie. The system can store an **approved job** containing requester, action, resource, tenant, allowed fields, expiry, and policy version; the worker uses its own identity to execute within that scope.

Delegation must answer:

1. Who grants the authority and with what evidence?
2. Who receives the authority, for what purpose, and for which actions?
3. Which resources/tenants are permitted?
4. Are there expiry, revocation, and usage limits?
5. When the requester loses permissions, does the job continue or stop?
6. How does auditing record both the requester and the executor?

### 15.2. Customer Support Impersonation

A support tool may let an approved employee view a customer's session to troubleshoot an issue. If an operator is simply allowed to swap cookies or `X-User-Id`, the system loses track of **who actually performed the action**.

A safe design requires:

- Specific approval and support scope, potentially requiring additional consent/approval.
- Distinct identity of the operator and identity of the supported user.
- Narrow permissions, short TTL, restrictions on sensitive actions like payments or PII exports.
- Audit logs capturing actor, represented subject, reason, and outcome.
- A clear way to exit impersonation without lingering as a hidden admin session.
- Never skipping resource authorization checks just because support mode is active.

### 15.3. Break-Glass Is Not an Invisible Policy Bypass

Emergencies may require privileged accounts, but they must have an owner, activation conditions, time limits, appropriate MFA/approvals, independent auditing, and post-incident review. A `forceAdmin=true` flag in a request or easily modified environment variable is not a secure break-glass design.

## 16. Federation and B2B Identity

In enterprise environments, users may log in through their own organization's IdP. The SaaS system acts as a **relying party/service provider** for identity assertions configured as accepted.

### 16.1. The Core Problem Is Trust Mapping

You must know:

- Which IdP/issuer is trusted for which tenant?
- Which user subject maps to which internal account?
- Which roles or groups is the IdP authorized to assert?
- When a user is removed from the IdP, how are sessions and local accounts handled?
- Who is allowed to configure federation, rotate signing keys, and edit domains and mappings?
- Does the design prevent accidental user merging via email or domain?

### 16.2. Federation Does Not Automatically Make Tenant Authorization Correct

An IdP confirming that user B is an employee of company X does not automatically grant user B permission to read all records of X. The SaaS still needs resource permissions, tenant-specific roles, and business policies. If the IdP sends groups/roles, you must define **which claims are trusted, their scope, and freshness**; never treat arbitrary claims as platform-wide admin privileges.

### 16.3. Provisioning and Deprovisioning

Account/group management processes such as directory/SCIM provisioning can help synchronize lifecycles, yet still require monitoring for latency, conflicts, and sync failures. Do not assume "disabling a user in the IdP immediately invalidates every issued access token, session, and job" unless the system explicitly implements that behavior.

## 17. Identity in Queues, Workers, and Asynchronous Workflows

A message emitted after a user logs in may be processed **at a different time and under a different identity**.

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Report API / PEP
    participant REG as Job registry
    participant Q as Broker
    participant W as Export worker
    participant P as Policy/State
    participant DB as Database

    U->>API: Request export A-17
    API->>P: Authorize actor, action, report
    P-->>API: ALLOW
    API->>REG: Persist requester + approved scope + expiry
    REG-->>Q: Event with jobId
    Q-->>W: Deliver jobId
    W->>REG: Load server-controlled job state
    W->>P: Revalidate execution policy/state as required
    P-->>W: ALLOW / DENY / ERROR
    alt valid approval and state
      W->>DB: Scoped query as worker identity
    else invalid or indeterminate
      W-->>Q: Reject or bounded retry
    end
~~~

### 17.1. Which Entity Holds Permissions?

- **User principal:** authorized to request exporting document `A-17`.
- **API workload principal:** authorized to create verified jobs and publish to the right topic.
- **Broker producer identity:** authorized to publish, but does not by itself prove business validity of the job.
- **Worker principal:** authorized to run the exporter with a restricted DB role.
- **Consumer business context:** server-recorded job with requester/resource/tenant/version that remains valid.
- **Downloader principal:** may need to be checked **again** when downloading the result.

### 17.2. Do Not Trust Identity Embedded in a Producer-Controlled Payload

~~~json
{
  "jobId": "export-172",
  "userId": "admin-1",
  "tenantId": "tenant-B",
  "approved": true
}
~~~

If the worker reads `userId`/`tenantId`/`approved` from this JSON and executes with admin credentials, any producer allowed to enqueue can spoof business authority. Use a server-side job registry and verify provenance, state, resource, action, and version. The fewer sensitive credentials a message holds, the easier it is to control exposure.

### 17.3. Retries/Replays and Changing Permissions

A job permitted at creation time may no longer be permitted at execution time. The system must define a **time-validity policy**: is the job a standalone grant with an expiry, or must current membership be rechecked? Are current permissions checked at download time? Does replaying from a DLQ require fresh approval? Never let an `ALLOW` decision persist indefinitely by default.

## 18. Device Identity and Workload Attestation

Not every identity represents simply a user or a process. Some systems need to distinguish managed devices, trusted hosts, execution environments, or posture states.

### 18.1. What Decisions Can Device Identity Support?

- Does this device have a registered/distinct key in the management system?
- Does the device belong to the organization and remain unrevoked?
- Does a privileged operation require a policy-compliant device?
- Is the client or app running in a permitted environment?

Device certificates or attestation can provide **a form of evidence**, but do not by themselves prove the user is acting legitimately or that the device is uncompromised. They must be evaluated within the threat model and the trustworthiness of the issuing mechanism.

### 18.2. Do Not Treat Client-Declared Environment Info as Trusted Posture

A `deviceTrusted=true` header or `appVersion` in a body has no intrinsic authority. If posture is a critical condition, verify it through an appropriately controlled source while retaining resource and operation authorization.

## 19. Lifecycle: Creating, Granting, Modifying, and Revoking Identity

Identity design does not end at a successful login. An identity has a lifecycle:

~~~mermaid
flowchart LR
    A["Register / proof / provision"]
    B["Activate and assign minimum role"]
    C["Authenticate / use"]
    D["Review / change scope"]
    E["Suspend / disable"]
    F["Revoke tokens, sessions, grants"]
    G["Retire / archive with retention policy"]
    A --> B --> C --> D
    D --> C
    C --> E --> F --> G
~~~

### 19.1. Events That Can Change Permissions

- An employee leaves the company or transfers departments.
- A user leaves a tenant or is removed from a group.
- A device, passkey, or certificate is lost or compromised.
- A service changes responsibility or splits into two workloads.
- A plugin is uninstalled or changes publisher.
- A partner rotates signing keys or ends its contract.
- A resource changes owner, tenant, state, or classification.
- An application changes issuer, audience, or token policy.

### 19.2. Revocation Is Not a Single Operation

Distinguish between **disabling an account, revoking sessions, revoking refresh tokens, access token expiration, invalidating authorization caches, stopping jobs, revoking capability URLs, and rotating workload credentials**. One action may not immediately trigger the others.

For instance, a short-lived self-contained access token may still be accepted by a resource server until expiration unless an additional revocation check exists; a presigned URL may remain downloadable until expiry; an approved export job may run under its own policy. These boundaries must be **explicitly documented and tested**.

### 19.3. JIT/JEA and Ephemeral Privileges

For admins or rare operations, consider **just-in-time** (granted when needed) and **just-enough access** (scoped to the task), with expiry, approval, and audit. Do not leave emergency accounts with permanent privileges merely because they are rarely used.

## 20. Identity and Trust in Policy/Administration

Someone with permission to edit **role mappings, issuer allowlists, signing key trust, PAP policies, or CI/CD deployer roles** can indirectly alter who is treated as whom.

### 20.1. Privilege Escalation Paths Through the Control Plane

For example, a developer without direct permission to read production data who can deploy arbitrary code into a service holding a production DB token gains significant indirect access. A non-admin user able to edit a policy mapping a reader role to admin can likewise elevate privileges.

Therefore, review:

1. Who can add an IdP or change issuers/trust roots?
2. Who can modify role mappings or group-to-admin bindings?
3. Who can issue or export workload certificates/keys?
4. Who can change KMS grants and service IAM roles?
5. Who can deploy identity verifiers or authorization middleware?
6. Who can delete audit logs, revoke history, or disable alerts?
7. What are the separation of duties and change approval policies?

**Identity security also depends on the identities of those who administer the identity system.**

### 20.2. Restricting Bootstrap Trust

During system initialization, high-privilege accounts or keys may be needed. They require dedicated storage/access mechanisms, tight control over who holds them, purpose-based splitting, and rotation/recovery plans. Do not leave bootstrap credentials in source code or container images and continue using them as a production superuser.

## 21. Privacy: Identity Does Not Mean Broadcasting Identifying Data

Identity supports authentication and auditing, yet also risks generating **personal data** beyond what is needed.

- Do not log access tokens, refresh tokens, session cookies, or raw PII unnecessarily.
- Store only identifiers and metadata sufficient for incident investigation; protect mappings to real identities.
- Restrict who can view per-user/per-tenant activity history and enforce appropriate retention.
- Avoid using emails as metric labels or public correlation IDs.
- Do not embed sensitive identity details into long URLs, object keys, or topics read by many consumers.
- When multiple parties/tenants exist, consider scoped identifiers and reducing unintended cross-context linkability as product requirements dictate.

### 21.1. Audits Should Record Actor and Executor, Not Credentials

An illustrative record:

~~~json
{
  "eventType": "REPORT_EXPORT",
  "requestId": "req-732",
  "requester": {
    "identityKey": "trusted-issuer/opaque-user-A",
    "tenantId": "tenant-A"
  },
  "executor": "export-worker-prod",
  "action": "report.export",
  "resourceRef": "report-A-17",
  "decision": "ALLOW",
  "outcome": "COMPLETED"
}
~~~

Production logs may require policy version, timestamps, decision ID, and operation ID, but should not contain plaintext report content or bearer tokens. **Audits are not a store for full business payloads**.

## 22. Fail Secure When Identity or Trust Is Unknown

Failure conditions can tempt a system to pick the "most convenient path" and accidentally open access:

| Situation | Anti-pattern | Appropriate Safe Response |
|---|---|---|
| Token missing issuer or issuer not in allowlist. | Use `sub` and continue. | Do not establish an authenticated principal. |
| Token has wrong audience. | Accept because signature is valid. | Reject the token at that resource API. |
| JWT/JWKS validation error. | Decode claims without verifying. | Grant no permissions; handle transient error as needed. |
| Gateway does not forward user context. | Default to system/admin user. | Do not execute protected actions. |
| Tenant membership not found. | Choose a default `all` tenant. | Do not guess permissions; deny/fail safely. |
| PDP timeout. | `ALLOW` to preserve uptime. | No protected side effects without a valid `ALLOW`. |
| Workload certificate expired. | Skip peer verification or switch to plaintext. | Do not trust unverified channel; restore valid identity. |
| Job requester revoked. | Assume all old jobs run indefinitely. | Apply the published point-in-time/grant policy. |
| Signed callback with wrong account mapping. | Trust tenant in payload. | Block unauthorized side effects; handle mismatch event. |
| Token/cert rotation fails. | Fall back indefinitely to static admin credential. | Approved recovery path with narrow scope and audit. |
| Session state leaks across two requests. | Reuse previous principal. | Request isolation, reset context, deny when identity is missing. |

**Fail secure** does not necessarily require taking the entire product offline: public pages or identity-independent tasks may continue running. However, the system must not grant access to private data when it cannot verify the right principal or decision.

## 23. Case Study: Identity Design for Multi-Tenant Reporting SaaS

Suppose a product has:

- Tenant A and tenant B, each with its own employees and roles.
- User Alice in A, permitted only to read/export certain reports.
- User Bob in B, permitted to create and share B's reports.
- API Gateway authenticating OIDC, Report API handling requests.
- Queue and Export Worker generating CSV/PDF, storing results in private object storage.
- Payment provider sending payment confirmation webhooks.
- Support operator with a bounded support workflow.
- CI/CD deploying the system and a PDF-processing plugin.

### 23.1. Weak Design

~~~mermaid
flowchart TD
    U["User A"]
    GW["Gateway: any valid JWT"]
    API["Report API trusts X-User-Id / X-Tenant"]
    Q["Shared queue with userId and approved flag"]
    W["Export worker uses shared admin service account"]
    DB[("DB all tenants")]
    S[("Shared bucket and long-lived URLs")]
    U --> GW --> API --> Q --> W
    W --> DB
    W --> S
~~~

Dangerous assumptions:

1. Gateway accepts tokens merely because they decode or have a valid signature without checking issuer/audience.
2. API trusts client-settable `userId`/`tenantId` headers.
3. Queue carries `approved=true` and the worker treats it as authorization.
4. Worker runs with a DB superuser shared with the payment service.
5. Exported files are downloaded by object ID/link unbound to job ownership.
6. Audit logs only record the worker name, losing the requester.
7. A user is disabled, yet old jobs/tokens/URLs lack expiration or revocation policies.

### 23.2. Clear Identity Architecture

~~~mermaid
flowchart TD
    USER["Human user"]
    PARTNER["External partner"]
    subgraph EDGE["B1: public → authenticated ingress"]
      GW["Gateway: configured issuer/audience validation"]
      WEB["Webhook receiver: trusted partner proof"]
    end
    subgraph APP["B2: identity and business authorization"]
      API["Report API: verified principal + PEP"]
      POL["Policy/PIP: tenant membership and resource ownership"]
      JOB[("Approved job registry + outbox")]
      DOWN["Download broker: current actor and job policy"]
    end
    subgraph EXEC["B3: workload identity and async"]
      Q["Broker: producer/consumer ACL"]
      W["Export worker: distinct scoped identity"]
    end
    subgraph DATA["B4: data plane isolation"]
      DB[("Tenant-scoped database access")]
      OUT[("Private output storage")]
    end
    SUPPORT["Support: audited delegated workflow"]
    AUD[("Audit: actor + executor + outcome")]
    USER -->|"session/access token"| GW
    GW --> API
    API --> POL
    API --> JOB
    JOB --> Q
    Q --> W
    W --> JOB
    W --> POL
    W --> DB
    W --> OUT
    USER --> DOWN
    DOWN --> POL
    DOWN --> OUT
    PARTNER --> WEB
    WEB --> POL
    SUPPORT --> API
    API --> AUD
    W --> AUD
    DOWN --> AUD
~~~

**This is a responsibility diagram**, not proof that controls are implemented. Every path must be verified against token verifier configuration, service identities, broker ACLs, DB roles, storage IAM, gateway routing, and actual tests.

### 23.3. Step-by-Step Identity Contract

| Stage | Identity to Verify | Permissions to Enforce | Information to Retain |
|---|---|---|---|
| Login | Human user via IdP/session. | Does not auto-grant report permissions. | Issuer, subject, session, and appropriate assurance. |
| API request | User principal + tenant membership. | `report.export` on specific report `A-17`. | Actor, action, resource, decision. |
| Publish job | Report API workload identity. | Permission to create jobs/topics; only approved jobs. | Job ID, requester, scope, version, expiry. |
| Consume job | Export worker identity + provenance. | Permitted to execute job per state/policy. | Executor, original actor, job constraints. |
| DB read | Worker's DB role. | Read exact tenant/report/fields. | Data scope, request/job correlation. |
| File write | Worker's storage IAM. | Write exact private output object. | Tenant/job ownership, TTL/retention. |
| Download | Current downloader principal. | Download job file per policy. | User, job, outcome; do not leak out-of-scope URLs. |
| Webhook | Verified partner/merchant. | Only update payment per mapping/state. | Partner issuer, event ID, account mapping. |
| Support | Operator + represented subject. | Time-bounded special support permissions. | Actor/executor, purpose, approval, audit. |

### 23.4. Time-Based Revocation Policy

Suppose Alice is removed from tenant A at 10:05 after creating a job at 10:00. The architecture must explicitly decide:

- Does the export job stop immediately or finish within the approved scope?
- Who is allowed to download the file at 10:07?
- Can an unexpired API access token still be used if membership has been revoked?
- How long does a previously issued download link remain valid?
- Under what decision does a worker handle a job replayed the next day?
- Which sessions and grants/capabilities can be revoked?

**You cannot conclude "Alice is disabled so all access disappears immediately" without mechanisms for each credential and resource type.**

## 24. Threat Modeling for Identity: STRIDE and Abuse Cases

STRIDE can be used as a checklist of questions, not an exhaustive list of every attack.

| Category | Identity Question | Risk Example |
|---|---|---|
| **Spoofing** | Can a user/service/tenant be spoofed via input or credentials? | Self-declared `X-User-Id`; token with wrong issuer accepted. |
| **Tampering** | Can roles, memberships, approvals, or unverified claims be altered? | Mass assignment `isAdmin`; setting `approved=true` in an event. |
| **Repudiation** | Can the true actor be identified when a worker uses a service account? | Audit logs only record `report-worker-prod`. |
| **Information disclosure** | Can tokens, PII, memberships, or metadata leak via interfaces/logs? | Logging access tokens; exporting the wrong tenant. |
| **Denial of service** | Can identity infrastructure be overloaded? | Login storms, unbounded JWKS fetches, policy timeouts. |
| **Elevation of privilege** | Can a low-privilege caller leverage another service's strong identity? | Generic worker uses DB admin on a self-declared `reportId`. |

### 24.1. Specific Abuse Cases

- A user sends an access token issued for another API to the Invoice API.
- An attacker registers with the same email as an invited user and the system auto-links the accounts.
- User A changes `tenantId` in the query string to download tenant B's file.
- A support operator uses impersonation and erases traces of the real actor.
- A staging workload uses its token/certificate to access production.
- A producer without export permission pushes `approved=true` onto the queue.
- A plugin reads a service token from environment variables and calls KMS Sign.
- A CI/CD role modifies the issuer allowlist to trust an attacker-controlled IdP.
- When the PDP fails, an API falls back to a "system user" to avoid returning 503.
- An access token, session, or presigned URL is written to logs and reused.

### 24.2. Checking Attribute Trustworthiness

For each abuse case, ask: **where is the boundary at which untrusted data gets elevated into effective identity or permissions?** Typically the flaw lies in **mapping, context propagation, or fallback**, rather than the cryptographic algorithm.

## 25. Identity Design Test Matrix

The test cases below are suggested for authorized environments using dedicated test IdPs, tenants, and credentials. Do not test against real data or others' accounts outside permitted scope.

| ID | Boundary/Scenario | Pass Criteria |
|---|---|---|
| **ID-01** | Client sends `userId`/`admin` in body. | Does not become authenticated principal. |
| **ID-02** | Spoofed `X-User-Id`/`X-Tenant-Id` header sent to gateway/backend. | Client header stripped; backend rejects on direct paths. |
| **ID-03** | Token has valid signature but wrong audience. | API rejects it as an access token for this resource. |
| **ID-04** | Token from untrusted issuer. | No principal created; does not fetch keys from attacker URL. |
| **ID-05** | Expired, not-yet-valid, or wrong token type. | No permission granted for sensitive actions. |
| **ID-06** | JWT with tampered payload/algorithm or wrong key verification. | Unverified claims rejected. |
| **ID-07** | ID token used directly instead of an access token for an API. | API rejects per token contract. |
| **ID-08** | User A knows tenant B's report ID. | Object authorization denies; no data leaked. |
| **ID-09** | User A belongs to tenant but is not assigned the report. | Role/relationship policy denies per object. |
| **ID-10** | Client selects an `activeTenant` without membership. | Tenant switch rejected; session does not gain privileges. |
| **ID-11** | Two issuers share the same `sub`/email. | Account mapping does not conflate identities. |
| **ID-12** | Recovery/reset or IdP linking with duplicate email. | No account takeover without proper proof. |
| **ID-13** | User requests step-up action when session lacks assurance. | Not executed until assurance is elevated. |
| **ID-14** | Session logged out or revoked. | Session unusable per effective policy. |
| **ID-15** | Role/membership revoked while access token is unexpired. | Behavior matches documented freshness/revocation SLA. |
| **ID-16** | Staging service calls production endpoint. | Trust domain/identity policy blocks unauthorized path. |
| **ID-17** | Workload mTLS with certificate for wrong principal. | No operation permissions despite encrypted channel. |
| **ID-18** | Worker attempts to use DB role to read out-of-scope tenant/table. | IAM/DB policy independently blocks. |
| **ID-19** | Low-privilege API sends sensitive command to privileged worker. | Worker rechecks job/actor/resource before side effects. |
| **ID-20** | Producer pushes `approved=true` and `userId=admin` to queue. | Payload does not become proof of authority. |
| **ID-21** | Job replayed after revocation/expiry. | Does not execute outside point-in-time policy. |
| **ID-22** | Worker executes valid job and logs audit. | Audit links requester, executor, resource, outcome. |
| **ID-23** | Support impersonation lacks approval/reason. | Impersonation session not started; refusal audited. |
| **ID-24** | Operator in support mode attempts forbidden action. | Does not exceed scope; real actor audited. |
| **ID-25** | Signed webhook event with wrong tenant/payment mapping. | Does not modify another tenant's assets. |
| **ID-26** | Federation claim `group=admin` from unmapped IdP. | Does not grant platform admin. |
| **ID-27** | User deprovisioned from IdP. | Local membership/session handled per defined policy and latency. |
| **ID-28** | Plugin tries using host token/reading files outside invocation. | Capability broker, runtime identity, and IAM block. |
| **ID-29** | Unauthorized CI deployer edits trust root/issuer or IAM. | Control-plane policy/changelog blocks and audits. |
| **ID-30** | PDP/IdP/JWKS unavailable. | No fail-open; no protected side effects. |
| **ID-31** | Authorization cache from user A used for user B. | No reuse of `ALLOW` across wrong subject/tenant/context. |
| **ID-32** | Tenant A session context persists in connection pool for request B. | No data or permission leakage across requests. |
| **ID-33** | Logs/traces capture request containing sentinel access token. | No raw token/secret logged outside policy. |
| **ID-34** | Capability URL expired or resource changed. | Unusable outside granted scope/TTL. |
| **ID-35** | Valid user calls permitted action on own report. | Good path succeeds; not falsely denied by broken fixtures. |
| **ID-36** | Valid workload processes job with right identity and scope. | Side effect occurs once logically; audit complete. |

### 25.1. Identity Tests Must Look Beyond HTTP Status

An API may return `403` yet previously have enqueued a job, created a file, called KMS, or written to the DB. Check **actual side effects**: records, queues, storage, provider calls, audits, and runtime permissions. A negative test that passes because the worker was not running is a **false PASS**; a positive control test is needed to prove the test environment can actually process a valid job.

### 25.2. Cross-Tenant Test Example

~~~typescript
test("user A cannot export tenant B report via API and worker", async () => {
  const alice = fixtures.verifiedUserOfTenantA;
  const reportB = fixtures.privateReportOfTenantB;

  const response = await api.requestExport(alice, reportB.id);
  expect([403, 404]).toContain(response.status);

  await testHarness.runConsumersToQuiescence();

  expect(await jobs.hasApprovedExport(alice.accountId, reportB.id))
    .toBe(false);
  expect(await outputStorage.hasExportForUnauthorizedRequest(
    alice.accountId, reportB.id
  )).toBe(false);
  expect(await audit.hasUnauthorizedDataAccess(reportB.id))
    .toBe(false);
});
~~~

**Illustrative code:** define corresponding fixtures/helpers and test direct queue publishing as well as worker DB/storage permissions in separate tests. Test values should be synthetic data, not real credentials.

### 25.3. Issuer/Audience Test Example

~~~typescript
test("API rejects valid token with wrong audience", async () => {
  const tokenForDifferentApi = await testIdp.issueAccessToken({
    subject: "user-A",
    audience: "notifications-api",
    scope: "notifications:read"
  });

  const response = await invoiceApi.getInvoice({
    bearerToken: tokenForDifferentApi,
    invoiceId: fixtures.invoiceA.id
  });

  expect(response.status).toBe(401);
  expect(await invoiceStore.wasSensitiveContentReturned()).toBe(false);
});
~~~

In practice, how an API represents status codes depends on the protocol. What must be proven is that **the resource API does not treat a credential issued for another audience as valid**, rather than merely asserting a status code while ignoring side effects.

## 26. Identity Review Checklist at Design Stage

- [ ] Have all **human, workload, device, partner, bot, plugin, and admin** principals been identified?
- [ ] Which issuer/namespace/trust domain does each identity belong to, and does it have a scope-stable ID?
- [ ] Are **identifier, credential, claim, authentication, and authorization** distinguished?
- [ ] Is the AuthN method appropriate for risk, covering MFA/step-up/recovery?
- [ ] Are access tokens/sessions verified for issuer, audience, expiry, type, and key source?
- [ ] Are ID tokens prevented from being misused as API access tokens?
- [ ] Do user/tenant identities come from trusted sources rather than self-declared `X-User-Id`, email, or `tenantId`?
- [ ] Does authorization use subject/action/resource/tenant/context and an authoritative resource owner source?
- [ ] Do services have distinct workload identities and IAM/DB/KMS roles without sharing admin credentials?
- [ ] Is gateway → backend identity propagation secure, with direct/bypass calls blocked?
- [ ] Do queues/workers keep requester and executor separate and recheck job/authorization per policy?
- [ ] Do federation mapping, account linking, and tenant membership prevent identity conflation?
- [ ] Do delegation/impersonation have scope, TTL, audit, actor, and reason?
- [ ] Do sessions/tokens/certs/grants/jobs/URLs have clear lifecycles and revocation mechanisms?
- [ ] Are caches/permissions updated with appropriate freshness without reusing `ALLOW` across contexts?
- [ ] Are support, CI/CD, PAP, IAM, and trust-root administration treated as sensitive privileges?
- [ ] Are raw tokens, secrets, and unnecessary PII omitted from logs/events/URLs?
- [ ] Do IdP/PDP/JWKS/certificate failures avoid falling back to a system principal or `ALLOW`?
- [ ] Are there tests for user A/B, service identity, direct paths, replay, revocation, side effects, and a positive `ALLOW` control?
- [ ] Is there an owner for identity policy, a process to change issuers/keys/roles, and a review schedule?

A checklist does not replace threat modeling: every requirement must be evaluated in the context of the real system's assets, risk level, and availability needs.

## 27. ADR Template: Identity Design for Multi-Tenant SaaS

~~~text
Title:
  Identity model for users, workloads, and delegated exports in SaaS

Context:
  Users log in via IdP, APIs use tokens, workers process async jobs;
  multiple tenants share queues, DBs, object storage, and cloud IAM.

Security Objectives:
  No spoofing of user/workload via unverified input.
  No mixing of accounts/tenants or misuse of global roles out of context.
  User A cannot read or export tenant B assets.
  Privileged workers cannot be used as confused deputies.
  Audit links requester, executor, and outcome.

Identity Model:
  Human principal = issuer + subject, mapped to local account.
  Tenant membership/role comes from authoritative source.
  ActiveTenant is server-verified against membership.
  Distinct workload principal per service + environment/trust domain.
  External partners have dedicated issuer/account mappings.

Authentication:
  Tokens/sessions verified using configured IdP mechanisms.
  Issuer/audience/type/expiry/key verification mandatory.
  Privileged operations require step-up when policy dictates.
  Recovery/linking must not merge accounts solely by email.

Authorization:
  PEPs at API, worker, download; contextual PDP/PIP.
  Subject, action, resource, tenant, version, and policy as inputs.
  DENY/INDETERMINATE decisions cause no protected side effects.
  Data plane uses least-privilege DB/storage/KMS IAM.

Delegation:
  Approved job registry stores actor, scope, version, expiry.
  Queue transmits only job reference and provenance; no raw user tokens.
  Worker uses distinct identity; rechecks per job lifecycle policy.
  Support impersonation bounded, auditing both actor and represented user.

Lifecycle:
  Provision, join/leave tenant, role change, disable, revoke.
  Define session/token TTLs, cache invalidation, job revocation,
  certificate rotation, and capability URL expiry.
  Do not claim instant revocation unless proven by the system.

Trust Boundaries:
  B1 browser/IdP -> API; B2 API -> policy/data;
  B3 API -> queue/worker; B4 worker -> DB/storage/KMS;
  B5 partner -> webhook; B6 support/CI-CD -> control plane.

Audit/Privacy:
  Record issuer/subject reference, actor, executor, action, resource,
  policy decision, outcome; omit raw tokens/secrets/excess PII.
  Audit logs and trust policies protected from low-privilege runtimes.

Evidence:
  ID-01..ID-36, threat modeling, good-path/negative/fault tests,
  token issuer-audience verification, tenant A/B, direct queue,
  IAM/DB/URL, federation, impersonation, revocation, and logging tests.

Tradeoffs:
  Additional mapping, token validation, and policy checks; fewer principal confusions.
  Short-lived credentials require reliable automated rotation/recovery.
  Revocation policy balanced with latency and availability analysis.

Residual Risks:
  Compromised endpoint/IdP, stolen unexpired tokens,
  control-plane privileges, sync delays, external vendor data copies,
  older capabilities/jobs not yet invalidated within SLA.

Owner:
  Identity/Platform, Security, Domain/API/Worker, SRE.
  Re-review when adding IdPs, tenant models, roles, workloads,
  queues/partners, support capabilities, or trust policies.
~~~

## 28. Common Misconceptions

**"Identity is just a username or email."** Those are mutable identifiers. Identity requires an issuing domain, mapping, provenance, and verification; email is not a credential.

**"Once logged in, any data can be accessed."** Authentication and authorization are distinct steps; action/resource/tenant/context must be evaluated.

**"A token with a valid signature works on any API."** APIs must also verify issuer, audience, token type, expiry, scope, and resource policy.

**"Having `role=admin` in a JWT always grants admin privileges."** Roles must be trusted per issuer, scope, and freshness; it may only be admin of one tenant, not platform admin.

**"mTLS proves the user approved the job."** mTLS can prove workload identity, not end-user actions or business state.

**"One shared admin service account simplifies security."** Broad shared privileges increase blast radius, erode accountability, and create confused deputies.

**"A `userId` in the queue is trustworthy because the queue is internal."** Messages can be spoofed, tampered with, replayed, or sent by a compromised producer; workers need an authoritative job source.

**"Impersonation is just swapping `currentUser`."** Without preserving operator identity, approval, purpose, and audit, accountability is lost and escalation paths open.

**"Disabling a user in the IdP makes all permissions vanish immediately."** Tokens, sessions, caches, jobs, and URLs have different lifecycles; explicit revocation designs are needed.

**"A TypeScript `VerifiedPrincipal` type proves authentication."** Data types do not verify runtime origin/channel; principals must be constructed by a trusted boundary.

**"Federation automatically grants the right tenant membership."** The IdP may authenticate the user, while tenant/resource bindings and permissions remain governed by product policy.

**"A valid workload certificate means all internal actions are allowed."** Service identity must pair with downstream authorization and least privilege.

**"CORS or internal IPs verify identity."** Neither is a mechanism proving user or workload authorization on a resource.

**"Audits only need to log which service executed."** Both initiator and executor must be recorded; never store raw tokens as evidence.

**"Strong login alone is enough."** Account recovery, federation linking, token issuance, admin roles, queues, jobs, revocation, and the control plane can be weaker attack vectors.

## 29. Self-Assessment Questions

1. How does identity differ from an identifier and a credential?
2. Why is email unsuitable as a system-wide security identity key without additional safeguards?
3. Distinguish principal, actor/requester, and executor in a report export job.
4. Does authentication automatically prove a user can download another tenant's document?
5. Should an API accept an access token with a valid signature but the wrong audience? Why or why not?
6. Why should an ID token not be used in place of an access token for a resource API?
7. What trust anchors and mappings must an API clarify when accepting JWTs from multiple issuers?
8. If a client sends `isAdmin=true` or `X-Tenant-Id=B`, why is that not proof of permission?
9. How can a user belonging to two tenants safely select an active tenant?
10. How does a tenant admin role differ from a platform admin role?
11. How does workload identity differ from end-user identity?
12. Why does mTLS not replace object-level authorization or an approved job registry?
13. What risks arise from sharing a DB superuser between `report-worker` and `payment-worker`?
14. How can a client with permission to publish to a queue trick a privileged consumer into unauthorized execution?
15. Why should a job record store requester/action/resource/version rather than only `userId`/`approved` in a message?
16. Distinguish delegation and impersonation; when must both actor and represented subject be retained?
17. What time, action, and audit limits should support impersonation have?
18. How can email-based account linking conflate identities from two IdPs?
19. Is an IdP confirming that a user is an employee of X sufficient to read all records of X?
20. How does identity proofing differ from authentication?
21. How can password reset/MFA recovery become an account takeover vector?
22. Does device identity or attestation prove a device has not been compromised?
23. When a staging service calls production, what attributes separate the trust domains?
24. When a user role is revoked, which sessions/tokens/caches/jobs/URLs require separate policies?
25. Why can a self-contained access token and a presigned URL remain valid briefly after account disablement?
26. Which control-plane permissions can indirectly allow spoofing an issuer or elevating roles?
27. When the policy service times out, what response satisfies fail secure for document export?
28. Why should refresh tokens or user session cookies not be placed into an event queue?
29. What should a good job audit log record for who, when, resource, decision, and outcome without leaking secrets?
30. List three negative tests against token confusion/issuer confusion at an API.
31. Design three invariants and three cross-tenant tests for a `Report API → Queue → Export Worker` system.
32. Draw a DFD clearly marking human principal, workload principal, IdP, PEP, broker, data plane, and authorization checkpoints.
33. When a user has MFA enabled but is granted an overly broad role, which security principle is still violated?
34. Write a short ADR for federation and workload identity in a multi-tenant SaaS, stating trust, lifecycle, failures, and residual risks.

**Conclusion:** **Identity in secure architecture** is how an architecture **represents, verifies, propagates, and governs the identities of acting entities**, from users to services, devices, integrations, and operators. Good identity design not only knows "who logged in" but also distinguishes **who requests, who executes, which authentication sources are trusted, which permissions attach to action/resource/tenant, and when permissions expire**. Combining **authoritative identity sources, token/workload verification, explicit federation mappings, narrow delegation, least privilege, fail secure, non-bypassable authorization, auditing, and revocation lifecycles** reduces impersonation, confused deputy, and cross-boundary data leakage risks before implementation.
