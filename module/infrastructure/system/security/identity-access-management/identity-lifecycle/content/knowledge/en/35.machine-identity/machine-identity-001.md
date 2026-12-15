# What Is Machine Identity? Machine and Workload Identities in the IAM Identity Lifecycle

**Machine identity** (often broadened to *non-human identity* or *workload identity* depending on context) is **a system-trusted identifier bound to a non-human entity** — such as a service, application, container, virtual machine, device, agent, or automated job — so that the entity can **prove who it is**, be **granted appropriate permissions**, and undergo **lifecycle governance** when communicating with other systems.

For example, an `order-service` wants to call `payment-api`. Instead of embedding a developer's password into source code, an organization can issue this workload an identity such as `spiffe://company.example/ns/commerce/sa/order-service` or a managed cloud identity, along with short-lived credentials/trust context. `payment-api` only permits the `payment:request` operation when it is **the right workload**, **the right environment**, **the right resource**, and **the right policy**. When the service changes owner, moves environments, or is decommissioned, the associated permissions and credentials must be reviewed, modified, or revoked.

Machine identity is part of **Identity and Access Management (IAM)**, yet it differs from employee identity. In the **Identity Lifecycle** module, we study **Joiner–Mover–Leaver (JML)** from identity proofing, account creation, entitlement provisioning, and access review through revoking residual access. For machine identity, the same principles of **identity proofing, provisioning, least privilege, lifecycle, auditing, and deprovisioning** still matter, but **the source of truth, authentication mechanisms, accountable owners, and lifecycle triggers** typically come from **the service catalog, orchestration platform, cloud/IAM, PKI, CI/CD, and workload owners** rather than solely from HRIS.

> **Key takeaway:** **Machine identity ≠ an API key string.** Identity is "which principal," credential is "how the principal is proven/authenticated," and authorization is "what the principal is allowed to do." One machine can have multiple credentials; one service can have multiple instances; one account can represent one or many workloads if the design does not separate them.

## 1. Why Do Systems Need Machine Identities?

A modern application does not only have humans logging in. Dozens to thousands of automated programs exchange data:

- A backend API calls another microservice.
- A scheduled job extracts data from a data warehouse.
- A CI/CD pipeline deploys software to the cloud.
- A container in Kubernetes accesses a secrets manager.
- A monitoring agent sends telemetry.
- A server connects to a database over TLS.
- An IoT device reports status to a control plane.
- A backup agent restores data during an incident.
- An automation bot creates/updates accounts following approved IAM requests.

If these tasks lack a trustworthy identity, the target system **cannot distinguish which workload** is calling the API, or it must rely on a shared password with no accountability. Conversely, if an admin-privileged API key is copied across every service, an attacker compromising one service can perform **lateral movement** to many targets.

Machine identity enables concrete questions:

1. **Which service/device is actually** calling the API?
2. Who/what **issues and vouches for** the identity information?
3. What is the credential, and **where, for how long, and under what trust** is it issued?
4. On **which resources** and in **which environment** is the principal permitted to operate?
5. Who is the **human/service owner** accountable when changes or revocation are needed?
6. If a workload is replaced or shut down, how are **identities, tokens, certificates, keys, and grants** handled?
7. How do we detect **orphaned identities** and residual permissions?

### 1.1. An Example Without Machine Identity Governance

~~~text
Billing job:
  credential = API_KEY_ADMIN_SHARED
  target = payments-api
  operation = generate-monthly-report

API_KEY_ADMIN_SHARED is also used in:
  - deploy pipeline
  - analytics job
  - staging test service

Consequences:
  - Cannot reliably identify which job performed an operation
  - Every job receives more privileges than necessary
  - Rotating the key can break all three workflows
  - Unclear what must be revoked when one job is deleted
~~~

A governed design establishes **a dedicated or appropriately separated identity per workload/trust boundary**, lifecycle-managed credentials, and **minimal roles/scopes**, plus auditing by target and action.

## 2. Machine Identity, Non-Human Identity, Workload Identity, and Device Identity

These terms are related but **not strictly synonymous**.

| Term | Typical Scope | Examples |
| --- | --- | --- |
| **Machine identity** | Identity bound to a system/machine, service, or technical entity, often via certificates/keys or technical accounts. | VM, server, agent, service. |
| **Non-human identity (NHI)** | Broad concept for non-human principals requiring governance in IAM. | Service account, workload, bot, application integration, device. |
| **Workload identity** | Identity of a running program or workload execution unit, potentially independent of the physical node. | Pod/service, job, function, CI pipeline. |
| **Device identity** | Identity bound to a physical or logical device and device verification mechanisms. | Managed laptop, IoT gateway, edge server. |
| **Application identity** | Application/integration identifier, sometimes represented by an OAuth client or service principal. | Backend app integrating with SaaS. |
| **Service account** | Account type used by services/jobs, depending on the platform. | Kubernetes ServiceAccount, database service user. |
| **Service principal** | Entity representing an application/service in certain IAM/cloud systems. | Principal assigned cloud roles. |
| **Robot/bot identity** | Identity for automated tasks, potentially simulating user workflows. | RPA bot filling forms after authorization. |

**Core distinction:** A **Kubernetes ServiceAccount** is an identity/authorization object inside a cluster; it is **not automatically equivalent** to a cloud service account or an OAuth client. An **X.509 certificate** may carry a service/device name, but the certificate is a **credential/certificate**, not the entire identity lifecycle model.

### 2.1. A Machine Identity May Not Be Tied to "One Physical Machine"

A service running 20 replicas:
- May have **one logical workload identity** for the entire service.
- Each replica holds its own short-lived credential proving it is a **valid instance** of that workload.
- Autoscale-created workloads do not require creating human accounts.
- When a Pod/VM is replaced, the old credential must expire/stop being accepted, even though the logical service continues to exist.

Conversely, the same server can host multiple workloads **with separate identities**. Using a single high-privilege node identity for all containers creates risk if one container is compromised.

### 2.2. Logical Identity and Runtime Instance Identity

Example:

~~~text
Logical service identity:
  order-service (production, commerce)

Runtime instances:
  pod/order-service-7b8d-1
  pod/order-service-7b8d-2

Credential examples:
  short-lived signed workload JWT
  rotating mTLS certificate

Owner:
  commerce-platform-team
~~~

Policy may grant `orders:write` to the logical service, while the issuer only issues credentials to instances that have **proven they belong to the right workload**. An arbitrary process on a node must not be allowed to self-assert that it is `order-service`.

## 3. Identity, Account, Principal, Credential, Authentication, and Authorization

These are the layers most frequently conflated when discussing machine identity.

| Concept | Question | Example |
| --- | --- | --- |
| **Identity** | Which technical entity exists? | Workload `billing-etl` owned by Finance Data team. |
| **Principal** | Whom does the authorization engine see? | Principal ID `svc-billing-042` in cloud IAM. |
| **Account** | Record storing identifier and state in a system. | Database user `etl_writer`. |
| **Credential** | What does the entity prove control over? | Private key, JWT, certificate, client secret. |
| **Authenticator/trust proof** | What evidence/trust chain verifies the request? | mTLS proof-of-possession, signed token issuer. |
| **Authentication (AuthN)** | Does the request prove the right identity per policy? | Certificate accepted for the intended service. |
| **Authorization (AuthZ)** | Is the identity allowed to perform this action on this resource? | `etl_writer` only `INSERT`s into the target table. |
| **Entitlement/grant** | Which role/group/policy grants the permission? | `DatasetReader` on `dataset-vn`. |
| **Session/token context** | Are the proof and state still valid at request time? | Token unexpired, right audience, grant unrevoked. |
| **Owner** | Which human/organizational entity is accountable for the identity? | `billing-platform` team, service owner. |

### 3.1. Clear Separation Example

~~~text
identity:        billing-etl
runtime:         scheduled-job/2026-12
authentication:  projected workload token -> trusted issuer
cloud principal:  svc-billing-etl-prod
authorization:   SELECT billing_view + INSERT monthly_summary
resource:        finance warehouse tenant-vn
owner:           finance-data-platform
~~~

**A client ID or service account name is not a secret** merely because it identifies the client. What must be protected are **private keys/secrets, tokens, cryptographic proofs, and proper trust bindings**; conversely, a secret string lacking inventory and an owner does not constitute a well-governed identity.

### 3.2. Successful Authentication Does Not Mean Permission Is Granted

A valid mTLS certificate may prove the caller is `analytics-service`. However, if the API only permits `payment:refund` for `payment-service`, a request from analytics must still be **DENY**. Verifying identity is a necessary condition, not a license to access every resource.

## 4. Differences Compared to Human Identity

| Aspect | Human Identity | Machine/Workload Identity |
| --- | --- | --- |
| Authoritative source | HRIS, contractor registry, person proofing. | Service catalog, cloud/orchestrator, CI/CD, device enrollment, PKI. |
| Identifier | Employee/contractor ID, person binding. | Workload/service/device ID, trust domain, runtime binding. |
| Authentication | Passwordless/FIDO2, MFA, SSO. | mTLS, workload token, OAuth client auth, signed JWT, managed identity. |
| Lifecycle | Joiner → Mover → Leaver tied to employment relationship. | Create/deploy → change/scale/rotate → retire/delete. |
| Owner | Person/organization and manager. | Service owner/team + technical owner; may involve multiple employees. |
| Credential | Person-bound authenticators, can use MFA. | Keys, certificates, short-lived tokens, workload attestation. |
| Activity pattern | Humans have sessions and working hours. | Runs 24/7, autoscales, short-lived jobs/replicas. |
| Authorization | RBAC/ABAC by job role/org unit. | RBAC/ABAC by service, environment, resource, task, identity binding. |
| Revocation | Disable person account, revoke target sessions/tokens. | Revoke identity/grants, stop workload/issuer binding, rotate credentials. |

### 4.1. "No Human Logging In" Does Not Mean No Governance Needed

A bot can execute payment instructions, access customer data, or create IAM accounts. Its impact can **exceed that of an individual employee**. Therefore, NHIs require an owner, approval, review, auditing, and compromise response.

### 4.2. Human MFA Is Not a Mechanical Requirement for Workloads

A service calling an API cannot tap an MFA push notification on every request like an employee. Workloads need **machine-specific AuthN**: trust bootstrap, short-lived credentials, private-key possession, audience restrictions, mTLS, or federation. Human administrators who grant or modify workload permissions may still require **phishing-resistant MFA and independent approval**.

## 5. Which Systems Use Machine Identities?

| Platform | Common Identity Representation | Notes |
| --- | --- | --- |
| **Kubernetes** | ServiceAccount attached to Pod, projected service account tokens. | A ServiceAccount is not automatically a cloud permission; requires federation/trust for external access. |
| **Cloud IAM** | Managed identity, role-based workload principal, service principal. | Scopes/trust vary by provider, project, region, tenant. |
| **API/SaaS integration** | OAuth 2.0 client, private-key JWT, client secret. | Client ID is only an identifier; protect credentials and scopes. |
| **Service mesh** | Workload ID, mTLS certificate, service identity. | Must trust the right issuer/trust domain and map authorization. |
| **Database** | Technical DB user, certificate authentication, integrated identity. | Table/schema privileges and connections/sessions require review. |
| **CI/CD** | Pipeline/workflow identity, short-lived federation token. | Pipelines must not receive org-wide production permissions by default. |
| **PKI/TLS** | X.509 identity certificate bound to service/device. | Certificate expiry, key custody, CA trust, and revocation. |
| **IoT/Edge** | Device ID, hardware-backed key/certificate. | Enrollment, attestation, lost devices, and trust updates. |
| **Secrets manager** | Service/workload auth binding, secret access policy. | A secrets manager protects credentials; it does not replace least privilege. |

No single standard fully describes all forms of machine identity across every system. You must distinguish **logical identity**, **trust proof**, **target grants**, and **governance source**.

## 6. How a Machine Identity Authenticates

Multiple mechanisms exist; the choice depends on **threat model, platform, credential distribution capability, rotation, availability, and system compatibility**.

### 6.1. API Keys and Static Secrets

An application uses a key to call an API:

~~~http
POST /v1/report-jobs HTTP/1.1
Host: reports.example.invalid
Authorization: Bearer <example-token-or-key>
Content-Type: application/json

{"reportType":"monthly-summary"}
~~~

The key in the example is a **placeholder**, not a real secret. Note:
- A key is only a credential; **it does not uniquely prove which process is using it** if copied.
- Must have an owner, scope, issue time, expiry/rotation, and revocation path.
- Never hard-code keys into repositories, images, frontends, chat, or logs.
- Never share a single admin key across dev/staging/prod.
- Key rotation must be designed with rollover to avoid breaking services.

**API keys should only be used when suited to the product/threat model**; where trustworthy workload federation or short-lived credentials exist, risks from long-lived keys can usually be reduced.

### 6.2. Public/Private Keys and X.509 Certificates

A workload holds a private key and a certificate containing identity information signed by a trusted CA/issuer. Upon authentication, the receiver checks:
- Certificate chain and trust anchor.
- Certificate is unexpired and within its validity period.
- Appropriate key usage/extended key usage and certificate policies.
- Subject/SAN/service identity matches the context.
- Proof-of-possession of the private key when required by the protocol.
- Revocation status if applied by the system.
- Identity → permissions mapping at the resource.

**A certificate contains the public key, not the private key.** The private key must be protected. A certificate named `payment-service` may be valid in one trust domain, yet **must not be automatically trusted** if it comes from another CA or environment.

### 6.3. Mutual TLS (mTLS)

With mTLS, **both client and server** can present certificates and prove possession of their private keys when establishing a TLS channel. When configured properly:
- The client authenticates the server.
- The server authenticates the client workload/device.
- Data is protected on the channel.
- The authorization engine still decides whether the client has permission for the action/resource.

**mTLS solves AuthN/channel security, not authorization by itself**, and it does not guarantee that a Pod genuinely belongs to the expected service if bootstrap/certificate issuance was misconfigured.

### 6.4. OAuth 2.0 Client Credentials

For a client permitted to call an API on **its own (client/workload) behalf** rather than an end user's, the **client credentials grant** can be used with an appropriate client authentication method.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Workload client
    participant AS as Authorization server
    participant RS as Resource server
    W->>AS: Token request, client authentication + requested scope
    AS->>AS: Validate client identity, policy, allowed scope
    AS-->>W: Access token (audience/scope/expiry)
    W->>RS: Access token + API request
    RS->>RS: Verify token, audience, scope and runtime policy
    RS-->>W: Permit or Deny
~~~

Important points:
- `client_id` is a client identifier, **not a secret**.
- Client authentication may use a secret, private-key JWT, mTLS, or another supported method.
- The access token needs an appropriate **issuer, audience, expiration, and scope**.
- Do not assume a client-credentials token carries human identity.
- An **OAuth authorization grant** does not inherently carry human MFA.
- The target must check **authorization** per action/resource, not merely token validity.

### 6.5. Workload Identity Federation and Short-Lived Credentials

A workload running in environment A can obtain a **short-lived credential** for environment B because system B trusts an **issuer** of A, after checking appropriate claims/bindings.

~~~text
Workload in platform A
    -> presents signed platform identity token
    -> cloud/service B validates issuer, audience, claims and trust policy
    -> B issues scoped short-lived credential
    -> workload accesses intended resource
~~~

The advantage is reducing the need to store static cloud keys in containers/pipelines. Risk shifts to **trust configuration, issuer control, subject binding, audience, and token theft**. A trust policy allowing "any workload in the cluster/tenant" can be overly broad.

### 6.6. Managed Identity

In some clouds, the platform can provision a **managed identity** bound to a resource/program and handle part of the credential lifecycle. **Managed** does not mean permissions already adhere to least privilege or are automatically revoked across every service lifecycle event. You still need scope/role inventory, an owner, logs, and grant checks after a resource moves or is decommissioned.

## 7. SPIFFE/SPIRE: Identifying Workloads Across Trust Domains

**SPIFFE (Secure Production Identity Framework For Everyone)** describes how to identify workloads using a **SPIFFE ID** and mechanisms to prove identity in distributed systems. An illustrative identifier:

~~~text
spiffe://company.example/ns/commerce/sa/order-service
~~~

Here:
- `spiffe://` is the scheme for a SPIFFE ID.
- `company.example` is an illustrative **trust domain**.
- The subsequent path is the **workload identifier** within the trust domain, defined by the organization.
- Names/path formats are illustrative only; do not assume every SPIFFE deployment uses the same convention.

**SVID (SPIFFE Verifiable Identity Document)** is the document that authenticates a workload identity, which can be an **X.509-SVID** or a **JWT-SVID**, each with different properties/trust and use cases.

### 7.1. What Is SPIRE?

**SPIRE** is an implementation of SPIFFE capable of **workload attestation, node attestation, issuance, and rotation** of credentials according to configuration. A deployment can deliver SVIDs to workloads via the Workload API.

Distinctions:
- **SPIFFE ID:** logical identifier.
- **SVID:** proof/credential issued for the ID.
- **SPIRE:** infrastructure implementing issuance/attestation/rotation.
- **Authorization policy:** determines which SPIFFE IDs are allowed to perform actions at a target.

### 7.2. Attestation Before Issuing Identity

Issuing an SVID based solely on a process name string self-declared by the caller is unsafe. The issuance system must verify **node/workload attributes** per policy: orchestration metadata, runtime context, selectors, trust domain, deployment source, or hardware/software signals where applicable.

If an attacker can run an arbitrary workload with the same selector or modify trusted metadata, they can **obtain another service's identity**. You must protect **registration policy, node trust, issuer keys, and the attestation pipeline**.

### 7.3. Do Not Equate SPIFFE With System-Wide RBAC

A service with a valid SVID does not automatically receive `secret:read-all`. The resource server/service mesh needs **policies** binding identity to actions/resources. When a service changes teams or is decommissioned, grants tied to its SPIFFE ID must be reviewed/revoked separately, rather than simply letting the certificate expire.

## 8. Kubernetes ServiceAccount and Projected Tokens

In Kubernetes, a **ServiceAccount** is an identity object for processes running in a Pod. A Pod can receive a **ServiceAccount token** issued with configured audience/expiration; the API server or related systems verify the token according to the trust model.

### 8.1. An Illustrative Diagram

~~~mermaid
flowchart LR
    P["Pod: order-service"] --> SA["Kubernetes ServiceAccount"]
    SA --> T["Projected signed token"]
    T --> A["Trusted token verifier / federation"]
    A --> IAM["Workload principal and role mapping"]
    IAM --> API["Target API with scoped permissions"]
    API --> AUD["Audit and reconciliation"]
~~~

**Distinction:** A K8s ServiceAccount authenticates to the Kubernetes API or serves as trust input for workload federation; it **does not automatically grant roles** in cloud/SaaS. Binding must be performed via proper provider IAM/issuer trust configuration.

### 8.2. Token Projection and Security

Important practices:
- Use **projected bound service account tokens** with appropriate audience/expiration when supported.
- Do not mount Kubernetes API tokens if the workload does not need them.
- Do not share the same ServiceAccount across multiple workloads in different trust boundaries purely for convenience.
- Restrict permissions such as `pods/exec`, `serviceaccounts/token`, and Pod spec modification rights; they can allow attackers to steal or mint workload credentials.
- Protect nodes/runtime; do not treat user-set Pod labels as sufficient proof.
- Rotate and check token status per platform mechanisms.
- Separate Kubernetes RBAC from cloud resource RBAC **independently**.

### 8.3. Conceptual YAML Example

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: commerce
automountServiceAccountToken: false
~~~

The YAML above specifies **not automatically mounting the ServiceAccount token by default** for Pods using this ServiceAccount; when a token is needed for workload federation or the Kubernetes API, volume projection and the appropriate audience must be configured per the product. This is **not a complete configuration** to deploy federation or prove the Pod has been granted a cloud role.

## 9. Enrollment and Trust Bootstrap: What Does a Machine Prove When It First Appears?

The first challenge of machine identity is the **chicken-and-egg problem**: if a workload does not yet have a trusted credential, how can it request a new credential?

Bootstrap options depend on the platform:
- Managed nodes/VMs receive identity based on cloud infrastructure.
- Kubernetes service account tokens signed by the issuer.
- Agents registered and attested via node/workload selectors.
- Devices with hardware-backed keys/certificates from manufacturing/enrollment.
- CI/CD runners issued short-lived OIDC tokens bound to pipeline/job.
- Manual onboarding via PKI/CA with owner and service verification.

### 9.1. The Trust Chain Must Start From an Authoritative Source

~~~mermaid
flowchart TD
    CAT["Service catalog / deployment approval"] --> REG["Register workload + owner + environment"]
    REG --> TRUST["Node/workload/device attestation"]
    TRUST --> ISS["Trusted issuer: token/certificate"]
    ISS --> PROOF["Workload proves credential possession"]
    PROOF --> AUTH["Resource server authenticates identity"]
    AUTH --> PERM["RBAC/ABAC authorization"]
    PERM --> LOG["Auditing + revocation lifecycle"]
~~~

Not every organization immediately needs a complex attestation system, but **a client-provided service name must never be treated as trustworthy proof by itself**.

### 9.2. Where Are Keys Generated?

A private key may be generated:
- Inside an HSM/TPM or device secure enclave.
- In the runtime/agent with OS protection.
- In a PKI issuance workflow.
- In a secrets manager/key store per policy.

Each approach differs in **key exportability, rotation, trust, and compromise impact**. Hardware-backed keys help restrict private key extraction, yet **do not by themselves guarantee the code using the key is safe**.

### 9.3. Service Owner and Identity Naming

An identity needs governed metadata:

~~~text
identityId: workload-prod-commerce-order-service
ownerTeam: commerce-platform
serviceCatalogRef: service-order
environment: production
runtimePlatform: kubernetes-cluster-vn
trustDomain: company.example
status: ACTIVE
reviewAt: policy-defined
~~~

**Human-readable names** aid operations but should not be the sole authorization key if names can change or be reused. Stable IDs/bindings or verified re-registration/change mechanisms are required.

## 10. Machine Identity Lifecycle: Create, Change, and Retire

A machine identity **does not have a resignation date** like an employee, yet it has a complete lifecycle.

~~~mermaid
flowchart TD
    D["Service/project approved"] --> REG["REGISTERED"]
    REG --> ENR["ENROLLED: trust/bootstrap"]
    ENR --> ACT["ACTIVE: credential + scoped grants"]
    ACT --> ROT["ROTATING: new key/token/cert"]
    ROT --> ACT
    ACT --> CHG["CHANGED: owner, env, role, scope"]
    CHG --> ACT
    ACT --> SUS["SUSPENDED: security risk/compromise"]
    SUS --> ACT
    ACT --> RET["RETIRED: no workload need"]
    SUS --> RET
    RET --> REV["REVOKING grants, credentials, sessions"]
    REV --> VER["VERIFIED_CLOSED"]
~~~

### 10.1. Create / Enroll / Provision

- Verify **the service exists, is approved, and has an owner**.
- Record a **stable identity ID** with environment/trust domain.
- Establish issuer trust, attestation rules, and account bindings.
- Issue **credentials** appropriately.
- Provision **least-privilege roles/permissions** at the target.
- Run positive/negative API authorization tests.
- Attach expiration, rotation, and review schedules.

### 10.2. Change / Rotate / Move

- Change owner/team, service name, project, tenant, or environment.
- Scale replicas up/down, move clusters and trust domains.
- Adjust permissions as tasks change; evaluate SoD if applicable.
- Rotate certificates/keys/tokens with rollover to avoid downtime.
- Split into a new identity when the trust boundary changes significantly.
- Revoke old grants and credentials once cutover completes.
- Update the service catalog, logs, approver routes, and monitoring.

### 10.3. Retire / Deprovision

- Confirm the workload/service **is genuinely no longer needed**.
- Revoke OAuth clients/service principals, cloud roles, and direct app grants.
- Remove trust bindings, issuer mappings, or workload registrations as appropriate.
- Disable/rotate secrets, keys, and certificates; handle sessions/tokens.
- Remove scheduled automation that could recreate the identity.
- Delete or retain metadata per policy, while **never deleting required audit trails**.
- Read back target access and verify credentials are no longer accepted.

### 10.4. An Existing Account After a Dead Workload Is a Risk

Deleting a Pod does not mean:
- The OAuth client registration was deleted.
- The cloud role assignment was revoked.
- The static API key in the vault was disabled.
- An unexpired certificate is no longer trusted.
- A CI/CD secret was not copied elsewhere.

**Workload termination ≠ identity deprovisioning.** Manage **grant sources** and the **credential inventory**, not just runtime resources.

## 11. How Human Joiner–Mover–Leaver and Machine Identity Intersect

A workload typically has a **human accountable owner**, sponsor, or service team. When employees undergo Joiner/Mover/Leaver, you must assess the impact on **workload administrative permissions**, rather than assuming the workload itself must stop.

### 11.1. Human Joiner

A new engineer joining a team:
- May be granted a **viewer/operator role** per assignment.
- Must not by default view/rotate all service secrets.
- Administrative rights over service principals, workload roles, and CI/CD pipelines may require approval, MFA, and SoD.
- If assigned ownership, update the service catalog and owner authority.
- Do not allow engineers to create workload principals with `CloudOwner` without policy controls.

### 11.2. Human Mover

Lan transfers from Commerce to Finance:
1. HRIS emits an effective-dated Mover event.
2. IAM computes KEEP/REMOVE/GRANT/REVIEW for human permissions.
3. Revoke Lan's access to **Commerce CI/CD, secrets manager, cloud IAM, cluster admin, and sensitive runtime logs** if no longer justified.
4. Update the **owner/contact/escalation** for `order-service` if Lan was the owner.
5. Assess credentials Lan could previously retrieve/copy and rotate if needed.
6. **Do not delete the logical workload identity** if the service continues serving Commerce.
7. Reconcile granted access at targets and verify no impersonation path remains.

### 11.3. Human Leaver

When Lan leaves the organization:
- Disable IdP/SSO accounts and related privileged accounts.
- Remove human IAM/PAM roles into workloads/services.
- Revoke personal access tokens, keys, and certificates/credentials controlled by Lan.
- Transfer service owner/team and on-call responsibility.
- Rotate workload secrets **if there is risk Lan still knows/has access to them**, using a non-disruptive plan.
- Handle direct grants or CI/CD permissions outside the IdP.
- Do not consider Leaver complete solely because the IdP account is disabled.

**Distinction:** Leaver applies to the **human**; the service may remain **ACTIVE**. A workload only becomes **RETIRED** when the task/service truly stops according to owner/service lifecycle.

### 11.4. Service Retirement Is the Machine Equivalent of "Leaver"

We can borrow Joiner–Mover–Leaver thinking to describe:
- **Machine Joiner:** a service/job is created, registered, attested, provisioned.
- **Machine Mover:** owner/environment/role/trust changes, credentials rotate, and privileges are reduced.
- **Machine Leaver:** workload is decommissioned, grants/credentials are revoked, and lack of remaining access is verified.

This is a **lifecycle analogy**, not mandatory HRIS or SCIM semantics. One container stopping is not automatically a "Machine Leaver" if the logical service still has other replicas.

## 12. Do IdP, SSO, and SCIM Manage Machine Identities?

### 12.1. IdP/SSO Primarily Targets Interactive Human AuthN, Though With Machine Integrations

An IdP may manage:
- Human SSO (OIDC/SAML) and MFA.
- OAuth clients and service principals, depending on the product.
- Token issuers for workload federation.
- Application/group assignments.
- API authorization policies.

However, **a service account using client credentials should not be called "logging in via SSO like an employee."** Machine-to-machine flows typically lack browser redirects, end-user consent sessions, or human MFA per call.

### 12.2. SCIM Has Limitations

**SCIM 2.0** standardizes common resources like **User/Group** and provisioning operations; a provider may offer extensions. SCIM **does not provide a universal model to govern all types of machine/workload identities, issuer trust, X.509 certificates, Kubernetes ServiceAccounts, cloud roles, or sessions/tokens**.

Representing a service account as a User in one product **does not mean** every service account everywhere is fully deprovisioned by SCIM. Target-specific APIs and grant inventory are required.

### 12.3. Relationship With RBAC/ABAC

- **RBAC**: role `OrderServicePublisher` permits `orders:publish`.
- **ABAC**: only when `environment=production`, `tenant=vn`, and `resource.classification` match.
- **Trust/authentication**: verifies the caller is genuinely `order-service` in a valid environment.
- **Provisioning**: grants/revokes roles in IAM/cloud/targets.
- **Reconciliation**: ensures actual permissions match desired state.

The **SSO/token issuer** and **permission engine** may be separate systems. Being recognized by an issuer does not mean a machine should be granted every role.

## 13. RBAC and ABAC for Workloads: Right Action, Resource, and Environment

For example, `order-service` needs to:
- Read configuration belonging to the commerce namespace.
- Write order events to the appropriate queue.
- Not read raw payment data from the data lake.
- Not modify IAM policies or secrets of other systems.

~~~text
permitPublishOrderEvent =
    subject.identityId == "order-service-prod"
    AND subject.trustDomain == "company.example"
    AND subject.environment == "production"
    AND action == "orders:publish"
    AND resource.queueId == "commerce-order-events-vn"
    AND resource.tenantId == subject.tenantId
    AND validWorkloadAuthenticationContext
~~~

This is **policy pseudocode**; in practice, the issuer, token/audience, identity binding, claims, and policy data must be verified at a trusted PDP/PEP. Never trust a self-declared HTTP header like `environment=production`.

### 13.1. Role Assignment and Resource Policy

A workload may acquire permissions from:
- Service account roles.
- Group memberships.
- Cloud IAM roles.
- Resource-based policies.
- Database GRANTs.
- K8s RoleBinding/ClusterRoleBinding.
- Delegated identity/impersonation.
- Token scopes and dynamic ABAC rules.

Revoking one role while a **resource policy** or high-privilege static key remains can leave effective access intact. You must trace **grant paths**, not only direct roles.

### 13.2. Do Not Allow Workloads to Self-Escalate Privileges

Permissions like `iam:assign-role`, `serviceaccounts/token`, `secrets:read-all`, `cloud:owner`, or `policy:edit` can allow a workload to:
- Create new credentials.
- Impersonate other services.
- Grant itself higher privileges.
- Read secrets for lateral movement.
- Alter audit/logging to hide actions.

**Least privilege includes indirect escalation paths**, not just the APIs the service calls during normal operation.

### 13.3. Dynamic Attributes Do Not Automatically Remove Redundant Roles

An ABAC condition may block a permission when a workload moves from staging to production, yet **the old role at the target may still exist** and be usable via another endpoint. Unjustified entitlements must be revoked alongside request-time authorization.

## 14. Defining Environment and Tenant Boundaries

A dangerous mistake is using **the same machine identity/credential** for development, staging, and production. If staging is compromised, an attacker could obtain production credentials.

One separation approach:

| Attribute | Development | Production |
| --- | --- | --- |
| Logical identity | `order-service-dev` | `order-service-prod` |
| Trust domain/issuer | Separated by policy. | Protected production issuer/trust. |
| Resource scopes | Test queues/datasets. | Only required production queues/datasets. |
| Credential | Short-lived/dev-scoped. | Short-lived/prod-scoped, strictly protected. |
| Owner/approval | Dev owner. | Production owner + risk approval when needed. |
| Audit | Development logs. | Protected production logs/monitoring. |

### 14.1. Do Not Rely Solely on Naming Prefixes for Isolation

Appending `-prod` to an account name is insufficient if the same key or trust policy still grants access to production. Boundaries must be enforced across **issuer, trust binding, roles, resource policies, network, and runtime authorization** as appropriate.

### 14.2. Multi-Tenant Service Identity

A service may process multiple tenants. A service's valid identity must never be used as justification to access all tenants. The API must verify:
- Actor workload identity.
- Tenant/resource of the request.
- Context the workload is permitted to process.
- Delegation/on-behalf-of if the service acts for a human.
- Data-level constraints.
- Auditing of tenant and authorization decision.

## 15. Workloads Acting for End Users: Service Identity and User Context

A microservice can call APIs in two ways:

1. **App-only (machine-to-machine)**: the service calls under its own authority, e.g., a batch data aggregation job.
2. **Delegated / on-behalf-of user**: the service calls a downstream API within an authenticated user's context.

These two models **should not be mixed**.

### 15.1. App-Only

`billing-job` uses OAuth client credentials to write periodic reports. The resource server evaluates the **service principal** and scopes/app roles.

### 15.2. On-Behalf-Of User

`portal-api` receives a request from Lan and must read only documents Lan is permitted to view. If it simply uses a superuser machine credential to read every document, the application can create a **confused deputy**: broad backend privileges are abused to bypass user permissions.

Controls to apply:
- Token exchange/delegation supported by the protocol and platform.
- Appropriate audience/scope per downstream API.
- Both **workload** and **end-user** permissions checked if required by policy.
- Object/tenant-level authorization at the resource.
- Prevention of self-asserted user IDs, spoofed headers, and mis-audienced token forwarding.

### 15.3. Audit Both Entities When Needed

~~~json
{
  "action": "document:read",
  "actorWorkloadIdentity": "portal-api-prod",
  "endUserIdentityId": "person-2048",
  "targetResource": "document-882",
  "tenant": "tenant-vn",
  "result": "PERMIT"
}
~~~

Illustrative JSON. **Do not force every app-only request to have an `endUserIdentityId`**; audit semantics must match the grant type. When user context exists, avoid logging full tokens or unnecessary private data.

## 16. Credential Lifecycle: Creation, Distribution, Rotation, and Revocation

### 16.1. Do Not Treat Credential Rotation as a One-Off Project

Credentials have their own lifecycle:

~~~mermaid
flowchart LR
    G["Generate protected secret/key"] --> I["Issue/Bind to identity"]
    I --> D["Deliver via trusted channel"]
    D --> U["Use with least-privilege policy"]
    U --> R["Rotate/renew"]
    R --> U
    U --> X["Expire/Revoke"]
    X --> V["Verify old credential unusable"]
~~~

A credential inventory should capture:
- Credential ID/kind, issuer, and subject.
- Owner/service and target.
- Issued time, expiration/rotation policy.
- Storage/binding (vault, workload projection, hardware).
- Resources/audience/scopes.
- Last seen/usage telemetry when available.
- Revocation/rotation outcome and next action.

### 16.2. Rotation With Overlapping Validity

A DB client might not switch to a new key immediately upon issuance. A safe rotation workflow typically:
1. Issues the new credential.
2. Updates the workload/secret reference via secure distribution.
3. Tests valid access using the new credential.
4. Stops using the old credential.
5. Revokes the old credential.
6. Reconciles target sessions/keys and verifies no residual usage.

**Overlapping validity** helps prevent downtime, but should be brief and deadline-bound. Never leave old keys active indefinitely "just in case a rollout isn't finished."

### 16.3. Short-Lived Does Not Mean Absolutely Safe

A 5-minute token can still be stolen and used immediately; an attacker can keep requesting fresh tokens if they have compromised the workload or issuer trust. You also need:
- Attestation and issuer trust.
- Protected runtime/metadata endpoints.
- Resource scopes/audience.
- Revocation/incident response.
- Monitoring and token replay detection.
- Host/container/pipeline hardening.
- Rotation and compromise response.

### 16.4. Certificate Expiry and Revocation

An expired certificate becomes invalid during validation **if the receiver enforces it properly**. A certificate revoked before expiry may require CRL/OCSP or another PKI trust revocation mechanism; not all clients check revocation. Never claim "revoking a certificate automatically terminates all open connections."

### 16.5. Token Expiry and Session Lifetime

An OAuth JWT access token has its own `exp`; a resource server might also cache authorization or maintain sessions beyond role expiration. On machine identity Leaver/retirement, review **access/refresh tokens, client secrets, certificates, and open sessions** according to actual system behavior.

## 17. Common Machine Identity Security Risks

| Risk | How It Happens | Prevention/Mitigation |
| --- | --- | --- |
| **Hard-coded secret** | API key committed to Git or baked into an image. | Secrets manager, scanning, short-lived federation, rotate on exposure. |
| **Shared admin credential** | Multiple workloads share a single full-privilege key. | Separate identities, scoped grants, inventory. |
| **Orphaned identity** | Job deleted but cloud principal/key stays active. | Service catalog sync, lifecycle deprovisioning. |
| **Overprivileged service account** | Workload has `ClusterAdmin` just to read one config. | JEA/RBAC/ABAC scoping, policy review. |
| **Overly broad trust policy** | Any pipeline in the org can request a prod role. | Subject/audience/environment binding, approval. |
| **Token theft/replay** | Attacker steals workload token from pod/metadata. | Runtime hardening, short TTL, audience/replay controls. |
| **Certificate/private key leak** | Key copied to another host. | Key protection, revocation/rotation, attestation. |
| **Privilege escalation** | Workload creates an admin service account or edits policy. | Restrict IAM/admin permissions and enforce SoD. |
| **Confused deputy** | Backend uses its own permissions while bypassing user permissions. | Delegated context, object authorization, policy. |
| **Cross-tenant access** | Valid service calls another tenant's resource. | Tenant-aware ABAC, claims and resource checks. |
| **Stale token/session** | Role removed yet old token still accepted. | Runtime authorization, session expiry/revocation. |
| **Supply-chain compromise** | Malicious runner/CI job receives production identity. | Provenance, scoped trust, protected workflows. |
| **Device cloning** | Private key extracted and used on a rogue device. | Hardware-backed keys, attestation/rotation. |
| **Owner Leaver** | Departed employee still retains credential/workload admin access. | Human JML linked owner handover and rotation. |
| **Log forgery/erasure** | Bot permitted to modify/delete audit logs. | Immutable/separate logging, least privilege. |

### 17.1. Compromise Does Not Happen Only via Key Leakage

An attacker can **compromise the workload itself** and have the issuer mint valid new tokens. Rotating a key may not suffice; you must address **runtime compromise, trust binding, workload deployment, CI/CD source, and permissions**.

### 17.2. Device Inventory Is Insufficient for Service Identity

A VM list only shows running machines. Serverless jobs, SaaS integrations, OAuth clients, ephemeral containers, and API keys can exist **without a fixed VM**. NHI inventory must correlate multiple sources, not only server CMDBs.

## 18. Machine Identity Inventory: Knowing How Many You Have and Who Owns Them

### 18.1. Useful Fields

| Field | Meaning |
| --- | --- |
| `identityId`, `type` | Persistent identifier and NHI type. |
| `serviceCatalogRef` | Service/job/device represented by the identity. |
| `ownerTeam`, `businessOwner` | Accountable person/unit. |
| `environment`, `tenant` | Separation of dev/prod, org/unit. |
| `platform`, `trustDomain` | Cloud/cluster/issuer/PKI namespace. |
| `accountRefs` | Target accounts, service principals, K8s SAs. |
| `credentialRefs` | Key/certificate/token registrations (never store plaintext). |
| `grants`, `effectivePermissions` | Roles, direct grants, resource policies, and inherited rights. |
| `createdAt`, `lastSeenAt` | Creation/usage timestamps, which may be incomplete. |
| `rotateBefore`, `expiresAt` | Rotation/expiry schedule. |
| `reviewPolicy`, `reviewDueAt` | Risk-based access recertification. |
| `decommissionRef` | Service retirement event and revocation tasks. |
| `status` | Registered/Active/Suspended/Retired/VerifiedClosed. |

### 18.2. Data Sources for Reconciliation

- Service catalog/CMDB and application ownership registry.
- Cloud IAM/service principal lists.
- Kubernetes ServiceAccounts, RBAC bindings, and Pod `serviceAccountName`.
- OAuth client registrations and API gateway credentials.
- PKI/certificate inventory, secrets manager, and vault.
- Database technical users.
- CI/CD service connections, runners, and pipeline identities.
- Device enrollment and hardware key registries.
- Target application access logs and grants.

**No single connector guarantees visibility into every NHI.** Deduplicate via stable IDs and account bindings to avoid both missing identities and double-counting credentials of the same identity.

### 18.3. "Last Used" Alone Is Not Enough to Delete

A disaster-recovery workload may go unused for six months yet remain critical. For inactive identities:
- Verify with the service owner.
- Check run schedules, dependencies, and disaster-recovery plans.
- Determine whether it is a valid emergency capability.
- Design retirement/secret rotation without causing lockout.
- Use expiration/approval and testing rather than retaining unlimited full-privilege credentials.

## 19. Access Recertification and SoD for Machine Identities

### 19.1. Reviewers Are Not Necessarily HR Managers

Machine identities can be reviewed by:
- Service/application owner.
- Platform/security owner.
- Data owner.
- Risk/SoD reviewer depending on entitlement type.
- PAM privileged reviewer.
- Service account sponsor/team lead.

A departed employee cannot remain the certifier merely because their name sits in secret metadata.

### 19.2. Review Questions

1. Is the service still active with a valid owner?
2. Is the credential still needed, and do copies exist?
3. Do permissions exceed operational needs?
4. Are there admin/impersonation or self-grant permissions?
5. Are the trust domain, issuer, audience, and resource scope accurate?
6. Are there static keys, expiring certificates, or anomalous tokens?
7. Can it migrate to short-lived workload federation?
8. Did a recently Moved/Left human owner retain access to secrets?
9. Is there a CI/CD SoD conflict: the same identity edits code, approves, deploys, and deletes logs?
10. Upon retirement, have target permissions and sessions been blocked?

### 19.3. How Does SoD Apply to Workloads?

A pipeline that **builds artifacts**, **self-approves releases**, and **deploys to production** eliminates independent review even though it is non-human. You need:
- Separate identities/trust between build and production deploy where appropriate.
- Protected branches/approval policies.
- Artifact provenance/signatures.
- Approval from a human with independent authority.
- Deploy tokens limited to required scope and duration.
- Auditing of code revision, job ID, approver, and target.

**Never argue "a bot isn't human so it doesn't need SoD."** SoD depends on the ability to complete a sensitive chain of actions without independent checks.

## 20. Reference Architecture From Workload to API

~~~mermaid
flowchart LR
    C["Service catalog/owner"] --> REG["Register identity + policy"]
    RUN["Workload runtime"] --> ATT["Attestation/platform identity"]
    REG --> ISS["Trusted issuer / IAM"]
    ATT --> ISS
    ISS --> CREDS["Short-lived workload credential"]
    CREDS --> API["API gateway/service PEP"]
    POL["RBAC/ABAC policy"] --> API
    API --> DATA["Target resource"]
    API --> LOG["AuthN/AuthZ audit events"]
    REG --> REC["Reconciliation/recertification"]
    LOG --> REC
    REC --> REV["Revoke/reduce/rotate on change or retirement"]
    REV --> ISS
    REV --> API
~~~

### 20.1. Runtime Sequence

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Workload
    participant I as Identity issuer
    participant AS as Token service
    participant RS as Resource server/PEP
    participant AUD as Audit
    W->>I: Prove deployment/runtime identity
    I-->>W: Signed workload assertion or credential
    W->>AS: Exchange/authenticate as workload
    AS->>AS: Verify issuer, subject, audience, trust policy
    AS-->>W: Scoped short-lived access token
    W->>RS: API call with access token
    RS->>RS: Verify token + resource authorization
    RS-->>W: Permit or Deny
    RS-->>AUD: Identity, action, resource, result
~~~

This is a **conceptual** diagram. A real deployment may use direct mTLS without token exchange, or the issuer and authorization server may be the same system. Do not treat the token issuance arrow as proof that all permissions were approved.

### 20.2. The Source of Truth Is Not Always the IdP

- Logical service owner from the service catalog.
- Workload/runtime attestation from orchestrator/cloud.
- Credentials from PKI/token issuer.
- Target grants from cloud/app/DB IAM.
- Human approvers from HRIS/IGA.
- Risk/SoD policies from Security/IGA/GRC.

Define **which source is authoritative for which fields**, preventing a system from syncing stale data and re-granting revoked permissions.

## 21. Illustrative JSON Identity Record

An NHI governance record might look like:

~~~json
{
  "identityId": "workload-prod-commerce-order-service",
  "identityType": "WORKLOAD",
  "status": "ACTIVE",
  "service": {
    "catalogRef": "service-order",
    "environment": "production",
    "tenant": "tenant-vn",
    "ownerTeamRef": "commerce-platform"
  },
  "trust": {
    "platform": "kubernetes",
    "trustDomain": "company.example",
    "subjectRef": "spiffe://company.example/ns/commerce/sa/order-service",
    "issuerRef": "workload-issuer-prod"
  },
  "accounts": [
    {
      "systemRef": "orders-event-bus",
      "principalRef": "svc-order-publisher-prod"
    }
  ],
  "grants": [
    {
      "resourceRef": "commerce-order-events-vn",
      "actions": ["orders:publish"],
      "scope": "tenant-vn"
    }
  ],
  "credentialGovernance": {
    "type": "SHORT_LIVED_FEDERATION",
    "rotationManagedBy": "platform-workload-issuer"
  },
  "review": {
    "policyRef": "nhi-prod-review-v2",
    "ownerRequired": true
  }
}
~~~

**This is illustrative internal data**, not a standard SCIM, SPIFFE, Kubernetes, or OAuth schema. In practice, protect integrity and identity references; **never place private keys, client secrets, or full access tokens** into the inventory.

### 21.1. Audit Events Should Link Identity and Runtime

~~~json
{
  "eventId": "authz-2026-4381",
  "timestamp": "2026-12-02T03:15:00Z",
  "actor": {
    "identityId": "workload-prod-commerce-order-service",
    "runtimeRef": "k8s-pod-ref-77",
    "issuerRef": "workload-issuer-prod"
  },
  "request": {
    "action": "orders:publish",
    "resourceRef": "commerce-order-events-vn",
    "tenant": "tenant-vn"
  },
  "decision": "PERMIT",
  "policyRef": "orders-publisher-v4",
  "correlationId": "request-2026-9901"
}
~~~

Audits can record both logical workload ID and runtime instance when backed by trustworthy evidence; avoid logging secrets, full JWTs, passwords, private keys, or unnecessary sensitive data payloads. **Logs only hold value when targets genuinely enforce decisions** and privileged users cannot easily delete them.

## 22. Pseudocode: Enrolling and Authorizing a Machine Identity

~~~text
function enrollWorkload(serviceRef, runtimeInfo, requestedAccess):
    service = loadApprovedServiceCatalogEntry(serviceRef)
    require service.active
    require service.ownerTeamExists
    require runtimeInfo.platformAndEnvironmentAreTrusted

    identity = allocateStableWorkloadIdentity(
        serviceRef, runtimeInfo.environment, runtimeInfo.trustDomain
    )

    require attestationPolicyCanVerify(runtimeInfo, identity)
    require requestedAccess within service.approvedLeastPrivilegePolicy
    require noApplicableSoDOrPrivilegeEscalationConflict
    require approvalForSensitiveGrantsIfPolicyRequires

    registerIdentityAndIssuerBinding(identity, runtimeInfo)
    issueOrEnableShortLivedCredentialFlow(identity)
    provisionApprovedResourceGrants(identity, requestedAccess)

    actual = readTargetAccountAndEffectivePermissions(identity)
    require actual matches approvedDesiredAccess

    recordAudit(identity, service.ownerTeam, actual)
    return identity
~~~

This is **academic pseudocode**, not a directly runnable API. Production implementations need transactions/outbox, idempotency, eventual consistency, issuer trust, and retry handling.

### 22.1. Do Not Trust Self-Declared Source Code/Metadata

If a developer sends `service=payment-admin` in a JSON request, the system cannot issue the `payment-admin` identity based solely on that string. You must verify **deployment path and runtime**, code/pipeline provenance, and owner/policy where appropriate.

## 23. Pseudocode: Authenticating and Authorizing Machine-to-Machine Requests

~~~text
function authorizeMachineRequest(request, trustedNow):
    proof = validateWorkloadAuthentication(
        request.credential,
        expectedIssuer,
        expectedAudience,
        trustedNow
    )

    if not proof.valid:
        return DENY

    identity = resolveRegisteredWorkloadIdentity(proof.subject)
    if identity missing or identity.status != ACTIVE:
        return DENY

    if not trustBindingMatchesRuntimeAndEnvironment(proof, request):
        return DENY

    policy = loadCurrentTargetAuthorizationPolicy()
    if not policy.allows(
        identity,
        request.action,
        request.resource,
        request.tenant,
        trustedNow
    ):
        return DENY

    if identity.revoked or identity.serviceRetired:
        return DENY

    return PERMIT
~~~

Real systems also check **token signature/certificate chain/PoP, issuer, audience, `nbf`/`exp`, replay, transport security, scopes, and object-level authorization** depending on the protocol. If a self-contained token holds old roles without re-evaluating permissions, it can remain usable after revocation; design **revocation latency** and PEP enforcement carefully.

## 24. Deprovisioning and Revoking Machine Identity Permissions

### 24.1. Do Not Only Delete Runtime Objects

Decommissioning a workload may require removing permissions across:
- Identity/issuer registration.
- Kubernetes ServiceAccount and associated RoleBinding/ClusterRoleBinding.
- Cloud IAM/service principal role assignments.
- OAuth client registrations and app credentials.
- Secrets manager/vault policies.
- Database technical users/GRANTs.
- API gateway application permissions.
- CI/CD secrets and service connections.
- PKI certificates and device bindings.
- Scheduled jobs that might re-issue credentials.

### 24.2. Readback Actual vs Desired

~~~mermaid
flowchart TD
    RET["Service retired or access reduction approved"] --> INV["Inventory principal + all grant paths"]
    INV --> DES["Compute desired access = removed/scoped"]
    DES --> EXEC["Revoke at authoritative source"]
    EXEC --> PROP["Wait for target propagation when needed"]
    PROP --> READ["Readback roles, keys, tokens, sessions"]
    READ --> TEST{"Effective privileged action denied?"}
    TEST -->|Yes| DONE["VERIFIED_CLOSED + audit"]
    TEST -->|No| FIX["REMEDIATION_REQUIRED + owner/SLA"]
    FIX --> EXEC
~~~

A record showing `SCIM PATCH 200` or `Cloud role removed` does not guarantee:
- Static keys are no longer usable.
- Old access tokens are invalidated.
- Open DB sessions are terminated.
- Dynamic groups will not re-grant the role.
- Resource policies lack another direct path.

**Never mark `VERIFIED_CLOSED` if any access path requiring revocation remains open.**

### 24.3. Revoking Permissions Must Not Break Other Workloads

If multiple services share a principal or credential, revocation can break other systems. Before revoking:
- Analyze dependencies and owners.
- Plan separation of identities/credentials if needed.
- Establish a safe rollout/rollback plan.
- Never keep a shared admin key forever out of fear of downtime.
- Run positive tests (legitimate services still operate) and negative tests (retired service no longer has access).

### 24.4. Owner Leaver May Require Keeping the Workload While Removing Personal Access

Do not delete `billing-etl` when its administrator resigns if the job is still needed. Instead:
- Hand over owner/team.
- Remove the former owner's access in CI/CD, vault, cloud, and apps.
- Rotate credentials they could have known.
- Review service identity permissions.
- Assign a new approver for future requests.
- Reconcile after the change.

## 25. Incident Response When a Workload Credential Leaks

Suppose a short-lived token or static key of `order-service` leaks into logs.

### 25.1. Initial Triage

1. Which identity/workload is affected? Who is the owner?
2. What type of credential is it, and what are its audience/scope/expiry?
3. Are there permissions that could escalate privileges or access sensitive data?
4. Can the credential be used from outside the legitimate runtime?
5. Is there evidence of token replay, unauthorized access, or lateral movement?
6. Do multiple replicas/pipelines share the credential?
7. Was issuer/attestation trust compromised?

### 25.2. Containment and Recovery

- Revoke/disable the credential or related roles as supported.
- Rotate keys/secrets/certificates and update the workload securely.
- Block unauthorized access sources via target authorization and network controls.
- Inspect issued sessions/tokens, cloud roles, and impersonation paths.
- Preserve logs needed for investigation.
- Redeploy clean images/runners if the runtime was compromised.
- Inspect trust policies, issuer keys, CI/CD, and secret distribution.
- Read back actual access; open remediation if revocation is not immediate.
- Document postmortem/owner/lessons learned and update recertification.

### 25.3. Rotation Is Not Always Enough

If an attacker retains permission to call the token issuer as a valid workload, they can keep obtaining fresh tokens after rotation. You must **fix the source of compromise and trust binding**, not merely swap a secret string.

## 26. Test Matrix and Governance Metrics

### 26.1. Foundational Tests

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **T1** | Valid workload, token with right issuer/audience. | AuthN succeeds; AuthZ still evaluates action/resource. |
| **T2** | Token signed by untrusted issuer. | Deny. |
| **T3** | Audience not intended for target API. | Deny. |
| **T4** | Expired token/certificate. | Deny per validation controls. |
| **T5** | Only service name in header, no proof. | Not treated as an authenticated identity. |
| **T6** | Pod uses wrong ServiceAccount. | Does not receive another service's trust/permissions. |
| **T7** | Dev workload calls production API. | Deny unless explicitly allowed by policy. |
| **T8** | Workload authorized for queue A calls queue B. | Deny out of scope. |
| **T9** | `tenant-vn` service accesses another tenant. | Deny without a valid grant. |
| **T10** | OAuth client credentials token, no user. | Audited accurately as app-only, no fabricated user. |
| **T11** | Backend on-behalf-of user lacking user permission. | Deny per delegated policy. |
| **T12** | Service account has permission to self-grant admin. | Block/review privilege escalation path. |
| **T13** | Owner Mover, old admin role removed. | Former owner can no longer manage workload. |
| **T14** | Owner Leaver while job remains active. | Human access revoked; workload has new owner and continues with least privilege. |
| **T15** | Service retired, static key still active. | Fail closure; remediation. |
| **T16** | Role removed yet old JWT still permits access. | Residual access detected and addressed. |
| **T17** | Certificate rotated before expiry. | Zero service interruption; old key invalidated on schedule. |
| **T18** | Dynamic group automatically re-adds removed identity. | Regrant detected, source policy fixed. |
| **T19** | Attestation selectors spoofed. | Issuer does not issue false identity. |
| **T20** | CI/CD pipeline self-approves and deploys prod. | SoD policy blocks if independent reviewer required. |
| **T21** | Secrets manager fails during rotation. | Rollback/continuity exists without keeping old keys indefinitely. |
| **T22** | Unowned NHI discovered via reconciliation. | Remediation/owner assigned; not deleted blindly. |

### 26.2. Useful Metrics

| KPI | How to Interpret | Pitfall |
| --- | --- | --- |
| **NHI inventory coverage** | Ratio of principals/credentials mapped in inventory. | Counting only VMs while ignoring API clients/pipelines. |
| **Owner coverage** | Ratio of machine identities with owner team and business purpose. | A departed employee's name is not a valid owner. |
| **Short-lived credential adoption** | Ratio of workloads using federation/ephemeral credentials. | Short-lived tokens with overly broad trust remain risky. |
| **Credentials past rotation/expiry** | Keys/certs non-compliant with schedule. | Does not measure privilege risk inside the key. |
| **Privileged NHI count** | Number of workload principals holding sensitive permissions. | Missing direct/resource grants. |
| **Orphaned identities** | Identities lacking valid service/owner/justification. | Confusing infrequently run DR workloads with true orphans. |
| **Grant removal latency** | Time from retirement/permission change to target access blocked. | Measuring ticket closure time instead. |
| **Regrant recurrence** | Revoked permissions reappearing automatically. | Ignoring source mappings/dynamic groups. |
| **Owner-leaver transfer latency** | Time to transfer owner/revoke human admins after HR Leaver. | Deleting active, legitimate workloads unnecessarily. |
| **NHI access review completeness** | Permissions evaluated by owner/risk reviewer. | Approved review ≠ accurate actual access. |
| **Effective-access verification rate** | Revoked permissions read back/tested. | HTTP 200 is not enough. |
| **Credential compromise MTTR** | Time to block misuse and restore trust. | Counting rotation alone while ignoring runtime compromise. |

Set thresholds based on policy, data sensitivity, workload criticality, and system capabilities; no single ratio or timeframe fits every organization.

## 27. End-to-End Scenario: Deploying a Service via Cloud Federation

**Context:** A company runs `order-service` on production Kubernetes, calling a cloud queue API. The Commerce team manages the app, Security governs policy, and the platform team operates the cluster.

### 27.1. Old Design

The app uses `CLOUD_ADMIN_KEY` stored in an environment variable. The key has read/write permissions across many resources in multiple projects. Its creator transferred to another team.

Risks:
- No clear key owner.
- Can be extracted from runtime/logs or secrets.
- No audience or action restrictions.
- Former creator might still have rights to view/rotate the key.
- When the Pod dies, the key remains valid.
- Unclear whether other workloads share the key.

### 27.2. New Design

1. Register logical identity `order-service-prod` in the service catalog with an owner team.
2. Use a dedicated ServiceAccount for the Kubernetes workload.
3. Configure trust federation accepting only the exact token issuer/subject/audience.
4. Map to a cloud principal permitted only `orders:publish` on queue `commerce-order-events-vn`.
5. Issue short-lived credentials; eliminate hard-coded static cloud admin keys.
6. Enforce tenant/environment conditions at the resource server.
7. Log actor workload, runtime, resource, action, and decision.
8. Test that the right queue gets Permit and other queues get Deny.
9. Rotate/revoke the old admin key after confirming no workload still depends on it.
10. Periodically review permissions and ownership.

### 27.3. When the Service Changes Owner

The Commerce team changes the accountable owner. No new identity is needed if the **logical service/trust boundary has not changed** and policy permits. Update the owner, remove old human grants, rotate at-risk credentials, and check approvals/SoD.

### 27.4. When the Service Retires

The owner confirms no production deployments/consumers remain. IAM/Platform:
- Delete/disable workload registration and federation trust where appropriate.
- Remove cloud roles/resource grants.
- Revoke client registrations/old keys/certificates.
- Verify targets no longer accept old tokens.
- Delete scheduled jobs/CI tasks that could re-issue credentials.
- Retain audit/evidence per policy.
- Mark `VERIFIED_CLOSED` only when no access paths remain outside desired state.

**Lesson:** Machine identity provides attribution and trust, but security value comes from **binding the right identity to the real workload, granting least privilege, and verifying the lifecycle**.

## 28. Scenario: Service Account Shared Across Multiple Jobs

**Context:** Three jobs (`export-customer`, `billing-etl`, and `support-report`) share one database user `svc-data-admin`.

### 28.1. Problems

One job only needs `SELECT` on a summary table, another needs `INSERT`, and the third exports sensitive data. Because they share a DB user:
- Cannot distinguish which job ran a statement from the DB account alone.
- A secret leaked in one job impacts all three.
- Cannot revoke export rights without breaking the other jobs.
- Hard to determine the owner when one job retires.
- Large blast radius for credential rotation and password leaks.

### 28.2. Remediation Plan

- Create separate principals/credentials per job or logical trust boundary.
- Assign exact table/schema/tenant permissions.
- Use managed/workload identity if the database and environment support it.
- Update workflows and run positive/negative tests.
- Migrate jobs one by one to new identities, revoking the shared admin credential last.
- Document owner/capabilities and review schedule.
- Verify the old account no longer holds effective admin access.

**A separate account is not always needed per replica**, but **workloads differing in function, owner, or security boundary** generally should not share a single all-powerful secret.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating an API key as a complete identity. | No owner, service mapping, or lifecycle. | Separate NHI inventory, trust, credentials, and grants. |
| One cloud admin key for all workloads. | Large blast radius, difficult revocation. | Scoped workload identities and short-lived credentials. |
| Using human accounts for production automation. | Breaks on resignation, lacks accountability. | Dedicated workload principals, separated from human admins. |
| Trusting ServiceAccount names without attestation. | Caller self-claims another identity. | Verified issuer/subject/workload binding. |
| Treating Client ID as a secret. | Easy to neglect protecting the actual credential. | Distinguish identifiers from secrets/proofs. |
| Having a certificate allows calling every API. | AuthN confused with AuthZ. | RBAC/ABAC at the resource. |
| Assuming mTLS guarantees safe code. | Compromised workload still uses valid cert. | Runtime hardening/attestation/monitoring. |
| Not validating JWT audience/issuer. | Tokens for other APIs can be abused. | Validate issuer/audience/expiry/signature. |
| Trusting client-supplied `tenantId`. | Cross-tenant access. | Bind identity and resource-side tenant policies. |
| Sharing the same workload identity across dev and prod. | Cross-environment lateral movement. | Separate trust/credential/permission boundaries. |
| Granting K8s `cluster-admin` to read one ConfigMap. | Overprivilege. | Specific namespace RBAC. |
| Ignoring role hierarchy/direct grants. | Residual privileges after role revocation. | Effective-grant path inventory. |
| Deleting only the Pod when a service retires. | Account, key, and roles stay alive. | End-to-end deprovisioning. |
| Rotating while leaving old static secrets active. | Leaked credential remains usable. | Revoke old credential + readback. |
| Token expiration longer than assignment. | Residual access. | Short TTL/revocation/runtime authorization. |
| Deleting running workloads on Owner Leaver. | Service outage. | Owner handover and human access revocation. |
| Not transferring approval authority on owner change. | Bot has a paper owner with no accountable person. | Service catalog ownership lifecycle. |
| Assuming NHIs don't need SoD because they aren't human. | Pipeline self-codes, approves, and deploys. | Separation of roles and independent approval. |
| Relying on SCIM to manage all machine identities. | Misses cloud/K8s/PKI/API keys. | Provider-specific discovery/provisioning. |
| Counting only expiring certificates. | Misses overly broad roles and orphaned principals. | Risk-based recertification. |
| Treating long idle `last-used` as safe to delete. | Breaks disaster-recovery jobs. | Verify owner/dependencies and DR readiness. |
| Logging full tokens in audit trails. | Credential leakage via logs. | Redact, use token/credential references. |
| Closing deprovision tickets on HTTP 200. | Targets still retain residual access. | Readback and effective-access verification. |

## 30. Practical Machine Identity Management Checklist

### 30.1. Registration and Provisioning

- [ ] Every machine identity has a **logical ID, type, owner team, and business purpose**.
- [ ] Distinguish workload identity, account, principal, and credential.
- [ ] Clear account/target mapping; never infer identity from arbitrary email/service names.
- [ ] Trust issuer/attestation and subject bindings are verified.
- [ ] Separate dev/staging/prod, tenants, and security boundaries appropriately.
- [ ] Never use human usernames/passwords as regular job credentials.
- [ ] Prefer short-lived credentials/federation where appropriate.
- [ ] Never commit secrets/private keys/tokens into repositories or images.
- [ ] Enforce RBAC/ABAC scoped permissions; restrict direct grants and escalation paths.
- [ ] Targets verify issuer, audience, expiry, signature/PoP, and object authorization.
- [ ] Positive/negative tests and audits capturing actor/service/resource.

### 30.2. During Lifecycle

- [ ] Inventory covering cloud/K8s/DB/OAuth/PKI/CI/CD/API keys.
- [ ] Rotation/renewal/expiry policies and safe rollover.
- [ ] Owner/team changes trigger authority updates and grant reviews.
- [ ] Human Mover/Leaver triggers revocation of former owner's workload admin rights.
- [ ] Active workloads are not deleted merely because a human owner left.
- [ ] Service replatforming/renaming/tenant moves undergo trust revalidation.
- [ ] Machine identities undergo risk-based access recertification.
- [ ] SoD and independent approvals apply to privileged bots/pipelines.
- [ ] Monitoring for token misuse, credential exposure, and regrant drift.
- [ ] On runtime compromise, address trust sources rather than just rotating keys.

### 30.3. On Decommissioning

- [ ] Owner confirms the workload/service is retired.
- [ ] Remove OAuth clients, service principals, cloud roles, and K8s/DB grants.
- [ ] Revoke static secrets, certificates, keys, and trust bindings.
- [ ] Check active sessions/tokens per system capabilities.
- [ ] Prevent CI/CD/jobs or dynamic policies from re-provisioning permissions.
- [ ] Read back target grants and test effective access.
- [ ] Do not accidentally remove permissions of valid workloads sharing a resource.
- [ ] Audit logs capture decision, executor, source, timestamp, target, and result.
- [ ] If permissions remain, assign an owner/remediation/SLA.
- [ ] Mark `VERIFIED_CLOSED` only when no access paths requiring revocation remain.

## 31. Self-Check Exercises

### 31.1. Exercise A — Identity or Credential?

An application only has `API_KEY_PROD` copied across three jobs, nobody knows who created it, and no inventory exists. Is that key a fully governed machine identity? Distinguish **logical identity, account, credential, owner, and authorization**.

### 31.2. Exercise B — Kubernetes ServiceAccount

Pod `order-service` uses the `default` ServiceAccount with `cluster-admin` and a cloud account with `Owner`. Describe the grant sources/escalation paths to inspect, design a dedicated ServiceAccount, and scope an appropriate cloud role.

### 31.3. Exercise C — OAuth Client Credentials

A backend uses `client_id` and `client_secret` to obtain an access token and call an API. Why is a human SSO session not required per request? Which token fields must be checked, and why shouldn't `client_id` be treated as a secret?

### 31.4. Exercise D — mTLS Certificate

A service presents a valid certificate issued by an internal CA, yet requests `payments:refund` when its purpose is only reading orders. What should the resource server do? Distinguish mTLS AuthN from RBAC/ABAC AuthZ.

### 31.5. Exercise E — Owner Mover

An engineer managing `billing-etl` moves from Finance Data to Security. Which human grants must be revoked, how should ownership be updated, when must the workload secret rotate, and why shouldn't the running job be deleted?

### 31.6. Exercise F — Owner Leaver

The creator of a cloud service principal has resigned. The principal still serves production. How should the organization inspect role assignments, secret exposure, CI/CD, tokens, and ownership before concluding that person's offboarding?

### 31.7. Exercise G — SPIFFE Trust Domain

An attacker runs a Pod on an untrusted cluster and sets the label `app=order-service`. Why must `spiffe://company.example/ns/commerce/sa/order-service` not be issued based on the label alone? Suggest node/workload attestation and issuer trust steps.

### 31.8. Exercise H — Static Key and Rollover

A DB job uses a password stored in a script from two years ago. Build a plan to separate identity, reduce table permissions, create new keys/credentials, migrate the job, and revoke the old credential without interrupting data processing.

### 31.9. Exercise I — API Acting for End Users

`portal-api` uses a machine admin credential to read documents on Lan's behalf. How do you prevent a confused deputy and ensure both **workload and user** have sufficient permissions for the right tenant/document?

### 31.10. Exercise J — Review and Retirement

The service catalog marks `export-customer` as retired, yet its OAuth client remains active and `report:export-all` in SaaS was never removed. Describe desired-state reconciliation, revocation, and safe negative testing to reach `VERIFIED_CLOSED`.

### 31.11. Exercise K — Short-Lived Certificate and Token Replay

A workload has a 5-minute JWT TTL, yet an attacker compromised the runner and keeps requesting fresh tokens. Why is shortening TTL insufficient? Analyze attestation, runner trust, policy binding, and compromise response.

### 31.12. Exercise L — NHI Metrics

An organization reports "100% of ServiceAccounts have owners," yet 200 static cloud keys and 80 OAuth clients are unlisted. What is the true inventory coverage? Propose multi-source reconciliation and how to separate logical identities from credentials to avoid miscounting.

**Key takeaway:** A **machine identity** is a trusted identity for a **workload, service, device, or automated task**, not merely an API key or certificate. Separate **identity, account, principal, credential, authentication, authorization, and owner**; govern trust/attestation, issuer/audience, mTLS/OAuth federation, RBAC/ABAC, and target permissions. In IAM **Joiner–Mover–Leaver**, events affecting **human administrators** must trigger a review of their access to workloads, while **workload identities** follow their own lifecycle from registration to retirement. Only when **grants, credentials, sessions/tokens, and access paths** are properly provisioned, governed on change, and **revoked with readback, reconciliation, and audit** can an organization prevent **orphaned machine identities and residual privileges**.
