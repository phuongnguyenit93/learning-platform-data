# Service Principal — Service Subjects in Authorization Systems

## Learning Objectives

In the **Subject and principal** chapter, alongside human users there are software components that perform work autonomously: APIs, workers, schedulers, deployment pipelines, and integration apps. This lesson explains how to identify and authorize those components through a **service principal**. After this lesson, you will be able to:

1. Explain what a service principal is and distinguish it from a user principal, service account, credential, role, and workload instance.
2. Describe how a service proves its identity when calling an API via tokens, mTLS, or workload identity; distinguish **service authentication** from **authorization decisions**.
3. Design **least-privilege** policies scoped by action, resource, tenant, and context; combine RBAC, ABAC, and object-level checks.
4. Handle cases where a service operates independently or on behalf of a user while preserving accurate identity and delegation scope.
5. Build tests and audit logs to detect service identity spoofing, token misuse, cross-tenant access, and privilege escalation.

## 1. What Is a Service Principal?

A **service principal** is **the subject representing an application, service, or workload** when the system needs to authenticate identity and make authorization decisions. In this context, a workload is software executing work, such as a background process or a task in a container orchestration system.

Example: The `billing-exporter` service calls the `invoice-service` API to read invoices for a report-export job. The target API must determine:

| Authorization Decision Factor | Illustrative Value | Question to Answer |
| --- | --- | --- |
| **Principal** | `service:billing-exporter-prod` | Which service is calling? |
| **Action** | `invoice.read` | What is the service trying to do? |
| **Resource** | Invoice `inv-501` | Which record does it want to access? |
| **Context** | Tenant `org-a`, production environment, job `export-28` | Which conditions must be satisfied? |

```text
authorize(servicePrincipal, action, resource, context)
    -> ALLOW | DENY
```

The API may **successfully authenticate** `billing-exporter` yet still deny the request if that principal lacks `invoice.read` permission in `org-a`, or if the invoice does not belong to the job's scope. Identifying who is calling does not mean granting every permission.

**A service principal does not necessarily correspond to a single server or a single process.** Multiple replicas of the same application can share one workload identity if policy allows. Conversely, production and staging environments, or components with different privilege levels, should have separate identities to limit blast radius if one workload is compromised.

## 2. Comparing Related Concepts

| Concept | Represents | Relationship to Service Principal |
| --- | --- | --- |
| **User principal** | A human user recognized by the system for authorization | Subject is a human; may be represented by a service when delegated |
| **Service principal** | An application, service, or workload evaluated for authorization | The subject evaluated by machine-to-machine policies |
| **Service account** | An account used for automated tasks | May be how a platform stores and manages a service principal's identity; terminology varies across systems |
| **Workload identity** | Identity attached to a workload running in an environment | Mechanism to identify a service principal without necessarily storing long-lived keys in the application |
| **Credential** | Private key, client secret, certificate, token, etc. | Proof for authentication; a credential is **not** the principal itself |
| **Role / permission** | Set of privileges or allowed actions | Granted to a principal within a specific scope; does not prove identity on its own |
| **Workload instance** | A running pod, container, VM, or process | May use its own principal or share a managed identity with other instances of the same workload |

Names like `scheduler`, `SYSTEM`, or an HTTP header `X-Service-Name: billing-exporter` are merely **declared strings**. They do not prove which service the caller actually is. The server must rely on trusted authentication mechanisms to construct the service principal.

A note on terminology: identity management platforms use *service principal*, *application identity*, *managed identity*, or *service account* with differing details. When designing architecture, state explicitly **which identifier**, **who issues/verifies it**, and **which policy grants permissions**, rather than assuming every platform uses the same object model.

## 3. When Is a Service Principal Needed?

| Scenario | Example | Authorization Need |
| --- | --- | --- |
| **Service-to-service** | `orders-api` calls `inventory-api` | Allow only reading/reserving inventory via required APIs |
| **Background worker** | `billing-exporter` reads invoices to generate files | Access only the assigned tenant and job |
| **Scheduled task** | `cleanup-job` deletes expired data | Restrict data types, timing, and delete operations |
| **CI/CD pipeline** | Pipeline updates deployment configuration | Restrict by environment, repository, branch, or release conditions |
| **Integration app** | Accounting connector calls invoice API | Scopes and tenants granted separately per integration partner |

Tasks without a direct human user must still have an accountable subject. Using a single shared admin account for all jobs makes permission revocation, abuse detection, and incident investigation very difficult.

For every workload, answer: **Who owns this identity? Which resources may it call? How long are permissions granted, and how are they revoked?**

## 4. What Proof Establishes a Service Principal?

An internal request is not trustworthy merely because it traverses a private network or carries a familiar service name. Caller identity must be verified at the trust boundary.

### 4.1. Common Mechanisms

| Mechanism | How Identity Is Proven | Key Considerations |
| --- | --- | --- |
| **OAuth 2.0 client credentials** | Registered client authenticates with an authorization server to obtain an access token | Fits flows where an app acts with its own authority; target API must still verify the token and enforce authorization |
| **Workload identity / managed identity** | Runtime environment issues identity proof or token to a registered workload | Reduces need to store long-lived client secrets; must protect the configuration binding workloads to identities |
| **Mutual TLS (mTLS)** | Both connection endpoints prove possession of private keys via TLS certificates | Must verify the trust chain and map the certificate identity accurately to an authorized principal |
| **API key or client secret** | Service presents an issued secret | Must be stored, transmitted, rotated, and revoked securely; avoid shared or overly long-lived keys |
| **Signed assertion / JWT** | Trusted party verifies signature and identity-binding claims | Must validate issuer, audience, time validity, and algorithm; never trust a payload merely because it is readable |

In practice, mechanisms can be combined: a workload uses mTLS for connection-layer identification and sends a scoped access token for application-layer permission checks. No single mechanism fits every infrastructure unconditionally.

**Distinguishing an access token from an identity:** a token is time-bounded proof, typically issued for a specific audience or resource. A service principal is the internal subject mapped from verified proof. Do not treat the entire token payload as the permission object and trust its claims indefinitely.

### 4.2. An API Call Flow Using an Access Token

```mermaid
sequenceDiagram
    participant W as billing-exporter
    participant I as Identity provider
    participant A as invoice-service
    participant P as Policy/data store
    W->>I: Prove workload identity
    I-->>W: Access token with issuer, audience, expiry
    W->>A: GET /invoices/inv-501 + access token
    A->>A: Verify token and workload identity
    A->>P: Load service principal, grant, invoice, and context
    P-->>A: Controlled data
    A->>A: Evaluate action + resource + tenant + policy
    alt Permitted
        A-->>W: 200 and permitted data
    else Denied
        A-->>W: 403 (or policy-defined response)
    end
```

The API must verify conditions appropriate to the accepted token type: signature and algorithm, issuer (`iss`), audience (`aud`), expiration (`exp`), not-before time if applicable (`nbf`), and policy constraints such as scopes. A token issued for service A is not automatically valid at service B. **Decoding** the Base64 payload does not mean the token has been verified.

If a service is confined to a private network, that network remains an **additional defense layer**, not a replacement for authenticated identity and authorization decisions. Likewise, storing a secret in an environment variable does not guarantee it cannot leak; read permissions, rotation, and provisioning workflows must be protected.

## 5. Designing Service Principal Data

An internal service principal object can be represented as follows:

```json
{
  "principalId": "svc_billing_exporter_prod",
  "principalType": "service",
  "displayName": "billing-exporter",
  "status": "active",
  "ownerTeam": "finance-platform",
  "environment": "production",
  "identity": {
    "issuer": "https://identity.example.test",
    "subject": "workload:billing-exporter:production"
  }
}
```

This is **an illustrative data model**, not a structure clients are allowed to self-declare to gain privileges. `principalId` is a stable internal ID; `issuer + subject` maps external identity proof to the internal principal; `status`, `ownerTeam`, and `environment` aid lifecycle and access-scope management.

Permissions should be issued as explicitly scoped grants. For example:

```json
{
  "principalId": "svc_billing_exporter_prod",
  "tenantId": "org-a",
  "actions": ["invoice.read", "export.write"],
  "resourceScope": "approved-export-jobs",
  "grantId": "grant_178"
}
```

A grant describes **what the service principal can do, where, and under what conditions**. `resourceScope` in the example is an internal policy convention, not a field automatically defined by OAuth or an authentication platform. The server must actually enforce that condition when loading and processing resources.

Do not rely on `displayName` as an authorization key: names can change or collide. If multiple identity providers are used, identifiers such as `sub` must be evaluated within their corresponding issuer namespace. Identity creation, identity binding, and permission granting workflows should have separated responsibilities.

### 5.1. Scoped Identities

Instead of a single `automation-admin` identity used everywhere, separate by **application, environment, and required permissions**:

- `svc_billing_exporter_prod`: only reads invoice data and writes export results in production.
- `svc_billing_exporter_staging`: only accesses test data in staging.
- `svc_invoice_cleanup_prod`: only deletes records meeting retention policy criteria.

A separate principal per pod is not always necessary; the goal is to prevent workloads with different responsibilities or risk profiles from accidentally sharing privileges. Also avoid sharing the same credential across ostensibly separate identities.

### 5.2. Permission Freshness

If a permission or principal status is revoked, previously issued tokens may remain valid until they expire. Design token lifetimes, identity revocation/locking, policy caching, and state re-validation to match the sensitivity of the operation. High-risk APIs may require querying the current grant prior to execution.

## 6. Authorizing Service Principals with RBAC, ABAC, and Object-Level Access

A service principal is still a **principal** in the authorization problem. Being a machine or application does not alter the four fundamental elements: subject, action, resource, and context.

### RBAC: Service Roles

For example, the `invoice_exporter` role in tenant `org-a` has permissions `invoice.read` and `export.create`; the `invoice_archiver` role has `invoice.archive`. Avoid assigning a broad `tenant_admin` role simply because the service needs one administrative API.

### ABAC: Attribute-Based Conditions

Policies may require `principal.environment == "production"`, service status `active`, data classification `non-sensitive`, an unexpired job, or a request origin within a trusted deployment boundary. These attributes must come from trusted, up-to-date sources; a caller-sent `environment: production` field is insufficient to grant access.

### Object-Level and Tenant Permissions

A service may be granted read access to specific invoice IDs attached to an approved job, rather than all invoices in the tenant. A grant in `org-a` does not permit accessing `org-b` resources. Every request must verify:

1. The service identity is verified and not disabled.
2. The grant exists, is active, and belongs to the right service principal and tenant.
3. The action is allowed by the grant.
4. The resource actually belongs to the tenant and object scope of the grant/job.
5. All additional contextual conditions are met.

In a multi-tenant system, the path `/tenants/org-a/...`, header `X-Tenant-Id: org-a`, or `tenantId` in the body are only **client-proposed inputs**. The server must verify the grant and the resource's actual tenant from authoritative sources. In particular, never infer that because a service can read one `org-a` invoice, it can read all `org-a` data.

## 7. Server-Side Authorization Implementation Example

Scenario: The `billing-exporter` worker is permitted to read `org-a` invoices for an approved job. The job restricts the set of invoices to export; invoices labeled `restricted` require a separate workflow and must not be exported via this job.

```ts
// This identity may only be created by a trusted authentication middleware layer.
type VerifiedWorkloadIdentity = {
  issuer: string;
  subject: string;
};

type ServicePrincipal = {
  id: string;
  type: "service";
  status: "active" | "disabled";
};

type ServiceGrant = {
  servicePrincipalId: string;
  tenantId: string;
  actions: string[];
  active: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  classification: "standard" | "restricted";
};

type ApprovedExportJob = {
  id: string;
  tenantId: string;
  workerPrincipalId: string;
  allowedInvoiceIds: string[];
  status: "approved" | "revoked" | "finished";
};

interface ServiceDirectory {
  findByIdentity(identity: VerifiedWorkloadIdentity): Promise<ServicePrincipal | null>;
}

async function resolveServicePrincipal(
  verifiedIdentity: VerifiedWorkloadIdentity,
  directory: ServiceDirectory
): Promise<ServicePrincipal | null> {
  const principal = await directory.findByIdentity(verifiedIdentity);
  return principal?.status === "active" ? principal : null;
}

function canReadInvoiceForExport(
  principal: ServicePrincipal,
  grant: ServiceGrant,
  job: ApprovedExportJob,
  invoice: Invoice
): boolean {
  if (principal.status !== "active") return false;
  if (!grant.active || job.status !== "approved") return false;
  if (grant.servicePrincipalId !== principal.id) return false;
  if (job.workerPrincipalId !== principal.id) return false;
  if (grant.tenantId !== invoice.tenantId || job.tenantId !== invoice.tenantId) {
    return false;
  }
  if (!grant.actions.includes("invoice.read")) return false;
  if (!job.allowedInvoiceIds.includes(invoice.id)) return false;
  if (invoice.classification === "restricted") return false;
  return true;
}
```

This code is an **illustrative policy function**. A real server must also:

- Verify the access token, certificate, or machine session before constructing `VerifiedWorkloadIdentity`.
- Look up the service principal and `ServiceGrant` from authoritative sources; never accept self-declared `grant` or `principal` values from the request body.
- Load `ApprovedExportJob` and `Invoice` from trusted storage; verify the relationship among job, principal, and invoice.
- Scope data queries by tenant and permitted range; check permissions close to the point of action to avoid data changes between check time and write time (*TOCTOU*).
- Record audit logs and return a denial response when no explicit `ALLOW` condition holds.

An illustrative API request:

```http
GET /api/tenants/org-a/export-jobs/job-28/invoices/inv-501 HTTP/1.1
Authorization: Bearer <service-access-token>
X-Service-Name: billing-exporter
```

The `X-Service-Name` header can only serve diagnostic purposes once controlled; **do not use it to authenticate the principal**. The job ID and invoice ID in the URL also do not prove the request is authorized. The server's authorization checker must retrieve their actual records and compare them against the service principal and grant.

## 8. Independent Services vs. Services Acting on Behalf of Users

The two operating modes carry different authorization semantics:

| Call Pattern | Actual Actor | Subjects/Permissions to Evaluate | Example |
| --- | --- | --- | --- |
| **Service performing its own work** | `billing-exporter` | Permissions of the service principal itself | End-of-day scheduled job exporting metrics |
| **Service on behalf of a user** | `report-api` or `report-worker` | Service permissions, user permissions, and verified delegation scope | User clicks “Export report” and a worker processes it |

In an on-behalf-of flow, distinguish:

- **Actor principal:** which service is actually sending the request or executing the action.
- **Effective user principal:** the user whose permissions are being used to make decisions on their behalf.
- **Delegated scope:** the specific scope the service is authorized to exercise on the user's behalf.

Example internal context after the delegation mechanism has verified authorization:

```json
{
  "actorPrincipalId": "service:report-worker-prod",
  "effectiveUserPrincipalId": "usr_105",
  "tenantId": "org-a",
  "delegatedScopes": ["report.read"],
  "requestId": "req_7842"
}
```

**Do not** accept these values as arbitrary claims from a client. Valid delegation requires issued proof verified for the intended purpose; typically the decision must satisfy **the user's permissions**, **the service's permissions**, and **the delegated scope**. A user having `report.delete` does not mean a worker holding the `report.read` scope may delete reports.

Checking only the broad permissions of an intermediary service while ignoring user permissions creates a **confused deputy** risk: a highly privileged service is tricked into acting for an unauthorized caller. Recording only the effective user ID while omitting the actor leaves audit logs unable to identify which service actually executed the action.

## 9. Lifecycle and Secure Operations for Service Principals

### 9.1. Creation and Provisioning

Every service principal must be tied to a specific workload, owning team, environment, and business purpose. Create grants under **least privilege**: only the required actions, resources, tenants, and duration. Approvals for sensitive permissions should have defined accountability and reviewers.

### 9.2. Credential and Token Management

Prefer short-lived, automatically managed mechanisms when infrastructure supports them. If secrets or private keys are necessary, store them in a secrets management system, restrict which principals can read them, rotate them periodically or on incident, and avoid committing them to repositories or logging them. With mTLS, control certificate issuance, renewal, and revocation, including how identities on certificates are mapped.

Tokens must carry an appropriate audience and lifetime. Do not blindly forward access tokens intended for another API; prevent tokens from appearing in URLs, logs, or error messages. Token permissions may be expressed as scopes, but scopes are only one part of the decision: the API must still verify tenant, object-level access, and business conditions.

### 9.3. Permission Changes, Revocation, and Decommissioning

When an application is replaced or decommissioned, disable associated grants and credentials; do not leave unowned “machine accounts” behind. When permissions are revoked, assess the impact of unexpired tokens, policy decision caches, and in-flight processes. Particularly sensitive resources may require checking current status/grants at execution time.

### 9.4. Auditing and Monitoring

Authorization decision logs should capture: `timestamp`, `requestId`, `actorPrincipalId`, `effectiveUserPrincipalId` (if applicable), `tenantId`, `action`, resource type and ID, `decision`, reason or policy version, and trusted deployment identity/origin where needed. Never log raw access tokens, API keys, or private keys. Monitor for anomalous access: a production service calling staging resources, operations outside normal permissions, sudden spikes in `DENY` outcomes, or continued use of retired identities.

## 10. Common Pitfalls and Test Scenarios

| Pitfall | Consequence | Mitigation and Testing |
| --- | --- | --- |
| Trusting `X-Service-Name` or `serviceId` in body | Caller spoofs another service's identity | Change header/body while keeping old credential; effective principal must not change |
| API only decodes JWT without verifying | Accepts tampered claims or forged tokens | Test tokens with invalid signature, wrong issuer, wrong audience, or expired time |
| Sharing the same credential across staging and production | Compromise in one environment affects the other | Test that staging tokens cannot access production APIs |
| Granting admin roles to every worker | One compromised task can modify/delete data broadly | Test that a read-only worker cannot invoke delete APIs |
| Trusting tenant from URL/header | Cross-tenant access | Keep token, change `/tenants/org-a` to `/tenants/org-b`; expect denial without a grant |
| Checking only role while skipping object checks | Reading resources outside the job or granted scope | Change invoice ID to another record in the same tenant; expect denial when out of scope |
| Service acts for user without checking user permissions | Confused deputy, privilege escalation | Attempt to use a read-only delegated token to invoke a delete action |
| Not managing token/grant revocation | Disabled service retains access | Revoke grant and verify enforcement per the designed policy |
| Overwriting actor with represented user | Cannot trace which workload executed the action | Verify logs contain both actor and effective user during delegation |

### Concrete Test Matrix

Suppose `billing-exporter` has an `invoice.read` grant in `org-a` for job `job-28`; the job contains only `inv-501` and `inv-502`. Tenant `org-b` owns invoice `inv-601`.

| Request / State | Expected Outcome | Reason |
| --- | --- | --- |
| Valid service token reading `inv-501` in `job-28` | `ALLOW` if all other conditions remain valid | Principal, action, tenant, job, and resource match |
| Same token reading `inv-601` in `org-b` | `DENY` | No grant for the target tenant |
| Same token reading `inv-599` in `org-a`, outside the job | `DENY` | No permission on that specific object |
| Same token requesting `invoice.delete` | `DENY` | Grant only includes `invoice.read` |
| Expired, forged, or wrong-API token | Authentication failure, typically `401` | Cannot construct a verified service identity |
| Grant disabled or job revoked | `DENY` per validity policy | Current state is invalid |
| Service changes `X-Service-Name` header to `admin` | No privilege increase | Principal derived from trusted proof |
| Service acting for user with `report.read` scope calls `report.delete` | `DENY` | Action exceeds delegated scope |

For resources whose existence must not be revealed, the API may return `404 Not Found` instead of `403 Forbidden` under a consistent policy. Regardless of status code, never return unauthorized content. If required policy data is missing, **fail closed**; if no explicit `ALLOW` rule matches, apply **deny by default**.

## 11. Scenario Exercise

**Context:** A commerce platform has three services:

- `orders-api`: reads inventory status when creating orders.
- `inventory-api`: provides APIs to check stock and adjust quantities.
- `nightly-cleanup`: job that deletes order data past its retention period.

The platform operates tenants `shop-a` and `shop-b`. `orders-api` is only allowed `inventory.read` for tenants it serves. `nightly-cleanup` is only allowed `order.delete-expired` for data meeting retention conditions.

Answer the following questions:

1. Why shouldn't `orders-api` and `nightly-cleanup` share a single service principal with system-wide admin privileges?
2. `orders-api` sends `X-Service-Name: nightly-cleanup` and calls the expired-order deletion API. What should the server rely on to determine the true principal?
3. `orders-api` has a valid token, yet calls `inventory.read` for `shop-b` while only holding a grant for `shop-a`. Is successful authentication enough to `ALLOW`?
4. `nightly-cleanup` holds `order.delete-expired`; can it delete any order merely because the action contains the word `delete`?
5. If a report-export worker runs on behalf of a user, which identities and scopes must logs and policies consider?

**Suggested Answers:**

1. Overly broad shared privileges expand blast radius, make per-workload permission revocation difficult, hinder auditing, and obscure team accountability. Separate identities and task-specific grants are required.
2. Verified tokens, certificates, or workload identity proof mapped to an internal principal; never rely on client-set headers.
3. No. Permissions must be checked by tenant and resource; holding a grant only in `shop-a` means requests for `shop-b` must be denied.
4. No. The API must verify that the order is genuinely expired, belongs to the corresponding tenant and grant scope, and satisfies all contextual policy conditions.
5. Record the **actor service principal**, **effective user principal** (if applicable), delegated scope, tenant, resource, action, and decision; never grant privileges exceeding the user's permissions, the service's permissions, or valid delegation.

## Key Takeaways

**A service principal is the subject identity of software when requesting access**, not an arbitrary name, a secret, or a role. Identity must be authenticated first, and only then does the server evaluate **action**, **resource**, and **context** against scoped grants. Secure systems separate permissions across workloads, environments, and tenants; enforce object-level authorization; control on-behalf-of delegation; and maintain lifecycle management, revocation, auditing, and end-to-end testing.
