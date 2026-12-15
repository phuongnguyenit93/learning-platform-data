# Service Identity

> **Chapter:** Identity Model  
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE  
> **Scope:** Service identities in Identity and Access Management (IAM), specifically how to identify and control non-human actors across the Joiner–Mover–Leaver (JML) lifecycle.

## 1. Why Does a Service Also Need an Identity?

When an employee accesses an application, the system needs to know who the person is and what they are allowed to do. The same question arises when **one program calls another program**:

- The ordering service reads product details from the inventory service.
- A backup job writes data to a storage repository.
- A CI/CD pipeline deploys a new release to a testing environment.
- An application running on Kubernetes reads a secret from a secrets manager.
- A scheduled data synchronization process runs without any human logged in.

These actors must be authenticated and authorized, even without a human name, interactive login password, or employee directly operating at call time.

A **service identity** is a managed identity for a service, automated program, or workload so systems can recognize the technical actor, assign permissions to it, and log its actions. Service identity is a key category of **non-human identity (NHI)**.

For example, if both the payment application and the email-sending application use the same shared administrative key, logs only show "the administrative key was used." Systems struggle to tell which application performed an action, limit permissions per application, or revoke one application without disrupting the other.

Instead, each workload has its own identity and permissions:

| Workload | Representative Identity | Required Permissions |
|---|---|---|
| Payment service | payment-api-prod | Submit charge requests via the payment API |
| Email service | notification-worker-prod | Send emails via the notification service |
| Backup job | backup-job-prod | Read backup sources and write to the designated backup area |
| Deployment pipeline | deploy-pipeline-staging | Deploy releases to the staging environment |

When the email service must be locked down, the organization can disable its identity without rotating credentials or revoking permissions for the payment service.

## 2. Distinguishing Identity, Principal, Account, Credential, and Permissions

The five concepts below are related but not synonymous:

| Concept | Question Answered | Example |
|---|---|---|
| **Service identity** | Which technical actor is operating? | Order-processing workload of the sales system |
| **Security principal** | Which entity is recognized by the security system for policy evaluation? | Principal identifying the order-processing app in an IdP/IAM |
| **Service account** | Which account does the platform use to represent the process? | Kubernetes ServiceAccount or an application service account |
| **Credential** | How does the actor prove its identity? | mTLS certificate, short-lived token, secret key, or API key |
| **Entitlement / role / policy** | What is the actor allowed to do, and on which resources? | Read-only access to the production order queue |

One **service identity** may map to one or more principal/account objects across systems. One principal may use different credentials over time. Permissions, meanwhile, are the set of policy decisions attached to the principal or its attributes.

Therefore, **a credential is not an identity**: changing a secret key does not change the authorized subject. Conversely, disabling an account on one platform does not guarantee that independent credentials or local permissions on other platforms have been invalidated.

### 2.1. Service Account, Service Principal, and Workload Identity

These three terms frequently appear in documentation but refer to different layers:

- **Service account:** an account intended for software or automation rather than an individual user. Depending on the platform, it may be a standalone identity object, a technical username, or a Kubernetes ServiceAccount object.
- **Service principal:** a principal used by an identity/authorization system to represent an application or workload. This is typically the object that receives roles and policies in a specific IAM system.
- **Workload identity:** a mechanism or model that binds an identity to a running workload, often relying on the execution environment and short-lived tokens rather than long-lived shared secrets.

Exact names and relationships depend on the provider. Do not assume a "service account" in every environment has the same login, synchronization, token issuance, or policy assignment capabilities.

### 2.2. Human Identity vs. Service Identity

| Aspect | Human Identity | Service Identity |
|---|---|---|
| Authoritative source | HR, contracts, customer/partner systems | Application catalog, config repositories, CI/CD, approved system owners |
| Authentication proof | Password, passkey, MFA, device | Workload token, certificate, federated identity, secret |
| Owner | Identified person; has a manager or business unit | Team/individual accountable for operations and approvals |
| Change events | Hiring, role transfer, offboarding | App creation, environment/function change, team transfer, decommissioning |
| Risk indicators | Stale accounts, excess rights, anomalous logins | Long-lived secrets, unowned keys, overly broad privileges, retired workloads retaining rights |
| Lifecycle termination | Block access for individuals leaving the organization | Revoke trust, credentials, permissions, accounts, and dependencies of retired workloads |

A service identity **cannot complete interactive MFA like a human user**. Instead, the system must verify workload provenance and runtime environment using appropriate mechanisms such as certificates, short-lived tokens, or identity federation between platforms.

## 3. Minimum Data Model for a Service Identity

Merely having an account name like "bot-prod" is insufficient for lifecycle management. A service identity record should contain at least:

1. **Stable ID** for cross-system referencing, avoiding reliance on mutable display names.
2. **Type and purpose:** web service, batch job, pipeline, agent, partner integration, etc.
3. **Owner:** operations team, approver, system owner; with a designated successor if the primary owner leaves.
4. **Scope:** application, environment (dev/staging/prod), tenant, target systems, and consumed resources.
5. **Identity issuance source:** the workload runtime platform or authoritative system issuing/recording the identity.
6. **Authentication method:** federated token, managed identity, mTLS, secret, or API key; expiration dates and rotation method if applicable.
7. **Permissions and conditions:** roles, scopes, resource constraints, validity period, and access context.
8. **Lifecycle state:** proposed, approved, active, suspended, retired, revocation verified.
9. **Governance trail:** creation request, approvals, last update, last used timestamp, review outcomes, and revocation evidence.

The example below is an **illustrative model**, not a mandatory schema for any IAM platform:

~~~json
{
  "identityId": "svc-4d71",
  "displayName": "inventory-sync-prod",
  "kind": "WORKLOAD",
  "application": "inventory-platform",
  "environment": "production",
  "ownerTeam": "platform-integration",
  "ownerContact": "team-owned-oncall",
  "trustSource": "production-kubernetes-cluster",
  "subject": "system:serviceaccount:inventory:sync-worker",
  "allowedAudience": "inventory-api",
  "authenticationMethod": "WORKLOAD_IDENTITY_FEDERATION",
  "entitlements": [
    {"resource": "inventory-api", "action": "read:stock"}
  ],
  "status": "ACTIVE",
  "reviewRequired": true
}
~~~

In this example, *subject* identifies the workload inside Kubernetes, while *audience* is the intended recipient service for the token. Whether the system genuinely trusts the subject and audience must be enforced by a controlled trust configuration, not merely by self-declared JSON data.

**Key principle:** distinguish the **canonical identity in the IAM catalog** from the **technical identifier on each platform**. These two identifiers may have different string formats, but must map clearly for permission tracing and revocation operations.

## 4. How Is a Service Identity Authenticated?

In the general model, a workload proves it is a registered actor; the authentication system validates the proof and grants access or issues a token for calling target resources.

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant T as Trust Platform / IdP / STS
    participant A as Target API
    participant L as Audit log
    W->>T: Provide workload proof
    T->>T: Verify issuer, subject, audience, trust policy
    T-->>W: Short-lived, scoped token
    W->>A: Call API with token
    A->>A: Verify signature, expiry, audience, permissions
    A-->>W: Return result or deny
    A->>L: Log principal, action, resource, decision
~~~

This diagram shows a general model: if mTLS or API keys are used, the authentication steps and credential delivery differ. Environments may use one or multiple identity management systems rather than a single monolithic IdP.

### 4.1. API Keys or Static Secrets

A service may be issued an API key or client secret to prove permission to call an API. The advantage is ease of integration, but the risks lie in long lifetimes, duplication potential, and difficulty tracking where the secret is used.

If static secrets are unavoidable:

- Issue separate secrets per workload, environment, and purpose; avoid a single company-wide secret.
- Store in a secrets manager or dedicated protected storage; never commit to repositories, container images, documentation, or logs.
- Restrict permissions, narrow allowed caller sources, and set expiration dates if supported by the platform.
- Design safe rotation, including a transition period and verification that the old credential is disabled.
- Monitor for anomalous usage or keys existing without an owner.

Do not rely solely on an API key to assert which application is acting if multiple applications can read or copy that key.

### 4.2. OAuth 2.0 for Machine-to-Machine Communication

In the **client credentials** flow, a registered client authenticates with the authorization server to request an access token for an API. The token may include scopes matching the service's purpose, such as read access to inventory data.

Key distinctions:

- Client credentials represent a **client/application**, not a signed-in human user.
- The authorization server decides token issuance; the API must still validate token signature/verification, issuer, audience, expiration, and required permissions.
- Client authentication methods (secret, private key, mTLS, etc.) and credential lifecycles must be managed separately.
- Still-valid tokens may continue working depending on system policies and revocation support, even after account configurations change.

Do not hardcode static tokens into source code or treat an access token as a permanent, endlessly reusable identifier.

### 4.3. Workload Identity Federation and Short-Lived Credentials

Where supported, systems can **trust identities issued by the execution environment**: such as a CI/CD job token or a Kubernetes service account token. The workload exchanges that proof for a token to access external resources per policy.

This approach generally reduces the need to issue long-lived secrets per job. However, federated identity is only secure when trust relationships are tightly constrained:

- **Issuer:** the proof issuer must be trusted.
- **Subject:** restricted to the designated workload/repository/namespace/service account.
- **Audience:** the token must be issued for the appropriate recipient.
- **Lifetime:** short-lived tokens; receivers validate expiration.
- **Context:** environment, deployment branch, tenant, or other supported conditions.

Example: a production deployment job is authorized only when the token originates from a designated workflow running on an approved branch/tag; workflows on test branches must not inherit production permissions.

### 4.4. Certificates and mTLS

With **mutual TLS (mTLS)**, both client and server can present certificates to authenticate both ends of communication. A workload identity system can issue short-lived certificates bound to service identities, reducing the risk of manual key distribution.

In a **SPIFFE** model, workloads receive a SPIFFE ID and use a corresponding trust framework, such as SPIRE, to issue and rotate identity documents. This is a design option, not a mandatory requirement for every IAM system.

**Successful authentication still does not imply authorization to perform every action.** Resource-level and conditional authorization remains required at the API or access control layer.

## 5. Service Identity in the Context of IdP, SSO, SCIM, RBAC, and ABAC

IAM components are often mentioned together but perform distinct roles.

| Component | Contribution to Service Identity | Key Caveats |
|---|---|---|
| **IdP / IAM** | Registers principals, manages trust relationships, credentials, roles, and issues tokens depending on platform | Must track which principal represents which workload |
| **SSO** | Primarily supports centralized interactive user sign-in to applications | Does not automatically provision identities for workloads or revoke API keys and M2M sessions |
| **SCIM** | Can automate account and group provisioning where supported by target systems | Does not inherently manage all service principals, workload tokens, or cloud permissions across platforms |
| **RBAC** | Assigns predefined roles to service principals | Overly broad roles create high risk if a workload is compromised |
| **ABAC** | Evaluates decisions from identity, resource, action, and context attributes | Policy attributes must come from trusted sources |
| **Access review / audit** | Verifies permissions and owners remain appropriate; preserves evidence | Must complete revocation execution, not stop at clicking "approved" |

### 5.1. RBAC: Role-Based Permissions for Services

For example, IAM assigns the "inventory-reader" role to the inventory sync service. The role permits reading stock levels and forbids changing prices or deleting products.

Advantage: roles are easy to manage consistently across many workloads with similar responsibilities. Disadvantage: if a role bundles both read and write rights just to serve a couple of apps, every workload assigned that role receives excessive permissions.

### 5.2. ABAC: Restricting Access by Attributes and Context

In multi-environment setups, additional conditions can be enforced:

- Principal attributes: **environment = production**, **service = inventory-sync**.
- Resource attributes: **project = inventory**, **environment = production**.
- Action: **read** only.
- Usage conditions: token issued by a trusted issuer, matching audience, active principal.

RBAC typically answers **what this role can do**; ABAC adds **under what conditions and within which scope**. Systems can combine both if supported by the platform.

### 5.3. Two Identities in an "On-Behalf-Of User" Request

Suppose a user logs into a website to download a report. The backend calls a report-generation API. For auditing, two aspects must be distinguished:

1. **Service identity:** which workload's permissions did the backend use to call the API?
2. **Requester identity:** which human initiated the action, and are they authorized to read the report?

If the backend uses a broadly privileged service identity and trusts all client-supplied inputs, authorization flaws easily arise. If protocols support delegated access or token exchange, delegation must be formally verified; never treat a self-declared header as proof of user identity.

Logs should reflect both the **technical actor** and the **initiator/delegated context**, consistent with permissible data logging levels.

## 6. Joiner–Mover–Leaver Lifecycle for Service Identities

JML does not apply only to employees. A service identity is also created when a workload is introduced, modified when its duties or environment change, and revoked when the workload ends.

| Stage | Example Event | Required Controls |
|---|---|---|
| **Joiner** | Registering a new microservice or integration job | Valid owner, purpose, trust source, least privilege, approval, and provisioning evidence |
| **Mover** | Changing owning team, adding APIs, switching runtime environment, or splitting systems | Re-evaluate current permissions, update trust/credentials, revoke unneeded old permissions |
| **Leaver** | Decommissioning a service, deleting a pipeline, ending an integration contract | Block identity usage, revoke credentials and permissions, handle dependent resources, reconcile target systems |

### 6.1. Joiner: Register the Service Before Granting Access

Reference workflow:

1. **Creation request:** the system owner provides the application, purpose, owner, environment, and target resources.
2. **Workload provenance verification:** bind the service to an approved repository, pipeline, cluster, or runtime platform.
3. **Policy evaluation:** select least-privilege rights, validity period, environment, and conditions; check for role conflicts if relevant.
4. **Identity and credential issuance:** prefer mechanisms without long-lived secrets where infrastructure supports it; if secrets are used, enforce storage and rotation policies.
5. **Target verification:** test authorized access and confirm out-of-scope actions are denied.
6. **Operational registration:** add to inventory with owner, review date, and alerting hooks.

Identities must follow formal workflows before receiving production access. Avoid allowing engineers to create admin-level service accounts manually and share them via chat messages.

### 6.2. Mover: Changing Without Accumulating Privileges

A job that previously only read test tables is reassigned to aggregate financial reports. Adding read rights to financial data without revoking old test permissions creates **residual access**.

A service Mover may require:

- Updating the accountable person/team and verifying the successor takes over management.
- Reviewing old and new permissions against duties, resources, and environments.
- Updating issuer/subject/trust policies if the workload moves to another cluster or pipeline.
- Rotating/revoking old credentials when architecture, secret custodians, or integration endpoints change.
- Bounding overlap windows to maintain service continuity, with explicit approval and deadlines.
- Verifying that permissions in old systems are actually revoked.

Using a single privileged identity across **dev, staging, and production** blurs environment boundaries. Principals and permissions should generally be separated across environments with different trust scopes and risk impacts.

### 6.3. Leaver: Stopping the Workload Does Not Equal Revoking Access

When a service is undeployed, its service identity may persist in the IdP, cloud IAM, API gateway, or target systems. The lifecycle must be closed with verification:

1. Confirm the service is no longer needed, who approved decommissioning, and dependent systems.
2. Block issuance of new sessions/tokens as supported by the systems.
3. Revoke trust bindings, roles, groups, policies, and entitlements at every target.
4. Disable/revoke associated secrets, API keys, SSH keys, certificates, and federation configurations.
5. Address remaining lifetimes of already issued tokens/sessions; apply emergency controls if risk warrants.
6. Transfer ownership of resources (data, queues, jobs, artifacts) as planned.
7. Reconcile status across every system and track pending revocations.
8. Preserve audit evidence before removing technical records per retention policies.

A revocation event may succeed in the cloud while remaining incomplete in a legacy application. IAM must reflect **partial revocation** and assign remediation ownership rather than declaring the whole system "disabled."

## 7. Practical Example: Identity for a CI/CD Job

An organization uses an automated pipeline to deploy a web API to production. Previously, the pipeline stored a non-expiring cloud access key with account-wide administrative privileges.

### 7.1. Weakness Analysis

- **Poor traceability:** when all jobs share one key, audits cannot determine which workflow acted.
- **Overly broad permissions:** the key can modify resources unrelated to the web API.
- **Long-lived secret:** if leaked in logs, environment variables, or artifacts, attackers can keep using it.
- **Ineffective Leaver:** deleting the pipeline does not necessarily delete previously issued keys.

### 7.2. Redesigning with the Service Identity Model

~~~mermaid
flowchart LR
    A[Approved pipeline] --> B[Workload identity token]
    B --> C[Trust policy checks issuer, subject, audience]
    C --> D[STS / token service]
    D --> E[Short-lived credentials]
    E --> F[Deploy role scoped to app resources]
    F --> G[Deployment management API]
    G --> H[Principal and deployment logs]
~~~

Solution when infrastructure supports workload federation:

- Each pipeline/environment is distinctly identified, such as separate identities for staging and production.
- The trust system accepts tokens only from approved workflows and contexts; arbitrary pipelines cannot obtain production rights.
- Deployment permissions cover only the target resources needing updates, not broad admin roles.
- Tokens are short-lived, issued per job run, with no long-lived access keys stored in the repository.
- Logs record the workload principal, workflow, deployment, and permissions used.
- When the pipeline is retired, revoke trust bindings and roles, and reconcile to ensure no residual access remains.

**When federation is not yet possible**, a service principal can still be used with secrets-manager-backed credentials, rotation, least privilege, and monitoring. The goal is controlling the lifecycle and provenance of access.

## 8. Practical Example: Kubernetes ServiceAccount and Cloud Permissions

A Pod in the **orders** namespace needs to read a cloud queue. A Kubernetes ServiceAccount assigns a Kubernetes identity to the Pod. Depending on the cloud platform, trust relationships can be configured so the workload uses that identity to request cloud permissions.

Basic structural manifest example:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-consumer
  namespace: orders
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-consumer
  namespace: orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-consumer
  template:
    metadata:
      labels:
        app: order-consumer
    spec:
      serviceAccountName: order-consumer
      containers:
        - name: worker
          image: registry.example.org/orders/consumer:1.0.0
~~~

This YAML snippet only illustrates how a Pod uses **a specific Kubernetes ServiceAccount**; **it does not configure cloud permissions or trust federation on its own**. Platform-specific identity and policy configurations must be added, including constraints on issuer, namespace, service account subject, audience, and resource permissions.

Important notes:

- A Kubernetes ServiceAccount does not imply "cloud access" by default; cloud access exists only when integration mechanisms and policies are configured.
- Do not share a single ServiceAccount across Pods with different functions and trust levels.
- Kubernetes RBAC permissions and cloud API permissions are **two separate authorization domains** requiring independent control.
- Deleting a Pod may leave the ServiceAccount, cloud principal, or trust relationship intact; manage their lifecycles as independent objects.
- Avoid logging Pod tokens or copying tokens into unapproved environments.

## 9. Auditing and Detecting Residual Service Identities

A service identity can retain access even without a traditional human "owner." Therefore, organizations need a **complete NHI inventory** reconciled against running systems.

### 9.1. Signals Requiring Review

| Signal | Common Cause | Remediation Direction |
|---|---|---|
| Service account without an owner | Creating team dissolved or manager left | Verify actual workload, assign an owner, or schedule revocation |
| Long-lived, unrotated credentials | Reliance on static secrets | Evaluate replacing with short-lived tokens; perform tested rotation |
| Production rights on staging workload | Roles copied across environments | Separate principals, roles, and trust per environment |
| Prolonged inactivity | Workload stopped or runs very rarely | Confirm with system owner and schedule before disabling |
| Key used by multiple systems | Shared account for integration convenience | Create separate identities for independent tracing and revocation |
| Legacy API permissions remain after IdP lock | Missing provisioning/revocation integration | Verify and remediate directly at target application |
| Token used with wrong audience or source | Overly broad trust config, token misuse | Check issuer/subject/audience and tighten policies |

**Lack of recent logins is not enough to delete an account immediately.** Some jobs run quarterly or during emergencies. Combine technical evidence with owner confirmation and fallback plans.

### 9.2. Recommended Audit Evidence

A grant/change/revocation record for a service identity should trace:

- **Event source:** application request, ticket, deployment, or decommissioning decision.
- **Owner and approver:** who is accountable for usage, who approved sensitive rights.
- **Actor and entitlement:** identity ID, resource, action, conditions, effective timestamp.
- **Execution:** which systems received the change, success/failure status, reconciliation reference.
- **Final outcome:** readback showing permissions were actually granted or revoked.
- **Investigation trail:** correlation ID linking business request, deployment, and target resource logs.

Illustrative event structure:

~~~json
{
  "eventId": "iam-nhi-0217",
  "identityId": "svc-4d71",
  "eventType": "REVOKE_ENTITLEMENT",
  "trigger": "WORKLOAD_RETIRED",
  "approvedBy": "service-owner",
  "targetResource": "inventory-api",
  "requestedPermission": "read:stock",
  "executionStatus": "SUCCESS",
  "verificationStatus": "CONFIRMED_REVOKED",
  "correlationId": "change-2981"
}
~~~

Illustrative data excludes tokens, private keys, or raw credentials. Production logs must comply with data protection policies, retention schedules, and audit access controls.

### 9.3. Evaluation Metrics

Useful metrics to track over time:

1. **Percentage of identities with valid owners** out of total discovered service identities.
2. **Percentage of NHIs using short-lived credentials or secretless mechanisms**, with clear denominators and exceptions.
3. **Number of out-of-policy entitlements** detected after workload changes or retirements.
4. **Verified revocation time** from the Leaver effective timestamp until target resources confirm removal.
5. **Access review completion rate**, counting actual execution of decisions rather than approval clicks alone.
6. **Number of identities/credentials no longer tied to active workloads** after reconciling with system owners.

Metrics should be segmented by environment and sensitivity; minimizing the raw count of identities should not be the goal, as forcing many services to share one identity increases risk.

## 10. Common Design Pitfalls

### "Sharing one account across all services is easier to manage"

It may mean fewer accounts in the short term, but it hinders per-workload traceability, prevents independent revocation, and leads to overly broad permissions. Separate identities along trust and functional boundaries.

### "Service accounts don't need owner verification"

A non-human account still requires an **accountable person/team**. Without an owner, no one has context to approve changes, confirm ongoing need, or handle credential incidents.

### "Any API should accept a valid token"

Incorrect. Target APIs must verify issuer, audience, expiration, and required permissions. A token intended for API A should not automatically work at API B solely because its signature is valid.

### "Service identity is just an account in the IdP"

Incomplete. It also encompasses the actual workload, trust bindings, local permissions, credentials, environment, owner, and reconciliation evidence in target systems.

### "Deleting the Deployment completes Leaver"

The Deployment may vanish while the ServiceAccount, cloud principal, secrets, policies, or issued tokens remain. All of these objects must be reviewed under their respective lifecycles.

### "Rotating secrets is always enough"

Rotation limits how long a leaked key stays valid, but does not fix overly broad privileges, shared accounts, or misconfigured trust policies. Controls must cover **identity, authorization, credentials, lifecycle, and auditing**.

## 11. Service Identity Design Checklist

Use these questions when onboarding a service, bot, or pipeline into IAM:

| Question | Indicator of Readiness |
|---|---|
| Which workload needs an identity? | Clear application, runtime, environment, and purpose |
| Who is the owner and who approves rights? | Team/individual owner, backup contact, and approval workflow |
| How does it prove its identity? | Clear trust mechanism; minimal long-lived secrets; rotation/expiry where needed |
| What may it access? | Policy restricting resources, actions, environment, and duration |
| Is production isolated from other environments? | No uncontrolled principal sharing permissions across environments |
| Is verification performed at the target? | Readback confirms both valid grants and revocations |
| When the app changes roles, who revokes old rights? | Mover includes review and cleanup of residual access |
| When the service retires, how is the identity handled? | Leaver covers dependencies, credentials, trust, roles, and complete evidence |
| Are on-behalf-of-user requests traceable? | Audits distinguish service actor and user/delegated context where applicable |

## 12. Self-Check Scenarios

**Scenario A:** A staging job shares a principal with a production job. Both have write permissions to a production bucket. If staging is compromised, what risk arises?

**Analysis:** Production permissions can be exploited through a less-protected workload. Separate identities and policies by environment, grant only appropriate rights, and restrict trust sources.

**Scenario B:** A service stopped running three months ago, yet its IAM account and API key still exist. Can they be deleted immediately?

**Analysis:** First verify with the system owner, schedules, and dependencies to avoid disrupting infrequent tasks. Once a Leaver decision is confirmed, block access, revoke keys, permissions, and trust bindings, and verify state at target systems.

**Scenario C:** An API receives a validly signed access token issued for a different API. Should it accept the token?

**Analysis:** No. The API must verify audience, issuer, expiration, and permissions; a valid signature is only one part of validation.

**Scenario D:** A backend uses its service identity to fetch reports requested by a user. Can the backend skip checking the user's permissions?

**Analysis:** No. The backend must verify which reports the user is authorized to access and log the link between the user request and the service's action; workload permissions do not substitute for user authorization.

---

**Key Takeaway:** A service identity is **an identity governed across its entire lifecycle**, not merely a password for software. Good design accurately defines the workload, owner, trust source, credentials, access rights, and revocation verification. Applying Joiner–Mover–Leaver to non-human identities aligns IdP/IAM systems, RBAC/ABAC policies, token issuance, and auditing toward minimizing residual access.
