# Designing a Service Account

An invoice export process needs to read data, write files, and run automatically every night. Giving the process a developer's admin account might make the system work immediately, but sacrifices the ability to bound permissions, identify an owner, and revoke access during an incident. Creating a single service account and handing the same key to every application merely shifts the problem onto a different account name.

This practice lab asks to design a machine identity from business requirements through operations. The output must answer: which workload may use the identity, what it may do on which resources, how it obtains credentials, who manages it, and how to halt access if the workload is compromised.

## 1. Objectives and Deliverables

After this lesson, learners can build a service account design comprising:

- An identity catalog with owners, purpose, and environment boundaries.
- A concrete permission matrix by action, resource, and tenant.
- Trust relationships between the workload runtime platform and credential issuer.
- Authentication, authorization, and logging flows for each target system.
- Processes for provisioning, review, credential rotation, and identity revocation.
- A test suite covering both allowed access and denied access.

The scope is IAM fundamentals: machine identity authentication, RBAC/ABAC, privileges, access lifecycle, and auditing. The diagrams, policies, and pseudocode below are illustrative designs for a hypothetical system; they are not configurations ready to apply verbatim across every provider.

## 2. Separating Components Commonly Conflated

| Component | Question It Answers | Example in Lesson |
| --- | --- | --- |
| Workload | Which process is running? | An instance of the invoice export job |
| Service account | Under which identity does the process act? | `sa-invoice-export-prod-a` |
| Credential | How does the process prove its identity? | Short-lived access token or platform-issued certificate |
| Role/policy | What is the identity permitted to do? | Read invoices of tenant A |
| Trust binding | Which workload may obtain credentials for this identity? | Approved job in tenant A's production environment |
| Owner | Who is accountable for business need and permission lifecycle? | Billing Platform team |

A service account is not synonymous with a key file. An identity can be long-lived while its credentials are continuously reissued and valid only briefly. Rotating credentials also does not change the permissions held by the identity.

Naming varies across platforms: service account, managed identity, service principal, or workload identity may carry different object models and authentication mechanisms. Platform semantics must be checked before mapping the design into real configuration.

In Kubernetes, a ServiceAccount is the identity of a process inside a Pod and is namespace-scoped. When using it to access external services, trust relationships and permissions must be configured at the target system; the existence of a ServiceAccount does not automatically grant cloud permissions. See [Kubernetes Service Accounts documentation](https://kubernetes.io/docs/concepts/security/service-accounts/).

## 3. Problem Statement: Invoice Export Job for Two Tenants

The SaaS system has two customers, A and B. Each night, the `invoice-exporter` job generates an aggregated invoice file for each customer and stores it in the corresponding archive repository.

Business requirements:

1. Read finalized invoice lists for the exact tenant via `Invoice API`.
2. Read only fields needed for reporting; card numbers or payment secrets are not needed.
3. Create new export files in the storage area of the exact tenant.
4. Do not modify invoices, issue refunds, delete files, or alter IAM policies.
5. Re-running an export attempt must have clear duplicate handling.
6. Test environments must not access production data.
7. Operators must be able to trace which run read which data and created which file.
8. When one workload is compromised, it can be isolated without halting invoice exports for the remaining tenant.

Design assumptions:

- The job runtime platform can provide verified workload identity evidence.
- An internal token-issuing service or approved federation mechanism issues credentials per target system.
- Both `Invoice API` and the file archive access layer enforce authorization.
- Each invoice's tenant is determined from server-side data.
- The Billing Platform team owns the job; the Identity Platform team manages the credential-issuing mechanism.

Token lifetimes, review cycles, and revocation targets in the lesson are choices for the hypothetical scenario, not default values of a standard or product.

## 4. Defining Identity Boundaries Before Choosing Credentials

### 4.1. Separating by Environment and Blast Radius

The design chooses two production runtime identities:

| Identity | Bound Workload | Data Scope | Must Not Be Used For |
| --- | --- | --- | --- |
| `sa-invoice-export-prod-a` | Tenant A invoice export job | Invoices and file archive A | Tenant B, test, deployment |
| `sa-invoice-export-prod-b` | Tenant B invoice export job | Invoices and file archive B | Tenant A, test, deployment |
| `sa-invoice-export-test` | Job in test environment | Synthetic data | Production data |
| `sa-invoice-deploy-prod` | Approved deployment pipeline | Restricted deployment config | Calling business APIs like runtime |

Splitting A/B increases managed object count, yet serves incident isolation requirements. With thousands of tenants, platform limits, operational overhead, and shared identities paired with strict tenant authorization must be evaluated. Never choose a model solely from a desire to minimize service account count.

There is no need to create one service account per replica if replicas share the same permissions, owner, and trust boundary. A logical identity can be shared while logging instance ID and run ID to distinguish activity. Conversely, two jobs with different permissions should not share an identity merely because they belong to the same development team.

### 4.2. Runtime and Pipeline Are Two Distinct Privilege Domains

Runtime needs invoice data; the pipeline needs to deploy releases. Those two needs do not require the same permissions. However, a pipeline capable of swapping images or attaching identities to workloads can indirectly exercise runtime permissions.

Therefore, the design must examine privilege paths as well:

```text
Permission to edit deployment or running code
             |
             v
Execute code under runtime identity
             |
             v
Read data using runtime identity's permissions
```

Separating account names alone does not sever this path. Image sources, config modification rights, attachable identities, production approval steps, and deployment logs must be controlled. Anyone with permission to create Pods, modify jobs, or open a shell inside a workload can also influence credentials received by the workload.

### 4.3. Identity Profile

A design record may look like this; this is an illustrative schema, not an IAM product schema:

```yaml
identity: sa-invoice-export-prod-a
kind: workload
purpose: Export finalized invoices for tenant A
environment: production
tenant: tenant-a
businessOwner: billing-platform
technicalOwner: billing-runtime-oncall
approvedWorkload: invoice-exporter-a
credentialMode: federated-short-lived
allowedAudiences:
  - invoice-api
  - invoice-archive
humanInteractiveLogin: disabled
userManagedLongLivedKey: prohibited
reviewIntervalDays: 90
retirementTrigger: exporter-a-is-retired
```

Owners should be accountable teams and operational contacts rather than a single employee. Whenever owner, purpose, or attached workload changes, record it and re-review permissions.

## 5. Building the Permission Matrix from Data Flow

Before picking existing role names, list the actions actually required:

| System | Permitted Action for Identity A | Constraints | Actions That Must Be Denied |
| --- | --- | --- | --- |
| Invoice API | `invoice.export.read` | Tenant A, finalized invoices, allowed fields | Read B, edit invoices, refund |
| Archive API | `archive.object.create` | Archive A, server-normalized filename | Write archive B, overwrite, delete, change ACL |
| IAM/token service | Obtain token for own identity from trusted workload | Exact issuer, subject, target audience | Create keys, edit roles, impersonate other accounts |
| Deployment platform | No admin permissions at runtime | Runtime only executes job | Edit deployment, create privileged workloads |

Do not grant permission to list all buckets/archives merely so the application can discover bucket names at startup. Pass approved resource IDs via configuration, then grant the exact required permissions on those resources.

### 5.1. Combining RBAC and ABAC

RBAC can group actions into the `invoice-export-reader` role. ABAC or application policy restricts tenant and invoice status. The logical allow decision is:

```text
ALLOW when simultaneously:
  credential is valid for Invoice API
  AND principal is active and not blocked
  AND principal holds invoice.export.read
  AND principal's bound tenant == resource's tenant
  AND invoice is finalized
  AND environment == production
All other cases: DENY
```

In this model, the tenant bound to the principal is managed by trusted systems. An `X-Tenant` header, URL parameter, or request body does not by itself become proof of tenant. If a request specifies tenant A while the invoice ID actually belongs to B, the server must deny after looking up authoritative data.

A role named "reader" is not guaranteed to be narrow enough. Inventory effective permissions, inherited privileges, groups, role bindings, and impersonation capabilities. Additional granting paths can effectively nullify a restrictive policy.

### 5.2. Create-Only Does Not Automatically Mean Non-Overwriting

An object write permission may allow replacing an existing object depending on the storage system. A "create only" requirement must be mapped into enforceable semantics: create-only APIs, create-if-not-exists conditions, or a service layer enforcing atomic operations.

Do not implement via a "check absent then write" workflow if another writer can intervene between the two steps. Archive API needs to handle export ID uniqueness or conditional writes at the destination store. On rerun, the system returns the previously confirmed result or signals conflict; never silently overwrite an export.

If the platform does not safely restrict by prefix, use separate stores per tenant or add an access gateway with sufficiently strong authorization. A `/tenant-a/` string in a filename does not by itself create a security boundary.

## 6. Designing Trust Relationships and Credentials

### 6.1. Preferring Short-Lived Credentials from Workload Identity

The design chooses a mechanism where the platform authenticates the workload and issues short-lived credentials, avoiding distributing long-lived key files to jobs. Google Cloud also recommends preferring safer authentication methods over user-managed service account keys; see [Best practices for managing service account keys](https://docs.cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys).

Proposed flow:

```mermaid
sequenceDiagram
    participant W as Tenant A Job
    participant P as Workload Platform
    participant T as Token Service
    participant I as Invoice API
    participant A as Archive API
    W->>P: Request workload identity evidence
    P-->>W: Platform-verified evidence
    W->>T: Evidence + audience invoice-api
    T->>T: Verify trust binding and identity state
    T-->>W: Short-lived token for Invoice API
    W->>I: Invoice export request
    I->>I: Validate token and authorize tenant/resource
    I-->>W: Permitted invoice data
    W->>T: Request token for audience invoice-archive
    T-->>W: Short-lived token for Archive API
    W->>A: Create object with export ID
    A->>A: Authorize archive A and enforce create-only
    A-->>W: Object ID and write outcome
```

A token meant for `invoice-api` is not implicitly valid at `invoice-archive`. The design uses two audiences and two tokens to bound which systems accept each credential. The issuer must verify whether the principal is allowed to request that audience; never unconditionally trust a client-requested audience.

### 6.2. What Must the Trust Policy Constrain?

A trust policy does not merely say "trust provider X." It must constrain specific workloads within that trust domain:

- Issuer is in the configured list and verified using the proper mechanism.
- Subject matches the approved workload, without broad wildcards.
- Environment, project, or namespace matches design scope.
- Audience of the incoming evidence matches the receiving service or federation config.
- Target identity is statically mapped or mapped via controlled rules.
- Identity remains active and the trust relationship has not been revoked.

Do not treat labels self-declared by the application as sufficient evidence to receive production privileges. If labels, subjects, or claims can be arbitrarily changed by someone with deployment rights, control who can make those changes and the evidence issuance path.

For CI/CD federation, trusting the right issuer is still insufficient. Bind repository, ref, or deployment environment and job context via claims guaranteed by the issuer. A workflow from an untrusted pull request must not automatically receive production identities.

### 6.3. Token Lifetime and Usage

Assume the token service in the lesson supports a 15-minute TTL. The application fetches a new token before expiration, with buffer and jitter so multiple replicas do not refresh simultaneously. Never write tokens into logs, URLs, CI artifacts, images, or report data.

Token caches must distinguish at least identity and audience; if scopes or other bindings exist, include them in cache keys. A shared cache with a single `access-token` key can serve the wrong credential across tenants or target systems.

Short-lived credentials can still be stolen during their validity window. They shrink the window of exposure; they do not replace runtime protection, least privilege, and controlling access paths to the credential issuer. TLS protects transit; a bearer token extracted from runtime still must be handled as a secret.

If using JWTs, APIs must verify signatures using a trusted key source, restrict accepted algorithms, and validate issuer, audience, expiration, and required claims. Decoding the payload alone is not validation. If using opaque tokens, APIs need a corresponding validity-checking mechanism. Do not default to using ID tokens as API-calling credentials; token types must match the target API's contract.

### 6.4. Kubernetes Deployment Case

Select a dedicated ServiceAccount and bind it explicitly to the workload. Do not automatically mount credentials in containers that do not need them. With projected tokens, the application must handle token rotation; do not read once at startup and reuse forever. Tokens destined for external systems need appropriate audiences and verifiers. See [ServiceAccount token mechanisms in Kubernetes](https://kubernetes.io/docs/concepts/security/service-accounts/).

Kubernetes RBAC permissions and Invoice API invoice-reading permissions are two separate policies. Do not grant `cluster-admin` to a job merely because it needs an identity for federation. Likewise, permission to create workloads under a privileged ServiceAccount must be governed just like a path to that privilege.

## 7. Example Authorization Enforcement Point at Invoice API

The example below illustrates authorization only after authentication has completed. `VerifiedWorkload` must be constructed by the trusted authentication component; never deserialize it directly from the request. Permission sets and tenant in context are obtained from policies or verified claims per system contract.

```java
import java.util.Set;

record VerifiedWorkload(
        String subject,
        String tenantId,
        String environment,
        Set<String> permissions) {
}

record Invoice(
        String id,
        String tenantId,
        boolean finalized) {
}

interface IdentityControl {
    // Authoritative status source, including emergency blocks.
    boolean isActive(String subject);
}

final class InvoiceExportAuthorization {
    private final IdentityControl identityControl;

    InvoiceExportAuthorization(IdentityControl identityControl) {
        this.identityControl = identityControl;
    }

    void requireRead(VerifiedWorkload principal, Invoice invoice) {
        if (principal == null || invoice == null) {
            throw new SecurityException("Access denied");
        }

        boolean allowed =
                principal.subject() != null
                && identityControl.isActive(principal.subject())
                && "production".equals(principal.environment())
                && principal.permissions() != null
                && principal.permissions().contains("invoice.export.read")
                && principal.tenantId() != null
                && principal.tenantId().equals(invoice.tenantId())
                && invoice.finalized();

        if (!allowed) {
            throw new SecurityException("Access denied");
        }
    }
}
```

`Invoice` here is a record loaded from the server-side data source. For multi-invoice queries, apply tenant filters directly in the query while ensuring all data-fetching paths obey policy. Never load all multi-tenant data and rely on the client side to filter.

If `IdentityControl` fails, the system must have predefined behavior. In this design, failure causes new requests to be denied rather than skipping the check. If using a status cache to boost availability, cache TTL and emergency invalidation must be factored into real revocation latency.

The code above excludes token verification, HTTP mapping, transaction control, or audit logging. During real integration, authentication errors and authorization errors must be categorized in internal logs; external responses must not expose tenant data or unnecessary policy details.

## 8. Managing Identity Lifecycle and Administration Rights

### 8.1. Provisioning

The requester states purpose, workload, environment, data, and owner. Approvers verify the permission matrix and workload identity proof mechanism. The platform creates the account, trust binding, and role binding via a versioned, approved, and audited workflow.

Deny-path tests must execute before a production workload processes real data. Creating an identity before attaching business permissions is a normal intermediate state; do not grant temporary admin roles to get past setup steps.

### 8.2. Operations and Review

On a hypothetical 90-day cycle, owners confirm the workload still exists and permissions remain necessary. Combine usage logs with business changes to narrow permissions. Do not conclude a permission can be deleted merely because no usage was observed in a short window; quarterly jobs or rare recovery flows may exist.

Accounts lacking an owner or unattached to a workload must enter remediation. Staff changing teams must not leave machine identities unowned or retaining permissions indefinitely.

### 8.3. Admin Rights and Usage Rights Must Be Evaluated Separately

Someone might not read invoices directly yet hold permission to create keys, impersonate service accounts, or alter trust bindings. Those permissions can lead to the same data-reading capability.

The design must separately evaluate permissions to:

- Create, disable, or delete service accounts.
- Edit role bindings, trust policies, and tenant mappings.
- Issue credentials or impersonate a service account.
- Attach an account to a workload and modify code running under that account.
- View or export secrets if long-lived key exceptions exist.

Humans perform sensitive actions using personal identities, MFA, and appropriate approval flows. Automated jobs do not interactively log in with MFA; they need workload identity proof mechanisms and least privilege. Never use a personal account password and disable MFA so a job can run.

If acting on behalf of a service account for diagnostics is needed, use a temporary delegation mechanism recording the human actor and effective principal. Never download shared keys onto the entire team's machines to troubleshoot incidents.

### 8.4. Decommissioning

When retiring a job, stop its schedule and block new credential issuance, remove trust bindings, revoke permissions in target systems, then observe remaining access attempts. Clean up residual credentials and retire the account per retention policy, ensuring activity history remains traceable via a stable identifier.

Deleting a key file on a deployment machine alone does not prove all copies are gone. Deleting the deployment alone also does not guarantee already issued tokens have expired.

## 9. Revocation and Incident Handling

### 9.1. Blocking New Issuance and Blocking Usage Are Two Separate Tasks

Assume an already issued token is verified locally by an API and remains unexpired. Disabling new token issuance does not automatically inform the API that old tokens must be rejected. The effect of disabling an account or deleting keys depends on verification mechanisms and platforms; it must be verified by testing.

This design uses two layers:

1. Block new credential issuance by disabling the trust binding or identity at the issuer.
2. Block subsequent requests at Invoice API and Archive API via controlled per-subject status or blocklists.

Without the second layer, the window of continued use can last until token expiration, plus allowed clock skew and relevant cache mechanisms. Do not write "immediate revocation" in documentation when relying solely on token TTL.

### 9.2. Runbook When Tenant A Job Is Compromised

1. Identify subject, instance, run ID, and suspected timestamp; preserve needed logs.
2. Isolate the affected workload and halt new runs of A.
3. Block new credential issuance for identity A; inspect impersonation paths and related bindings.
4. Enforce blocking identity A at both Invoice API and Archive API, verifying with credentials issued prior to the incident.
5. Audit read data, created objects, and configuration changes; do not infer "no data loss" solely from having revoked tokens.
6. Fix root cause, deploy a trusted workload, and re-grant access paths after approval.
7. Verify identity B continues running within its proper scope, then document recovery results.

Hypothetical target: requests using A's old tokens are denied at both APIs within 5 minutes of the emergency block command. This target is achievable only if state propagation, caches, and all resource access paths support it. Measure empirically; a 15-minute token does not meet a 5-minute target on its own.

Do not use a shared admin account as an automatic fallback when the token service fails. Jobs can delay and retry within bounds per business error tolerance. Emergency access, if needed, must be a separate workflow with expiration, scope, and auditing.

## 10. Mandatory Exceptions Using Long-Lived Credentials

A legacy system may only support static keys or client secrets. In that case, the design must document why short-lived mechanisms cannot be used, the approver, exception expiration, and retirement plan.

Store secrets in a secret manager; workloads may only read the exact secrets needed. Never embed them in repositories, images, emails, or deployment docs. A secret manager protects storage and distribution, yet does not narrow a service account's permissions or prevent secrets from being extracted from runtime.

Key rotation procedure can include:

1. Create a new credential with the same approved scope.
2. Distribute the new version to the exact workload via secret management channels.
3. Confirm the workload uses the new version and all replicas have switched over.
4. Disable the old version, verify the old version is rejected, then clean up copies per workflow.

If the system allows two simultaneous credentials, maintain a bounded overlap window sufficient for transition. If only one credential is supported, plan downtime or an appropriate transition mechanism. For compromised credentials, prioritize isolation and blocking usage; do not mechanically follow a routine rotation schedule while leaving the old key active.

## 11. Auditing and Monitoring Design

Business logs and IAM logs must correlate without containing credentials or full invoice data. Each access decision should include:

| Information Group | Example |
| --- | --- |
| Identity | Stable subject, effective principal, original actor if delegated |
| Execution source | Workload, environment, instance ID, run ID |
| Operation | Action, normalized resource ID, verified tenant |
| Decision | Allow/deny, reason code, policy version |
| Tracking | Timestamp, request ID, trace ID, export ID |

Illustrative synthetic log record:

```json
{
  "event": "authorization.decision",
  "subject": "sa-invoice-export-prod-a",
  "workload": "invoice-exporter-a",
  "environment": "production",
  "runId": "run-example-041",
  "action": "invoice.export.read",
  "resourceId": "invoice-example-827",
  "resourceTenant": "tenant-b",
  "decision": "DENY",
  "reason": "TENANT_MISMATCH",
  "policyVersion": "invoice-export-policy-3",
  "requestId": "request-example-913"
}
```

Tenant and resource info can also be sensitive, so logs require reader access control, retention periods, and detail limits. Permissions to edit or delete audits must not be granted to the exporter. A client-sent run ID serves only to correlate events; it is not authentication evidence.

Signals worth monitoring include token requests from unfamiliar workloads, unlisted audiences, cross-tenant access, retired accounts reappearing, and out-of-process permission changes. Set thresholds around actual run schedules: a valid job rerun is not necessarily an incident, whereas an unapproved trust binding change is highly noteworthy.

## 12. Executing the Practice Lab Step by Step

### Step 1 — Diagram Data Flow and Identify Owners

Specify invoice sources, storage systems, tenants, environments, and the accountable owner per resource. Mark boundaries where credentials are issued or verified. Do not start by picking an admin role to "just get it running."

### Step 2 — Build the Identity Catalog

Create design records for A, B, test, and pipeline. For each identity, list attached workloads, who can edit workloads, and who can alter policies. Justify separation or sharing choices using risk and business needs.

### Step 3 — Complete the Permission Matrix

Translate each required call into concrete actions and resources. Compare intended role permissions against the matrix, including inherited rights and impersonation capabilities. If an API lacks support for a needed constraint, document an architectural change rather than writing an unenforceable condition.

### Step 4 — Design Trust and Credential Issuance Paths

Describe evidence sources, checked fields, mapping to service accounts, audiences, TTLs, and refresh behavior. Prove test workloads, workload B, and pipelines cannot obtain runtime identity A outside the approved path.

### Step 5 — Identify Enforcement Points

Indicate where tokens are checked and where tenants are checked in each API. If multiple entry points exist like background jobs, internal endpoints, or direct storage access, all must obey equivalent permission boundaries. One protected endpoint does not compensate for an overly broad direct access path.

### Step 6 — Write Operational Procedures

Complete owner records, reviews, credential rotation flows, revocation runbooks, and ways to detect forgotten accounts. Define behavior when the token service or identity status source fails.

### Step 7 — Collect Test Evidence

Record inputs, identity, action, expected outcome, observed outcome, and corresponding request ID. Use controlled test data; never copy tokens or secrets into reports. The test suite below is a design requirement of the exercise, not results already run on a real system.

## 13. Mandatory Test Matrix

| Scenario | Expected Outcome | Evidence to Collect |
| --- | --- | --- |
| A reads finalized invoice A | Allowed | Allow audit and in-scope data |
| A reads invoice B by direct ID | Denied | Tenant mismatch audit, no data returned |
| A sends tenant A header for invoice B | Denied | Resource tenant determined server-side |
| A reads unfinalized invoice A | Denied | Policy checks business state |
| A edits invoice or issues refund | Denied | No matching action in effective permissions |
| A creates new file in archive A | Allowed | Object ID and run ID correlated |
| A overwrites or deletes existing file | Denied | Create-only constraint actually enforced |
| A writes to archive B | Denied | Policy at store or Archive API |
| Invoice API token used at Archive API | Denied | Unaccepted audience |
| Expired token or wrong issuer | Denied | Authentication fails, does not enter business logic |
| B or test requests A's credential | Denied | Trust binding mismatch |
| Runtime A creates keys or edits IAM | Denied | No indirect admin privileges |
| Unapproved pipeline attaches identity A | Denied | Deployment and identity-attachment control |
| Token refreshed while job still running | Continues with right permissions | Does not use expired old token |
| Block A while old token still valid | Denied within measured target | Block timestamp and first denial timestamp |
| Block A while B remains running | B continues allowed | No impact outside A's scope |
| Status-checking source fails | Does not bypass control | Fail-closed behavior or approved cache bound |

Specifically, execute the revocation test using a token issued before the block. Merely attempting to obtain a new token and seeing failure does not prove circulating credentials have been revoked.

## 14. Design Mistakes to Catch During Self-Review

**Using one service account for deployment, runtime, and data cleanup.** Effective permissions become the union of all three jobs' needs; if the export job is compromised, data deletion and config alteration can also be exposed. Separate retention-driven data cleanup into its own identity if needed.

**Treating storing keys in a secret manager as completing IAM.** That is only one part of credential management. You still must restrict who reads keys, which workloads use them, resource permissions, and revocation workflows.

**Trusting internal networks or service account names.** Network location can be an additional condition; account names are only identifiers. Access decisions still rely on valid credentials and authoritative policies.

**Granting runtime permission to impersonate stronger accounts.** Direct roles may look narrow while impersonation paths expand effective privileges. Inspect the entire delegation chain and resources modifiable to execute under another identity.

**Not designing failure paths.** If on issuer failure the application falls back to a backup admin key, least privilege is lost during incidents. If during revocation only a token file on one replica is deleted, other replicas can continue accessing.

**Logging full tokens for easier diagnostics.** Logs become a secondary credential source, typically read by far more people than runtime. Use event metadata and correlation IDs instead of secrets.

## 15. Design Completion Criteria

A submission passes when reviewers can point to which identity executes each step, how workloads prove authorization to use the identity, and specific policies constraining actions on data. The two tenants and test environment have boundaries enforced at target systems, not merely described via naming conventions.

Operations sections must cover owners, review processes, identity-admin controls, and decommissioning. Revocation sections must explain how issued credentials are affected, measure blocking latency, and verify unrelated tenants keep running.

A well-designed service account is a governed relationship among workload, credential, permissions, and accountable owner. When any one of those factors changes, re-examine the remaining relationships rather than simply minting a new key and calling the job done.
