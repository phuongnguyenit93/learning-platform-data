# Workload Identity in the Identity Model and IAM Lifecycle

## Learning Objectives

After completing this lesson, learners can:

1. Explain what **workload identity** is, and distinguish it from user accounts, service accounts, service principals, credentials, and running instances.
2. Describe how a workload proves its identity to access APIs, databases, queues, secrets vaults, or cloud resources.
3. Compare long-lived secret keys, short-lived tokens, managed identities, OIDC federation, and mTLS certificates in machine-to-machine access.
4. Explain the roles of issuer, trust relationship, subject, audience, and RBAC/ABAC policies in granting permissions to workloads.
5. Design a lifecycle for registering, provisioning, rotating, modifying permissions, monitoring, and revoking workload identities.
6. Identify risks such as orphaned service accounts, shared identities, credential leakage, overly broad permissions, and trusting incorrect issuers.

## 1. What Is Workload Identity?

In **Identity and Access Management (IAM)**, a **workload** is a piece of software or processing unit deployed to perform work: a web service, microservice, batch job, container, pod, serverless function, virtual machine, automation process, or CI/CD pipeline.

**Workload identity** is an identity assigned or established by a trusted system for a workload in order to identify that workload and enable it to request resource access. It is a type of **non-human identity (NHI)**—an identity that does not directly represent a human being.

Example: the `invoice-worker` service in the billing system needs to read invoice records from a queue, retrieve an encryption key from a secrets vault, and write processing status to a database. Instead of signing in with a developer's username and password, the service uses a separately governed identity, such as `payments/invoice-worker/prod`, to obtain credentials and access only approved resources.

A well-designed workload identity answers the following questions:

- **Who is calling?** Which logical workload, from which environment and execution source?
- **How far can the claim be trusted?** Which platform issued the identity proof; is that source trusted?
- **What is it allowed to do?** Which permissions are granted, on which resources, and under what conditions?
- **Who is accountable?** Which team, service owner, or sponsoring system manages the workload?
- **When must it change or be revoked?** How do changes in the workload, environment, owning team, or access needs take effect?

In this lesson, **identity** is the entity to be governed, while **account/principal** is the object a system recognizes to enforce authentication and authorization. Specific products may use terms like "service account," "application identity," or "service principal" in their own ways; verify product semantics during implementation.

## 2. Related Concepts Easily Confused

| Concept | Nature | Example | Key Note |
|---|---|---|---|
| **Workload** | Executing software or job | `order-service` API, `invoice-worker` batch | It is a program, not necessarily an IAM record |
| **Workload identity** | Provisioned and governed logical identity | `payments/invoice-worker/prod` | Links the workload to an owner, policy, and lifecycle |
| **Runtime instance** | Specific running execution of a workload | Pod `invoice-worker-7d8c`, a CI job | Multiple instances can share a logical identity |
| **Principal** | Subject recognized by the security system | Cloud service principal, certificate-derived principal | Evaluated in authorization decisions |
| **Service account** | Dedicated account for applications or automation | Kubernetes ServiceAccount, application account | Capabilities and credential issuance vary by platform |
| **Credential** | Proof used to authenticate or obtain access | Private key, certificate, JWT, access token | Can be leaked, expired, rotated, or revoked |
| **Role/entitlement** | Permissions granted to a principal | `queue.consume`, `database.write` | Having an identity does not grant all permissions |
| **Owner/sponsor** | Individual or team responsible for the lifecycle | Payments Team | Does not mean the credential is used by that human |

A service account may be **how workload identity is implemented** on a given platform, but not every workload identity requires storing a fixed username or secret. Managed identities and workload identity federation typically allow workloads to obtain credentials dynamically without maintaining long-lived keys in source code.

### 2.1. Logical Identity vs. Per-Instance Identity

Suppose `invoice-worker` runs 15 pods to handle traffic. There are two levels of identification:

1. **Logical workload level:** `payments/invoice-worker/prod` represents the business purpose, owner, and required permission set.
2. **Runtime instance level:** each pod has an instance ID, lifetime, and individually issued credentials that can be bound to that pod.

Multiple pods representing one logical workload is normal. However, if all pods share an unrestricted static secret, compromising one pod allows that credential to be reused outside the pod's context. Using short-lived credentials, specific audiences, and environment/instance bindings reduces blast radius.

Depending on audit requirements, a system can log both the **logical identity** and the **instance ID**, rather than only a generic service name.

### 2.2. Distinguishing Workloads, Devices, and User Accounts

- **Human identity:** employee, contractor, or partner; tied to Joiner–Mover–Leaver (JML) processes, identity proofing, MFA, and organizational roles.
- **Workload identity:** deployed process/software; tied to service ownership, deployment lifecycle, and runtime conditions.
- **Device identity:** identity of a physical or managed device; may use device certificates or hardware-backed proofs.

All three may interact. An employee creates a pipeline; the pipeline runs on a runner; the pipeline deploys a workload to a cluster. **The employee is not the workload's identity**, and the runner is not necessarily the workload that should receive database access. Identify the proper subject for each step.

## 3. Why Are Dedicated Workload Identities Needed?

Many legacy systems use employee accounts or hardcoded `username/password` strings in configuration files for background tasks. This creates several problems:

- **Unclear accountability:** logs only show "admin" or a departed employee's name, failing to identify which workload performed the action.
- **Excessive permissions:** an account shared across multiple services must hold the union of all their permissions.
- **Hard-to-revoke credentials:** the same secret may exist across many hosts, pipelines, and backups.
- **Broken JML:** an employee leaves while jobs still rely on their credentials, or disabling a personal account accidentally breaks production systems.
- **Poor isolation:** dev and prod workloads share an account, enabling cross-environment access.
- **Difficult auditing:** unclear which applications still need access, who approved it, or when it can safely be turned off.

Dedicated workload identities establish the principle that **each workload has a clearly defined owner, identity proof, policy, and access lifetime**. This forms the basis for shifting from manual secrets management to platform-controlled authentication.

## 4. Relationship Model in IAM

Relationships can be visualized with the following diagram:

```mermaid
flowchart TD
    T["Owning Team / Owner"]
    W["Workload identity<br/>invoice-worker / prod"]
    R["Runtime instance<br/>pod / job / function"]
    P["Principal at target system"]
    C["Short-lived credential or assertion"]
    A["Role / Permission"]
    S["Target resource<br/>Queue, DB, Object Storage"]
    T -->|"accountable for"| W
    W -->|"realized by"| R
    R -->|"receives or presents"| C
    C -->|"authenticates and maps to"| P
    W -. "mapping / trust" .-> P
    P -->|"assigned"| A
    A -->|"permits actions on"| S
```

This diagram is a conceptual model. In real systems, a credential may be proof used to **exchange for** an access token, or it may be trusted directly by the target. Some systems evaluate policies on the principal, some on token claims, and some combine both.

### 4.1. One Workload May Have Multiple Accounts/Principals

A workload deployed across two clouds may be recognized by different principals at each provider. A workload may also require separate roles to read from a queue and write to object storage. IAM must maintain the mapping from target principals back to the same logical workload and owner.

Conversely, **sharing one principal across unrelated workloads** undermines least privilege and incident investigation. If sharing is forced by product limits, explicitly document the risk, scope, and separation plan.

### 4.2. Example Governance Metadata

The following JSON example is **an illustrative schema only**, not an OIDC, SCIM, or cloud provider standard:

```json
{
  "workloadIdentityId": "wid-payments-invoice-prod",
  "name": "invoice-worker",
  "environment": "production",
  "ownerTeam": "payments-platform",
  "sourceRepository": "payments/invoice-worker",
  "runtime": {
    "platform": "kubernetes",
    "namespace": "payments",
    "serviceAccount": "invoice-worker"
  },
  "trust": {
    "issuer": "https://issuer.example.internal",
    "expectedAudience": "urn:example:token-exchange",
    "subject": "system:serviceaccount:payments:invoice-worker"
  },
  "permissions": [
    "queue:invoice-events:consume",
    "storage:invoice-archive:write"
  ],
  "lifecycleState": "ACTIVE",
  "reviewIntervalDays": 90
}
```

These fields support **inventory, ownership, trust, and policy**. Never store access tokens, private keys, or client secrets in governance records or audit logs.

## 5. How Does a Workload Prove Its Identity?

When a workload accesses a protected resource, clearly separate two steps:

1. **Authentication:** verifying proof that the caller controls a trusted identity.
2. **Authorization:** checking whether that identity/principal is permitted to perform the specific action on the target resource.

A properly signed token does not automatically allow the caller to perform every action. The target application must still evaluate policies, audience, expiration, and permission scope.

### 5.1. Static Keys or Passwords

Classic model:

```text
Application → read API key/client secret → send to API → API authenticates and authorizes
```

Advantage: easy integration with legacy systems; drawbacks: secrets can persist long-term, are easily copied, make misuse hard to detect, and require strict distribution, rotation, and revocation processes.

If a system must use secrets, implement a **secrets manager**, workload-specific read access, appropriate lifetimes, periodic rotation, and revocation on leak. Avoid storing secrets in Git, container images, dumped environment variables, CI artifacts, or logs.

### 5.2. Platform-Issued Short-Lived Credentials

In modern models, the workload runtime platform provides proof so the workload can obtain temporary access tokens or credentials. These credentials typically have limited scopes, a defined recipient (**audience**), and bounded validity.

General flow:

```mermaid
sequenceDiagram
    participant W as Workload
    participant I as Issuer / Runtime Platform
    participant STS as Token service / STS
    participant API as Resource API

    W->>I: Request workload assertion
    I-->>W: Signed assertion with subject, audience, expiry
    W->>STS: Present assertion, request access token
    STS->>STS: Verify issuer, signature, audience, subject, policy
    STS-->>W: Scoped short-lived credential/token
    W->>API: Call API with valid credential
    API->>API: Validate token and check permissions
    API-->>W: Return only policy-permitted result
```

Not every architecture requires an STS token-exchange step. Managed identities can issue tokens directly; mTLS can use certificates for peer authentication alongside policies for authorization decisions.

### 5.3. Token Fields Requiring Validation

If an issuer issues a **JWT** under an OIDC/federation configuration, common claims include:

| Claim | Role | Example |
|---|---|---|
| `iss` | Token issuer | URL of the identity issuer |
| `sub` | Subject the token refers to | Workload/service account or job |
| `aud` | Intended recipient | Token service or specific API |
| `exp` | Expiration time | Unix timestamp |
| `nbf` / `iat` | Not-before / issued-at timestamps | Supports time validation |
| Environment claims | Additional context if guaranteed by issuer | Namespace, repository, branch, environment |
| `jti` (if present) | Token ID | Supports certain tracking/anti-replay techniques |

An illustrative claim set:

```json
{
  "iss": "https://issuer.example.internal",
  "sub": "system:serviceaccount:payments:invoice-worker",
  "aud": "urn:example:token-exchange",
  "iat": 1790000000,
  "exp": 1790000600
}
```

Numeric values are examples only. Token receivers must verify the signature using trusted keys, **exact issuer, exact audience, valid expiration**, and all mandatory trust conditions. Base64-decoding the payload only *reads* the claims; it **does not prove the token is authentic**.

Distinguish the **input assertion to the STS** from the **output access token for the API**: they may have different `aud` values and usage scopes. An API should not indiscriminately accept an assertion meant solely for a token service.

### 5.4. Identity via Certificates and mTLS

In **mutual TLS (mTLS)**, both client and server can verify each other's certificates. A workload can be represented by an identity inside a certificate issued by a trusted system. **SPIFFE** defines how to represent workload identities, typically as a URI such as:

```text
spiffe://example.org/ns/payments/sa/invoice-worker
```

This is an example identity name; the exact path structure is defined by organizational/issuance conventions. **SPIRE** is an implementation that attests workloads and issues SVIDs (SPIFFE Verifiable Identity Documents), including X.509-SVID and JWT-SVID formats.

The advantage of this model is that workloads do not store static secret keys in code. However, **mTLS certificates still require issuance, renewal, key protection, revocation/short-lifetime controls, and policy evaluation**. mTLS authenticates peer identity; API authorization must still be checked separately.

## 6. Common Deployment Patterns

| Pattern | Mechanism | Suitable When | Risks to Manage |
|---|---|---|---|
| **Service account with secret** | Workload uses username/password, API key, or client secret | Legacy apps lacking other options | Long-lived secrets, copying, revocation, and rotation |
| **Managed identity** | Platform stores identity and issues tokens to the workload natively | Workloads running on supporting platforms | Permission misconfiguration, metadata endpoint, environment scope |
| **OIDC workload federation** | Workload presents an assertion from an external issuer to exchange for target tokens/credentials | CI/CD, multi-platform, secretless cloud access | Overly broad trust, wrong `sub`/`aud`, weak issuer validation |
| **mTLS / SPIFFE identity** | Workload receives certificate/SVID and authenticates with peers | Microservices, service mesh, zero-trust environments | Trust domain governance, keys, certificates, and policies |
| **Kubernetes ServiceAccount identity** | Pod uses ServiceAccount identity to request tokens or federate | Workloads on Kubernetes | SA permission grants, namespace isolation, token misuse, automounting |

**No single model fits every system.** Selection criteria include runtime platform, target API support, credential lifetime, trust boundaries, runtime attestation capabilities, and operational maturity.

### 6.1. A Kubernetes ServiceAccount Is Not a Human User

A Kubernetes ServiceAccount is an identity for processes running inside a cluster. In common setups, a pod is assigned a ServiceAccount and can receive projected tokens with configured audience and expiration, depending on cluster version and policy.

Key points:

- A ServiceAccount identifies a workload within Kubernetes and **does not automatically grant access to external cloud services**. Appropriate trust/federation or mapping is required.
- Kubernetes RBAC determines how far a ServiceAccount can call the API server. Permissions to access object storage or databases belong to a different authorization layer.
- Do not let every pod default to a privileged ServiceAccount. Mount tokens only when needed; evaluate disabling automatic token mounting for workloads that do not require it.
- Tokens and service accounts should be scoped by namespace, audience, lifetime, and runtime-binding conditions where supported.
- Control who can create pods using sensitive ServiceAccounts, as permission to launch pods under that identity can become a path to exercise its privileges.

### 6.2. OIDC Federation for CI/CD

A deployment pipeline often needs to publish artifacts or deploy services to the cloud. Storing long-lived cloud access keys in CI environment variables lets anyone with secret read access or runner compromise extract and reuse those keys outside the pipeline.

With OIDC federation, the CI system issues a signed assertion for a **specific job**. The cloud/token service issues credentials only when the assertion satisfies configured conditions. Conditions may check issuer, audience, repository, branch/tag, environment, and workflow identity, depending on claims genuinely guaranteed by the issuer.

Example trust rule **illustrating semantics, not any specific provider's syntax**:

```yaml
trust:
  issuer: "https://oidc.ci.example"
  audience: "urn:cloud:sts"
  allowed_subjects:
    - "repo:payments/invoice-worker:environment:production"
  require:
    environment_protection: true
grant:
  role: "deploy-invoice-worker"
  resources:
    - "service:invoice-worker-production"
  max_credential_minutes: 20
```

In real deployments, `require.environment_protection` is not a standard OIDC claim: it must be enforced via the **CI platform's environment/job protection controls** or verified conditions, rather than trusting a self-asserted flag in a token. Likewise, if the issuer uses a different `sub` format, configure the actual format rather than copying the example verbatim.

Avoid trust policies like "any job in the organization" when only one repository/workflow needs production deployment access. Policies must account for workflow modifications, compromised runners, and repository write permissions.

## 7. Trust Relationships: Identity Is Only Trusted When Verified

A **trust relationship** is a technical agreement specifying what kind of proof a receiving system trusts, who issues it, and under what conditions. Elements to define:

1. **Issuer:** who is allowed to issue assertions/tokens; which verification keys or CA chains are trusted?
2. **Subject:** which workload or job is attested by the issuer? Does it match the exact namespace, repository, ServiceAccount, and environment?
3. **Audience:** which recipient was the token issued for; does this prevent using the token at another target?
4. **Proof and lifetime:** valid signature/certificate, active validity window, and runtime binding if supported?
5. **Authorization mapping:** which subject/claims map to which target principal/role and with what permissions?
6. **Revocation/rotation:** how are trust changes, key rotations, and previously issued tokens handled during incidents?

Checking only `iss` while allowing any `sub` allows any workload under that issuer to be recognized as trusted. Ignoring `aud` risks tokens meant for service A being replayed at service B. These are classic examples of **overly broad trust** and **audience confusion**.

### 7.1. Strong Authentication Is Insufficient for Proper Authorization

Suppose two services both hold valid mTLS certificates issued by the same CA:

- `inventory-reader` needs to read the product catalog.
- `billing-writer` needs to write payment transactions.

Valid certificates prove both services fall within the trust boundary, **not** that `inventory-reader` may write to the billing database. The target API must apply RBAC or ABAC to the authenticated identity.

### 7.2. Permissions via RBAC and ABAC

- **RBAC (Role-Based Access Control):** binds roles to workload principals, such as `QueueConsumer` or `ObjectStorageWriter`.
- **ABAC (Attribute-Based Access Control):** evaluates decisions using attributes of the workload, resource, environment, and specific request. For example, allowing only the production invoice worker to write to the payments production bucket.

The following rule is **pseudocode**, not a formal policy engine syntax:

```text
ALLOW(request) WHEN
    request.principal.workload == "invoice-worker"
    AND request.principal.environment == "production"
    AND request.principal.hasRole("InvoiceArchiveWriter")
    AND request.action == "storage.write"
    AND request.resource == "invoice-archive-prod"
    AND request.token.audience == "invoice-storage-api"
    AND request.token.isVerified == true
```

Environment conditions are only trustworthy if that attribute is verified from a trusted source; never read a client-supplied HTTP header directly as proof of identity.

## 8. Workload Identity Governance Lifecycle

The **Joiner–Mover–Leaver (JML)** model mainly targets humans, but its lifecycle governance principles apply to workloads: workloads are **created**, **modified**, and **retired**. Crucially, triggers originate from the application lifecycle and ownership management, not just HRIS.

| Stage | Typical Event | What IAM Must Ensure |
|---|---|---|
| **Register / Joiner** | New service deployed; new pipeline needs tokens | Verify owner, unique name/ID, environment, trust source, lifetime, purpose, and permission approval |
| **Provision** | Create service principal, ServiceAccount, or federation | Bind to correct runtime, grant least privilege, configure audit and suitable credentials |
| **Operate** | Normal day-to-day workload operation | Securely issue credentials, monitor access, detect underused permissions and incidents |
| **Change / Mover** | Owner transfer, repository/namespace/cloud migration, added features | Update target trust and permissions, drop old permissions, evaluate conflicts and active sessions |
| **Suspend / Incident** | Suspected token leak, compromised runner, anomalous workload | Block new token issuance, reduce or revoke permissions, handle active tokens/sessions, investigate |
| **Retire / Leaver** | App deleted, job unused, migration finished | Remove roles and trust, revoke keys/certs/tokens, disable/delete principal, verify no access paths remain |
| **Retain / Audit** | End of operations | Retain logs, approvals, and trails per policy without keeping active credentials |

### 8.1. Do Not Mechanically Tie Workload Lifecycles to Employees

When the engineer responsible for `invoice-worker` leaves, the application may still need to run. Do not shut down a service simply because its original creator left the organization. The right approach is:

- Workloads have a **team-level owner** and at least one active accountable individual.
- An employee Leaver event triggers a review of identities, pipelines, secrets, or roles they could administer.
- The departing person's personal rights are revoked; workload ownership and administrative access are transferred cleanly.
- If that person held legacy credentials outside platform mechanisms, assess rotation/revocation based on risk.

Only when a workload is genuinely retired does IAM execute retirement aligned with deployment and operational plans.

### 8.2. Avoiding Cumulative Permissions After Changes

When `report-generator` switches from reading bucket A to bucket B, the process must not stop at adding bucket B permissions. Confirm whether bucket A access is still needed; if not, revoke it and verify target state.

**Privilege accumulation** frequently emerges when services evolve over years without recertification of permission needs.

### 8.3. Credential Lifecycle Differs from Identity Lifecycle

The `invoice-worker/prod` identity may live for years; per-instance credentials should live only for an appropriately short duration. Do not equate **rotation** with creating a brand-new identity.

```mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> Active: Verified and authorized
    Active --> Active: Change role / rotate credential
    Active --> Suspended: Incident or pause
    Suspended --> Active: Verified and reactivated
    Active --> Retired: Service decommissioned
    Suspended --> Retired: Confirmed stop
    Retired --> [*]: Ended per retention policy
```

This is an illustrative state model. States such as `PENDING_APPROVAL`, `DEPROVISIONING`, or `ERROR` may be needed to represent incomplete operations on certain target systems.

## 9. Practical Scenario: Invoice Worker Running on Kubernetes

**Context:** A company runs the `invoice-worker` microservice in the `payments` namespace on Kubernetes. The service must read from `invoice-events` and write to `invoice-archive-prod`, but must not delete entire buckets or read other data stores.

### 9.1. Defining Identity and Scope

| Component | Illustrative Value |
|---|---|
| Logical workload | `invoice-worker` |
| Environment | `production` |
| Namespace | `payments` |
| Kubernetes ServiceAccount | `invoice-worker` |
| Owner | Payments Team |
| Required permissions | Consume `invoice-events`; write objects in `invoice-archive-prod` |
| Disallowed permissions | `storage.delete-bucket`, cluster admin rights, dev bucket access |
| Proof | Projected ServiceAccount token with valid issuer/subject/audience/lifetime |
| Credential issuance target | STS/identity provider trusting the Kubernetes issuer |
| Outcome | Token/role restricted to required resources |

### 9.2. Processing Steps

1. The Payments Team registers the workload identity with owner and access purpose.
2. The platform creates a dedicated Kubernetes ServiceAccount in the `payments` namespace and restricts who can deploy pods using it.
3. The cloud/token service configures trust with the appropriate issuer and accepts only approved **subjects**.
4. IAM assigns queue-reading and object-storage-writing roles scoped to specific resources, avoiding broad admin roles.
5. The pod receives a token matching the required audience and presents it to the token service for short-lived credentials.
6. The service uses those credentials when calling resources. Both the token service and target APIs enforce relevant conditions.
7. IAM and observability record **identity, role, resource, action, outcome, and runtime context**, without logging token values.
8. When the service is retired, operations removes the workload/role/trust, revokes revocable credentials, and verifies the principal is no longer active.

### 9.3. Implementation Mistakes to Avoid

- Using the `default` ServiceAccount for multiple apps and assigning broad cloud rights to it.
- Allowing any namespace/ServiceAccount in the cluster to exchange tokens for production roles.
- Trusting an `environment=production` claim self-sent by the workload outside a verified token.
- Attaching the same cloud role to dev and prod deployments.
- Deleting only the pod during retirement while leaving service principals, roles, and trust active.
- Logging access tokens in debug logs for "easier troubleshooting."

## 10. Traditional Service Accounts vs. Modern Workload Identities

**Traditional service accounts** may exist as static accounts in databases, directories, or operating systems, often paired with passwords or secrets. These systems still require equivalent JML governance: registration, ownership, approval, least privilege, rotation, and revocation.

**Modern workload identity** shifts focus from storing secrets to **runtime environment attestation and dynamic credential issuance**. The critical distinction is not product naming, but whether:

- Credentials are issued dynamically with short lifetimes and bound to valid workloads?
- Issuer, subject, and audience can be verified?
- Permissions are scoped to the exact workload, environment, and resources?
- New credential issuance can be halted, permissions revoked, and changes reconciled?
- Ownership and accountability trails exist throughout the entire lifecycle?

### 10.1. Roles of IdP, SSO, and SCIM in the Workload Story

- **IdP (Identity Provider):** may manage application identities, issuers, tokens, or trust for workload authentication; exact responsibilities depend on the platform.
- **SSO:** primarily solves interactive sign-in, typically for humans. Automated workloads should not sign in like humans via browsers/MFA and reuse user sessions.
- **SCIM:** primarily a provisioning protocol for managing identity resources like Users and Groups. SCIM can fit some systems whose accounts are API-managed, but **it is not a standard protocol for workload runtime attestation and short-lived credential issuance**.
- **RBAC/ABAC:** determines what an authenticated workload can do. IAM must govern both role mappings and attributes used in policies.
- **IGA/Audit:** helps verify who owns, who approved, why access exists, and whether review decisions were executed.

This distinction prevents assuming that enabling SSO or creating accounts via SCIM suffices to secure all machine-to-machine access.

## 11. Common Security Risks

| Risk | Scenario | Core Control |
|---|---|---|
| **Long-lived secret leak** | API key committed to a repository or baked into an image | Secret scanning, secrets manager, short-lived credentials, revoke/rotate |
| **Overly broad trust policy** | Accepting any subject from a CI/Kubernetes issuer | Restrict issuer, subject, audience, and deployment conditions |
| **Token replay** | Token copied to another machine before expiry | Short TTL, specific audience, sender-constrained tokens/mTLS where available |
| **Audience confusion** | Token intended for service A accepted at B | Validate `aud` at every appropriate receiver |
| **Overly broad shared access** | Multiple services share one admin principal | Separate identities by workload/environment and scope resources |
| **Orphaned accounts** | Service deleted, principal still retains roles | Inventory, owner, review date, reconciliation, and deprovisioning |
| **Runner/cluster compromise** | Attacker runs job/pod with a privileged ServiceAccount | Secure pipelines, admission/namespace controls, isolation, and runtime defenses |
| **Metadata endpoint abuse** | Untrusted component accesses instance tokens | Endpoint controls, network boundaries, platform SSRF protections |
| **Improper certificate issuance** | Invalid workload obtains another service's identity | Node/workload attestation, CA controls, and SVID issuance governance |
| **Residual access after change** | Mover adds new roles while keeping old roles | Target permissions, reconciliation, recertification, and revocation with readback |

### 11.1. "Confused Deputy" and Delegated Permissions

A highly privileged workload can be tricked into accessing resources on behalf of an under-privileged caller. For example, a `document-exporter` API has permissions to read multiple buckets; a user passes an arbitrary bucket name, causing the API to export data beyond what the user is permitted to read.

The fix goes beyond authenticating the **workload identity** of `document-exporter`; the API must also check the permissions of the **original user or delegated context**, restricting allowed parameters and resources. When tracing delegation chains, distinguish the *executing service* from the *user or workload that initiated the action*.

### 11.2. Limitations of Short-Lived Tokens

Short-lived credentials reduce the window in which an attacker can use a leaked token, but **do not cure misconfigured trust policies or compromised workload runtimes**. A compromised pod can repeatedly request fresh tokens while it still holds the required identity and permissions.

Short-lived credentials must be combined with protections around issuers, runtime, admission control, CI, resource policies, and the ability to block token issuance during incidents.

## 12. Auditing, Reconciliation, and Detecting Orphan Identities

IAM needs a comprehensive **inventory**: which workloads exist, who owns them, where they run, which principals they use, which roles are assigned, and when they were last reviewed.

Illustrative **audit event record**:

```json
{
  "eventType": "WORKLOAD_ACCESS",
  "time": "2026-11-23T01:00:00Z",
  "workloadIdentityId": "wid-payments-invoice-prod",
  "runtimeInstanceId": "pod-73ab",
  "principalId": "cloud-principal-102",
  "resource": "invoice-archive-prod",
  "action": "object.write",
  "decision": "ALLOW",
  "policyId": "invoice-archive-writer-v3",
  "correlationId": "trace-48af"
}
```

Logs should carry enough context to correlate request, principal, and policy, while **excluding private keys, bearer tokens, credentials, or unnecessary sensitive data**.

A reconciliation process can:

1. Collect workloads from deployment registries, Kubernetes, cloud platforms, CI/CD, and application catalogs.
2. Collect active principals/accounts/roles/credentials from target systems.
3. Correlate them using stable IDs and verified metadata.
4. Flag principals lacking owners, missing workloads, out-of-policy permissions, unrotated long-lived secrets, or trust rules pointing to invalid sources.
5. Assign tickets to owners, prioritize urgency, revoke/adjust per workflow, and verify actual state.

An **orphan service principal** is a principal that no longer has a valid workload/owner or cannot be reliably tied to a business need. A **dormant principal** is one with no observed activity over a defined period. The two are not identical; an infrequently scheduled job may still be legitimate, provided it has an owner and review date.

### 12.1. Suggested Operational Metrics

| Metric | Interpretation |
|---|---|
| Workload owner coverage | Workload identities with valid owners / total governed workload identities |
| Short-lived credential ratio | Share of workload accesses using policy-bounded lifetime credentials |
| Orphan principal count | Principals not mappable to a valid workload/owner |
| Unneeded entitlement count | Roles/entitlements marked for revocation that remain at targets |
| Post-retirement revocation time | From when a service becomes invalid until all related rights are verified revoked |
| Tightly scoped trust policy ratio | Trust policies specifying issuer, audience, and subject / total relevant policies |
| Reconciliation drift age | Time from discrepancy detection until resolution |

Do not measure only the number of principals "sent a delete command"; distinguish `REQUESTED`, target `APPLIED`, and **verified readback** `VERIFIED`.

## 13. Designing Safe Provisioning and Revocation Flows

A minimal workflow can be implemented as follows:

```mermaid
flowchart TD
    A["Register workload<br/>owner, purpose, environment"]
    B{"Identity and need<br/>verified?"}
    C["Create identity / principal mapping"]
    D["Configure issuer, subject, audience, policy"]
    E["Issue dynamic credentials or managed secret storage"]
    F["Execute access and monitor"]
    G{"Change or retire?"}
    H["Adjust trust/roles, remove old rights"]
    I["Revoke credentials/rights and disable principal"]
    J["Reconcile, audit, readback"]
    X["Request more info / reject"]
    A --> B
    B -->|"Yes"| C
    B -->|"No"| X
    C --> D
    D --> E
    E --> F
    F --> G
    G -->|"Change"| H
    H --> J
    J --> F
    G -->|"Retire"| I
    I --> J
```

In real implementations, workflows must account for partial failures. For example, deleting a role in cloud A succeeds while disabling a principal in cloud B fails: overall state must reflect **incomplete**, raise an alert/retry path, and run readback checks. Never mark an entire workflow successful solely because one API returned HTTP 200.

### 13.1. Mandatory Design Questions

Before approving a new workload identity, require answers to:

- Does this workload have a clear **stable ID, valid owner, and business justification**?
- Does the identity separate **dev/test/prod** and distinct workloads?
- Can the issuer and runtime guarantee the subject, or is it merely self-asserted data?
- Is trust restricted by appropriate issuer, subject, audience, and environment?
- Can managed identity, federation, or short-lived credentials replace long-lived secrets?
- Are roles limited strictly to minimum required actions and resources?
- How will tokens, certificates, and secrets be renewed and revoked?
- When pipeline, repository, namespace, or owner changes, which policies must be updated?
- Who verifies the outcome in target applications after changes or retirement?
- Do logs support tracing **workload → principal → resource → action**?

## 14. Practical Scenario

**Scenario:** Two services `pricing-api` and `payment-api` run on the same cluster. Both use the `default` Kubernetes ServiceAccount in the `backend` namespace. This ServiceAccount can read all secrets in the namespace and federates to a cloud role with write permissions to multiple buckets. An engineer suggests reusing that same role for the deployment pipeline because "they are all internal apps."

**Questions:**

1. Which workload identities and principals are being improperly shared?
2. Why are running on the same cluster or being "internal" insufficient reasons to share a role?
3. If `pricing-api` is compromised, what privilege escalation paths emerge?
4. How should identities, trust, and roles be separated?
5. What must change when `payment-api` is decommissioned?

**Suggested solution:**

- Both workloads share a Kubernetes ServiceAccount and cloud role. They lack independent identity and policy boundaries; investigations based on the shared principal cannot pinpoint the source of actions.
- `pricing-api` does not need to read `payment-api`'s secrets or write to payment buckets. Sharing roles creates excess privileges and lateral movement paths after compromise.
- Create separate ServiceAccounts (`pricing-api`, `payment-api`), resource-scoped roles, and trust restricted by subject/namespace and environment. The deploy pipeline should have its own **separate CI/CD identity** scoped to deployment, rather than borrowing runtime permissions of either service.
- When retiring `payment-api`, remove its deployment, corresponding federation/trust, cloud permissions, and related credentials; reconcile remaining state without touching `pricing-api`'s valid identity and rights.

### Self-Check Exercise

Mark each statement **true or false**, and explain why:

1. "Workload identity is just a fancy name for an API key."
2. "Two pods sharing one ServiceAccount can be two instances of the same logical workload identity."
3. "A JWT with the right `sub` does not need signature and `aud` validation."
4. "Locking a departing employee's account should not necessarily stop workloads they previously developed."
5. "Deleting a Kubernetes pod is enough to revoke all cloud roles and tokens."
6. "RBAC/ABAC is still necessary even when a workload authenticates successfully via mTLS."

**Answers:** 1 False; 2 True; 3 False; 4 True; 5 False; 6 True. The false statements confuse identity, authentication proof, and actual access authorization.

## 15. Conclusion and Key Takeaways

**Workload identity is how IAM governs a software subject with access rights**, from registration and runtime verification through receiving credentials, using roles, and revocation after changes or retirement.

Core principles:

1. **Distinguish workload, identity, runtime instance, principal, credential, and entitlement.**
2. **Bind an owner and lifecycle to every workload identity**, avoiding personal accounts as long-term operational identities.
3. **Prefer short-lived credentials, federation, or managed certificates** where platforms allow; protect secrets when unavoidable.
4. **Constrain trust by issuer, subject, audience, and execution context**; always verify signatures and related conditions.
5. **Enforce least privilege via RBAC/ABAC**, separating identities across workloads and environments with distinct risk boundaries.
6. **Connect workload lifecycles to organizational JML:** transfer ownership when custodians change; revoke accounts, permissions, credentials, and trust when workloads retire.
7. **Reconcile and audit after execution**, since a successful revocation request at an intermediary does not prove all target rights are gone.

As enterprises operate numerous microservices, jobs, and pipelines, workload identity becomes an essential part of modern IAM, securing machine-to-machine access and curbing residual service-account privileges.
