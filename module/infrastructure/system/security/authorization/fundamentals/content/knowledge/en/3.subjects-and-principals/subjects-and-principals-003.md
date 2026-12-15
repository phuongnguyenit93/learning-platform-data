# Workload Identity: Identity of Services and Automated Tasks

In a modern system, not every access request is sent directly by a user. One API may call another API, a background worker may export invoices, a scheduled job may synchronize data, or a CI/CD pipeline may deploy an application. Those components also need to be **identified, authenticated, and authorized**.

**Workload identity** is the identity issued to a **running workload**, such as a service, container, pod, job, function, or automated task, so that the workload can prove who it is when interacting with other systems. This identity can be represented through a short-lived token, an mTLS certificate, or an authentication mechanism trusted by the platform. After authentication, the target system must decide **what the workload is allowed to do on which resources in which context**.

In the **Subjects and Principals** chapter, workload identity is an important case of a **non-human identity**. This lesson connects workload identity with authorization fundamentals: **subject – action – resource – context**, RBAC, ABAC, object-level permissions, tenant isolation, server-side enforcement, policy management, auditing, and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain workload identity and distinguish it from workload, runtime instance, service account, credential, subject, and principal.
2. Describe the machine-to-machine flow: the workload obtains identity proof, the recipient **authenticates** the proof, maps it to a principal, and then **authorizes** access.
3. Identify the trade-offs of API keys, client secrets, short-lived tokens, federation, and mTLS certificates in workload authentication.
4. Design permissions for services/workers following the principle of least privilege, with environment, tenant, object, and action boundaries.
5. Explain why a valid workload identity **does not automatically inherit the permissions of the user** on whose behalf the workload is processing a task.
6. Read server-side implementation examples and detect credential exposure, identity spoofing, overly broad permissions, and token misuse.
7. Build a permission test matrix across services, tenants, resources, and job statuses.

## 2. What Is Workload Identity, and Why Is It Needed?

Consider a multi-tenant invoicing system:

- **Web API** receives invoice export requests from users.
- **Export worker** picks up an approved job and generates PDF/CSV files.
- **Notification service** sends completion notifications.
- **Deployment runner** deploys a new version to the production environment.

These components are workloads. When the export worker connects to the invoice store, the system needs to know **exactly which worker is calling**, **which environment and scope that worker belongs to**, and **which jobs the worker is permitted to process**. If all components share a single password, it becomes difficult to separate permissions, revoke access individually, and trace incidents accurately.

Workload identity solves the problem of **identity and trust between automated components**. It provides the foundation for applying distinct authorization decisions to each service rather than assuming “traffic from the internal network is trustworthy.”

Some examples:

| Workload | Intended Identity | Required Permissions |
|---|---|---|
| order-api in production | production/order-api | Read/modify orders according to business policy |
| invoice-export-worker | production/invoice-export-worker | Read invoices for assigned jobs; write export outputs |
| notification-worker | production/notification-worker | Read minimal notification data, send notifications |
| backup-job | production/backup-job | Read backup data within defined scope and time window |
| ci-deploy-runner | CI/deploy-production | Deploy approved releases to the production environment |

Two workloads belonging to the same system do not necessarily share the same identity or permissions. Separate identities should be issued to workload groups with different responsibilities and risk levels.

## 3. Distinguishing Workload, Identity, Credential, Subject, and Principal

These terms are related but not synonymous.

| Term | Role | Example |
|---|---|---|
| **Workload** | Active software/task | Container running invoice-export-worker |
| **Workload instance** | A specific running copy of a workload | Pod export-worker-7f4 in the production namespace |
| **Workload identity** | Logical identity assigned to a workload by the platform | production/invoice-export-worker |
| **Service account** | Technical account managed by the platform or system | Kubernetes ServiceAccount invoice-exporter or an IAM service account |
| **Credential** | Proof used when authenticating an identity | Token, certificate and private key, API key |
| **Subject** | Entity requesting to perform an action | The identified export-worker workload |
| **Principal** | Identity representation accepted and trusted by the system after authentication | Principal with id=svc-exporter-prod, type=workload, looked-up permissions |

A single workload identity may be used by multiple valid **instances** of the same application during autoscaling. Therefore, it does not necessarily identify each individual container uniquely. To trace down to a specific running instance, you can also log the workload instance ID, pod UID, job run ID, or request ID from a trusted source.

**A service account is not synonymous with a credential.** A service account is an identity entity or an attachment point for permissions; a token/certificate is the artifact used to prove the right to use that identity. Rotating a token may leave the identity unchanged, whereas revoking or restricting a service account affects every instance using that identity.

**A principal should never be constructed from self-asserted data.** A client sending the header **X-Service-Name: invoice-export-worker** is merely providing a string; the server must use cryptographic proof or a trusted authentication mechanism before mapping it to a principal.

### The Subject of a Request Is Not Always a User

For a request initiated directly by a user, the subject is usually the user. For a machine-to-machine request, the subject may be a service account or workload. For a job running on behalf of a user, the system may need **two identities**:

- **Executing actor:** which workload is making the call, e.g., invoice-export-worker.
- **Initiator/delegator:** which user requested or authorized the job, e.g., U-17.

The initiating user's identity **does not automatically turn into** the worker's permissions. The server must verify the delegation mechanism, expiration, and scope of the job; then make the authorization decision based on the actor, action, resource, and controlled context.

## 4. Identity and Authorization Decision Lifecycle

A general model:

~~~mermaid
sequenceDiagram
    participant W as Calling Workload
    participant I as Identity Issuing Platform
    participant A as Target API
    participant P as Policy/Permissions
    participant R as Resource Store

    W->>I: Prove environment and assigned workload
    I-->>W: Valid time-limited token/certificate
    W->>A: Send request + identity proof
    A->>A: AuthN: verify issuer, signature or mTLS, audience, expiration
    A->>P: Map principal, action, resource, context
    P-->>A: Allow or Deny
    alt Allow
        A->>R: Access resource within allowed scope
        R-->>A: Result
        A-->>W: Success
    else Deny
        A-->>W: Rejected
    end
~~~

There are four distinct points:

1. **Assigning identity to the workload:** The platform determines which workload is permitted to receive the corresponding token/certificate. This is a critical trust boundary: if any arbitrary pod or runner can obtain the credential of a sensitive worker, the identity loses its meaning.
2. **Authentication (AuthN):** The API verifies the proof to establish the authenticated identity. For example, the token signature must be valid, the issuer must be trusted, the token must be issued for the right recipient and not expired; or the mTLS certificate must be verified against the trust chain and appropriate identity policy.
3. **Principal mapping:** The API maps the verified external identity to an internal principal. Permission information may be looked up from a directory/IAM/policy service. Do not treat arbitrary claims attached by the client as granted permissions.
4. **Authorization (AuthZ):** Based on the authenticated principal, action, and actual resource, the server evaluates permission conditions. **Successful AuthN can still result in AuthZ denial.**

If the policy requires checking the current state of the resource, read that state from a trusted source. A token by itself usually does not prove that a worker is allowed to access **a specific invoice**.

## 5. Mechanisms for Proving Workload Identity

Implementation mechanisms differ in lifetime, binding to the environment, and operational model.

| Mechanism | How It Works | Risk and Scope Considerations |
|---|---|---|
| **API key** | Workload presents a secret string for the server to verify | Easy to implement but often a long-lived credential; requires lifecycle management, scoping, and avoiding sharing across services |
| **Client ID + client secret** | Client authenticates with an authorization server to obtain an access token, e.g., via OAuth 2.0 client credentials | Protect the secret, restrict tokens by audience/scope, rotate and revoke secrets |
| **Platform-issued short-lived token** | Runtime receives a token attesting the workload/SA and uses it to call target services | Verify issuer, audience, expiration, subject; token issuance must be bound to the right workload |
| **Federation/token exchange** | Workload uses proof from one trust domain to exchange for a short-lived credential in another system | Trust only configured issuers and subject/audience conditions; restrict permissions of the exchanged credential |
| **mTLS/X.509** | Both parties present certificates during the TLS handshake; the recipient verifies the client certificate | Protect private keys, validate certificate identities, trust domains, and certificate lifecycle |
| **SPIFFE/SPIRE** | Standard for workload identity and mechanism to issue SVIDs (e.g., X.509 certificates or JWTs) to valid workloads | Recipients must still verify the SVID and enforce separate authorization policies |

**Prefer short-lived, clearly scoped credentials issued through a trusted platform** when infrastructure supports them. They reduce the need to store long-lived secrets in source code, container images, or configuration. However, a stolen short-lived token can still be abused during its validity window; minimize exposure risk and restrict audience and access scope.

### 5.1. Workload Identity in Kubernetes

A Kubernetes ServiceAccount is a familiar example of an identity attached to a Pod. A Pod can use a projected volume ServiceAccount token, typically with a requested lifetime and audience, to authenticate with supporting systems.

Key points to remember:

- A ServiceAccount only has meaning within its corresponding trust boundary. An external system cannot rely solely on a self-reported ServiceAccount name string to identify a workload.
- The token recipient must verify the **trusted issuer**, **signature**, **audience**, **expiration**, and required binding claims; depending on the model, it must also handle revoked tokens or deleted workloads.
- Do not let multiple services with different responsibilities share a privileged ServiceAccount unnecessarily.
- A ServiceAccount's permissions against the **Kubernetes API** (Kubernetes RBAC) **do not automatically grant business permissions** over invoices, documents, or tenant data inside the application.
- Permissions to mount credentials and access token files inside a pod must be controlled; avoid printing tokens in logs or forwarding them to systems that do not need them.

In cloud environments, workload identity federation can map a Kubernetes or OIDC identity from a runner to an external IAM principal. **The trust condition must explicitly constrain issuer, subject, and context**; an overly broad configuration like “any workload in the cluster may assume production permissions” defeats the purpose of access control.

### 5.2. Conceptual Example with SPIFFE ID

A SPIFFE-formatted identifier might look like:

~~~text
spiffe://corp.example/ns/production/sa/invoice-export-worker
~~~

This is a **logical identifier example**, not a token or certificate for authentication. The recipient must validate the accompanying SVID against the appropriate trust bundle/trust domain, and then make authorization decisions for the verified SPIFFE ID. Never grant permissions just because a request self-declares a SPIFFE ID string in a header.

## 6. From Identity to Principal and Permissions

Consider this example:

| Field | Sample Value |
|---|---|
| Authenticated identity | workload production/invoice-export-worker |
| Internal principal | svc-exporter-prod |
| Granted permissions | invoice:read:assigned, export-job:execute |
| Target resource | ExportJob J-104 and Invoice I-509 |
| Tenant bound to job | T-ALPHA |
| Conditions | Job is assigned to this principal, status is queued, data belongs to the same tenant |

A request from **svc-exporter-prod** to job **J-104** is allowed only when both the permission and all job conditions are satisfied. A valid worker identity **is not sufficient** to arbitrarily pick an `invoiceId` in T-BETA and export its data.

The policy can be expressed as:

~~~text
ALLOW run_export(subject, job, context)
  WHEN subject.type == "workload"
   AND subject.enabled
   AND subject.permissions contains "export-job:execute"
   AND job.assignedPrincipalId == subject.id
   AND job.status == "queued"
   AND job.tenantId == context.authorizedTenantId
   AND context.environment == "production"
ELSE DENY
~~~

The example above assumes **authorizedTenantId** is derived by the server from the job record and trusted authorization configuration. If policy allows a multi-tenant worker, you must explicitly design how each job is bound to the right tenant instead of trusting a `tenantId` passed in the request.

### 6.1. RBAC, ABAC, and Object-Level Permissions

**RBAC:** Assign a role such as **invoice-exporter** to the principal, where the role grants the required permissions. Roles help manage permissions by function, but should only have scope matching the service and environment.

**ABAC:** Add attributes of the principal, job, resource, and environment. For example: only process jobs in **queued** status, only operate in **production**, and only export documents at an appropriate classification level.

**Object-level/relationship-based permissions:** Check that **job.assignedPrincipalId** equals the current principal, or verify against a task/tenant assignment table; a worker must not swap IDs to execute another worker's job.

In multi-tenant systems, checking the **tenant boundary** is a dedicated requirement. Permissions like **invoice:read** must not be interpreted as “read invoices across all tenants.” Any cross-tenant sharing mechanism, if needed, must be explicitly designed, constrained, and audited.

### 6.2. Access Permissions Differ from Delegated Authorization

There are two independent questions when a worker processes a task on behalf of a user:

1. **Is the worker allowed to run this type of task and call which APIs?** This is the workload principal's permission.
2. **Was the specific job validly initiated for that user/tenant/resource?** This is the job creation permission, tied to the authenticated user and business policy.

A job may store server-verified delegation proof created at submission time, or the system may re-check permissions before execution. You must clearly define the behavior when a user's permissions are revoked after queuing, especially for sensitive operations. Never put a username into a worker request and treat the worker as that user.

## 7. Server-Side Implementation Example: Export Worker

The TypeScript example below illustrates **combining AuthN with AuthZ**. Assume the **authenticateWorkload** middleware has verified the token/certificate against trusted configuration, mapped the identity to a registered principal, and attached **req.workloadPrincipal**. In this example, the tenant and job assignment are loaded from the server database.

~~~ts
type WorkloadPrincipal = {
  type: "workload";
  id: string;
  environment: "development" | "staging" | "production";
  permissions: ReadonlySet<string>;
  enabled: boolean;
};

type ExportJob = {
  id: string;
  tenantId: string;
  assignedPrincipalId: string;
  status: "queued" | "running" | "completed" | "failed";
  invoiceIds: readonly string[];
};

function canExecuteExport(
  principal: WorkloadPrincipal,
  job: ExportJob
): boolean {
  return (
    principal.type === "workload" &&
    principal.enabled &&
    principal.environment === "production" &&
    principal.permissions.has("export-job:execute") &&
    job.assignedPrincipalId === principal.id &&
    job.status === "queued"
  );
}

app.post(
  "/internal/export-jobs/:id/execute",
  authenticateWorkload,
  async (req, res) => {
    const principal = req.workloadPrincipal as WorkloadPrincipal;

    // Look up the job by ID without trusting client-sent tenant/owner fields.
    const job = await exportJobs.findById(req.params.id);
    if (!job) return res.sendStatus(404);

    if (!canExecuteExport(principal, job)) {
      return res.sendStatus(403);
    }

    // Transition the job to running using an atomic conditional update.
    // The repository must re-verify assignedPrincipalId and status=queued.
    const reserved = await exportJobs.reserveIfQueuedAndAssigned(
      job.id,
      principal.id
    );
    if (!reserved) return res.sendStatus(409);

    // The downstream job processor must query invoices scoped by job.tenantId
    // and verify that all invoiceIds belong to the valid tenant and scope.
    await exportQueue.enqueue({
      jobId: job.id,
      tenantId: job.tenantId,
    });

    return res.status(202).json({ jobId: job.id, status: "accepted" });
  }
);
~~~

This snippet **illustrates the logic** and is not a complete application. Production needs transactional/outbox guarantees or recovery mechanisms if transitioning the job status succeeds while enqueuing fails, strict permission scoping on the worker that actually reads invoices, as well as input validation, job timeouts, and retries. More importantly, **the system executing the task after enqueuing must also have its own identity and enforce appropriate policies**, rather than relying on the preceding endpoint having checked permissions.

**Verification steps should maintain the proper order:**

1. Verify the credential was issued to a valid workload and confirm the principal is still enabled.
2. Identify the specific action the API executes (**export-job:execute**).
3. Load the job from trusted storage; verify the assigned principal, status, and environment.
4. Enforce critical conditions atomically at update time to mitigate **TOCTOU** (time-of-check to time-of-use) bugs.
5. When reading invoices, scope queries strictly to **job.tenantId** and validate each object against the job's policy.
6. Record an audit entry with the workload as actor, along with jobId, tenantId, decision, and verified initiator if applicable.

### 7.1. AuthN for Tokens: What to Check?

If an API accepts access tokens/JWTs, authentication must be handled by a properly configured security library or component. The checks depend on the protocol:

| Check Item | Meaning |
|---|---|
| Signature and trusted keys | The token was genuinely issued by a trusted issuer and has not been tampered with |
| **iss** (issuer) | The token comes from an expected configured issuer |
| **aud** (audience) | The token is intended for this target API or resource |
| **exp**, **nbf** (if applicable) | The token is within its validity window |
| **sub** (subject) | Identity confirmed by the issuer, used together with issuer to map to a workload |
| Token type and revocation | Access token or SVID matches the intended use; apply revocation/identity status policies |
| Algorithm configuration | Accept only securely configured algorithms/verification modes; do not trust algorithm values self-specified by the token outside policy |

Never merely Base64-decode the payload and read **sub**; decoding is not verification. Do not use an **ID token** in place of an access token on an API unless the system is explicitly designed and verified for that purpose. Do not accept a token intended for another service just because its signature is valid: that is why verifying **audience** is essential.

If using **mTLS**, verify the client certificate and map the identity from attributes controlled by the system's PKI, never trusting raw certificate-forwarding headers directly from clients. When deployed behind a reverse proxy, forwarded identity information is only trustworthy if the proxy has authenticated the caller and the internal transport and forwarding headers are properly protected.

## 8. Federation and Trust Boundaries

Federation enables a workload that already holds an identity in platform A to obtain scoped access in platform B without embedding a long-lived secret from B in source code or CI/CD.

For example: a CI runner holds an identity token from a trusted issuer. Cloud IAM is configured to exchange that token for a deployment credential only when all conditions match: matching issuer, matching audience, subject matching the authorized repository/workflow/branch or environment, and the resulting permissions are strictly sufficient to deploy to the intended target.

~~~mermaid
flowchart LR
    W["Runner/Pod"] -->|"Short-lived identity proof"| IDP["Trusted Issuer"]
    W -->|"Issued token"| STS["Federation / Token Exchange Service"]
    IDP -.->|"Trust configuration"| STS
    STS -->|"Scoped credential"| C["Cloud API"]
    C -->|"IAM policy + target resource"| R["Deployment or Task"]
~~~

**Key distinction:** A trusted issuer does not mean **every subject from that issuer receives high privileges**. The trust policy must specify the allowed workload, environment conditions, audience, and other constraints. The credential issued after federation must still be constrained by the target system's authorization policies.

### 8.1. Trust Domain and Environments

Avoid sharing a single privileged identity across development, staging, and production. An identifier may include an environment label, but **having the word “production” in a name does not prove the workload actually runs in production**. The identity-issuing platform must enforce that binding through proper configuration and attestation.

Across multiple clusters or tenants, define clear trust domains so that two ServiceAccounts with the same name from different sources are never accidentally treated as the same principal.

### 8.2. Temporary Permissions and Revocation

Short-lived credentials reduce the window of abuse if compromised, though revocation latency depends on the mechanism. For sensitive permissions, consider:

- Lifetime suited to the task, with automatic renewal/rotation if needed.
- Disabling revoked service accounts or principal mappings.
- Looking up current permissions or using policy versioning to reduce stale permissions lingering in caches.
- Clock synchronization, allowed clock skew, and handling tokens nearing expiration.
- Procedures for locking credentials and searching related tasks when secret leakage is detected.

## 9. Common Security Pitfalls with Workload Identity

### 9.1. Sharing One Credential Across All Services

If order-api, invoice-worker, and backup-job share the same API key, the recipient cannot easily distinguish behavior, cannot revoke one service without breaking the others, and tends to grant permissions using an **overly broad common denominator**. Separating principals and credentials by responsibility enables **least privilege** and accurate auditing.

### 9.2. Treating “Running Inside the VPC/Cluster” as Authenticated

Network location can act as a defense-in-depth layer, but it does not verify a specific application. A compromised or misdeployed workload can make lateral calls to other services. Sensitive APIs must authenticate callers and make independent authorization decisions, even on internal networks.

### 9.3. Trusting Self-Asserted Headers or Unverified JWTs

~~~http
POST /internal/export-jobs/J-104/execute HTTP/1.1
X-Service-Name: invoice-export-worker
X-Tenant-Id: T-ALPHA
~~~

These two headers are merely **spoofable inputs** if a client can send them directly. Derive the principal from a trusted authentication mechanism and the tenant from server-side assignment records. Similarly, never grant permissions by reading **sub**, **role**, or **tenantId** from a JWT without verifying its issuer, signature, and audience.

### 9.4. Over-Privileged Credentials or Poor Storage

Placing an admin cloud API key in a repository, container image, logged environment variable, or secret shared across many services expands the blast radius if leaked. Whenever possible, use runtime-bound identity and short-lived credentials; restrict secret read permissions, and prevent tokens from appearing in errors, traces, or CI artifacts.

### 9.5. Confused Deputy: A Privileged Service Acting on a Bad Request

Suppose export-worker has permission to read many invoices to serve legitimate jobs. Another low-privilege service sends an **invoiceId from another tenant** and asks export-worker to export it. If export-worker only checks its own identity when reading the DB without checking the **job/delegation and request tenant**, the worker's high privileges can be abused. This is a **confused deputy** scenario.

Mitigation requires authenticating callers, accepting only authorized tasks from trusted sources, and verifying the assigned job, tenant, object list, and action; never accept arbitrary targets just because the worker has technical access to read them.

### 9.6. Conflating User Identity and Worker Identity

A worker must not self-assert “I am U-17” via a request header to exercise U-17's permissions. If an **on-behalf-of** mechanism exists, delegation evidence must be verified and bound to audience, expiration, and scope; alternatively, the job must carry a trusted approval record with clear policies when user permissions change.

### 9.7. Forgetting Permission Checks on Alternate Access Paths

A service may be blocked at the REST API yet able to read the DB directly with an overly broad credential, invoke a different GraphQL resolver, consume unverified events, or run background tasks under an over-privileged principal. Controls must be enforced at **every critical resource access boundary**: APIs, queues, data stores, object storage, and operational tools.

### 9.8. Token Replay or Audience Confusion

A stolen bearer token can be replayed within its validity period. Restrict TTL, audience, and scope; protect transport, storage, logs, and token read access. For systems requiring higher assurance, consider sender-constrained credentials or mTLS depending on architecture. A token issued for notification-api must never be accepted by billing-api if the audience does not match.

## 10. Auditing Workloads: Recording Who Acted and on Whose Behalf

For machine-to-machine activity, logs that only say **“system”** or **“admin”** provide far too little information. Audits should record verified fields:

| Field | Example | Meaning |
|---|---|---|
| actorType | workload | Indicates a non-human actor |
| principalId / workloadId | svc-exporter-prod | Authenticated identity |
| instanceId / runId | job-run-219 | Specific running instance if from a trusted source |
| initiatorUserId | U-17 | User who initiated the task, if verified |
| action | export-job:execute | Requested operation |
| resourceType / resourceId | ExportJob / J-104 | Target object |
| tenantId | T-ALPHA | Data boundary |
| decision / reason | DENY / NOT_ASSIGNED | Outcome and reason |
| policyVersion / requestId | v12 / req-7b2 | Policy traceability and cross-system correlation |

Example of a minimal audit record:

~~~json
{
  "actorType": "workload",
  "principalId": "svc-exporter-prod",
  "initiatorUserId": "U-17",
  "action": "export-job:execute",
  "resourceType": "ExportJob",
  "resourceId": "J-104",
  "tenantId": "T-ALPHA",
  "decision": "DENY",
  "reason": "JOB_NOT_ASSIGNED",
  "policyVersion": "v12",
  "requestId": "req-7b2"
}
~~~

Auditing does not replace blocking unauthorized actions. Protect log integrity and read access, and **never log tokens, private keys, client secrets, or unnecessary invoice data**. Depending on privacy and operational policies, store references rather than sensitive payloads.

## 11. Workload Identity Test Suite

Model setup:

- **W-EXPORT-PROD** is the production invoice export workload, granted **export-job:execute**, receiving its assigned jobs.
- **W-NOTIFY-PROD** is the notification workload, granted only **notification:send**.
- **W-EXPORT-STAGING** is the staging worker, not permitted to call production APIs.
- Job **J-104** belongs to **T-ALPHA** and is assigned to W-EXPORT-PROD; job **J-205** belongs to **T-BETA** and is assigned to another worker.
- A job can be in **queued**, **running**, or **completed** status.

| Case | Input / Scenario | Expected Outcome |
|---|---|---|
| 1. Missing credential | Call API requiring workload auth without token/cert | Authentication rejected, typically 401 for bearer APIs |
| 2. Invalid token | Token with invalid signature or untrusted issuer | Authentication rejected |
| 3. Wrong audience | Valid token intended for another API | Authentication rejected |
| 4. Expired token | Token past exp or before nbf | Authentication rejected |
| 5. Spoofed header | Send X-Service-Name: W-EXPORT-PROD without valid proof | Not recognized as W-EXPORT-PROD |
| 6. Right workload, right job | W-EXPORT-PROD executes queued J-104 | Allow if conditions and related data are valid |
| 7. Different workload | W-NOTIFY-PROD attempts to run J-104 | Deny, no side effects |
| 8. Different assignment | W-EXPORT-PROD runs a job assigned to another worker | Deny, may return 404 to hide existence |
| 9. Cross-tenant | W-EXPORT-PROD attempts to run J-205 from T-BETA | Deny and do not export T-BETA data |
| 10. Wrong environment | W-EXPORT-STAGING calls production endpoint with staging identity | Deny per environment policy |
| 11. Invalid state | W-EXPORT-PROD re-runs already completed J-104 | Do not re-execute; respond per specification |
| 12. Concurrent contention | Two instances try to reserve J-104 simultaneously | Only one instance validly claims the job; no duplicate execution due to race |
| 13. Revoked permissions | Principal W-EXPORT-PROD is disabled/revoked | Subsequent requests blocked per configured revocation mechanism |
| 14. Modified tenant in body | Send tenantId=T-BETA while job is assigned to T-ALPHA | Job tenant cannot be altered by client |
| 15. Modified invoiceId | Worker adds invoices outside the job's list/scope | Unauthorized invoices are not exported |
| 16. Spoofed initiator | Worker sends initiatorUserId=admin | Does not gain admin/user permissions |
| 17. Job permissions changed | User authorization revoked before job runs | Decided according to documented revocation/re-check policy |
| 18. Multiple access paths | Worker calls REST, queue consumer, object storage, DB | Every sensitive boundary still enforces permission boundaries |
| 19. Credential leakage | Token appears in debug logs/errors | Tests/controls ensure logs do not expose secrets |
| 20. Traceability | An export command is denied | Audit records actor, job, tenant, action, decision, requestId accurately |

A good functional test must inspect **response, data contents, job state, exported files, storage access, and audit logs**. Seeing HTTP 403 alone is insufficient if data was already exported or the job state was mutated beforehand.

For identity federation, add test cases verifying trust policies against invalid issuer, subject, audience, and environment. For mTLS, test expired certificates, untrusted CAs, and certificate identities not matching policy. For short-lived tokens, test credential rotation during long-running workloads.

## 12. Applied Scenarios

### Scenario A: Worker Has Read Access to All Invoices but Must Only Process Assigned Jobs

A development team gave export-worker access to the invoice database across all tenants because “the worker needs to export invoices.” The API accepts `invoiceIds` directly from the client and the worker exports any ID found.

**Problem:** AuthN may correctly identify the worker, but AuthZ on **job, invoice, and tenant** is missing or overly broad. The worker becomes a **confused deputy** for unauthorized requests.

**Better design:** The Web API validates user permissions at job creation time, binding the job to the tenant and allowed invoice list; the worker has its own identity, processes only assigned jobs, and validates that every invoice is within scope. Storage permissions for the worker should also be restricted, preferring policy-enforced APIs or job-scoped access mechanisms over an all-powerful DB credential.

### Scenario B: Two Microservices Share the Same Service Account

Order service and notification service run under the same service account with access to both invoices and notifications.

**Problem:** If notification service is compromised, an attacker can use its credential to read invoices. Logs also cannot distinguish the services if both appear under the same principal.

**Better design:** Separate identity, permissions, credentials, and scope for each workload; restrict who can obtain tokens for each service account and protect runtime boundaries. Grant notification service only the permissions needed for notifications.

### Scenario C: User Cancels Job or Loses Access After Worker Obtains Token

User U-17 initiates export job J-104, and afterward U-17's export permission is revoked. The worker still holds a valid workload identity.

**Problem:** The worker's permissions and the **job's business authorization** are two separate scopes; a valid worker token does not answer whether the job itself is still authorized.

**Better design:** Specify the policy for when user permissions change—for example, sensitive jobs must re-verify authorization at execution time or be canceled upon revocation. Store authorization metadata from a trusted source rather than a self-asserted `userId` string.

## 13. Self-Check Questions

1. **How does workload identity differ from a service account?**  
   Workload identity is the identity the system uses to recognize a workload. A service account is a technical account/mechanism that can be assigned to a workload depending on the platform; the credential issued by the platform is the proof used to authenticate that identity.

2. **Why is successful token authentication still not enough to grant access?**  
   A token helps establish the principal; an authorization decision still requires the action, resource, tenant, ownership/assignment relationships, and context.

3. **Why should audience be verified?**  
   So that a token issued for service A cannot be reused as authentication proof at service B outside its intended purpose.

4. **Does a ServiceAccount's Kubernetes RBAC automatically grant permission to read invoices in the application?**  
   No. Kubernetes RBAC controls operations against the Kubernetes API according to cluster policy; business permissions must be defined and enforced by the application system.

5. **Which identities should a worker running “on behalf of a user” record in audit logs?**  
   Record both the executing actor (workload principal) and the verified initiator/delegator, along with action, resource, tenant, and decision.

6. **Is a leaked short-lived token completely safe?**  
   No. While still valid, anyone holding a bearer token can abuse it according to the token's scope and audience. Storage, transport, logs, and granted permissions must all be protected.

## Key Takeaways

**Workload identity answers “which workload is calling?”; authorization answers “what action can that workload perform on which resource, belonging to which tenant, and under what conditions?”.** Identities must be issued and verified from trusted sources, mapped to distinct principals, granted least privilege, and enforced by policies on the server. For tasks performed on behalf of a user, keep the **worker identity** and the **job/initiator authorization** separate. A valid token, internal network address, service account, or service name **never replaces** object-level and tenant-level authorization checks.
