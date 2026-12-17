# Designing Dedicated Service Identities: A Case Study on Separating Identity, Privilege, and Trust Boundaries

A SaaS platform has services `OrderAPI`, `PaymentService`, `NotificationWorker`, `ReportExporter`, and `BackupWorker`. All of them run in the same cluster, share the environment variable `INTERNAL_SERVICE_TOKEN` to authenticate calls to one another, and use a single database account `app_service` with read/write privileges across the entire schema. When `NotificationWorker` processes an exploited external message, an attacker can not only send unauthorized notifications but also call the refund API, export another tenant's data, view payment tables, or create backups. The system logs audit records as "internal service" without knowing **which service actually performed the action**.

The design flaw is not merely an exposed secret key. The core issue is that **multiple distinct workloads carry the same identity and the same scope of privileges**. If one component is compromised, all shared privileges become the attacker's asset. Switching to longer tokens or adding mTLS to a few connections does not solve **excessive privileges beyond duty, lack of accountability, and confused deputy**.

**Designing dedicated service identities** means issuing, verifying, and governing **independent workload identities for each service/role with distinct responsibility boundaries**, combined with **least-privilege action permissions, verified identity propagation, tenant/resource/job scoping, key/token lifecycle, logging, and failure policies**. Separating identities does not mean every pod must necessarily have a permanent account; a service can have a stable logical identity and **short-lived instance credentials**, while a privileged job may need a specialized identity.

This lesson belongs to the **Case study service** chapter of the **Secure Design Principles** module, `SERVICE_NAME=SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. The module focuses on practicing **least privilege, secure defaults, defense in depth, and fail secure**, locating trust boundaries, reducing attack surface, and evaluating architectural decisions prior to deployment. `SPECIAL_NOTE` in the assignment is confirmed empty. All system names, tenants, tokens, policies, diagrams, and code below are **simulated cases** for deepening methodology, not complete configurations or policies immediately applicable to production.

**Learning objectives:** separate user, application, workload, instance, and job identities; build a threat model for shared service accounts; design trust domains and credential issuance mechanisms; control service-to-service calls, database/KMS/queue/egress; separate authentication from authorization; prevent confused deputy; audit and respond to identity compromise; migrate legacy systems without failing open; verify via security invariants, test cases, ADRs, and checklists.

> **Core question:** If `NotificationWorker` is compromised right now, **what can it read, which APIs can it call, on whose behalf, using which keys, for how long, how far can it escalate, and can its privileges be revoked independently?** A good design must answer with effective policies and evidence, not just diagrams.

## 1. Case study: How does a system sharing a service identity fail?

Suppose `CommerceHub` is a simulated SaaS managing orders, payments, notifications, reports, and data recovery for three tenants: **Aster**, **Birch**, and **Cedar**.

### Initial state

- `Gateway` authenticates the user session, generates `X-User-ID` and `X-Tenant-ID`, and forwards them downstream to services.
- `OrderAPI`, `PaymentService`, `InventoryService`, `NotificationWorker`, `ReportExporter`, and `BackupWorker` all share `svc-internal-prod`.
- The account's shared secret resides in a common environment and image build scripts; CI also has a copy to run integration tests.
- `svc-internal-prod` has permission to call every internal endpoint, access multiple DB tables, and access a cross-tenant object storage bucket.
- Every event entering the queue has string fields `serviceName` and `tenantId` populated by the producer; the consumer does not cross-check producer identity or task origin.
- `PaymentService` allows any caller with header `X-Internal=true` to send `refund` with `paymentId`.
- `NotificationWorker` has an HTTP client that freely calls any internal URL to fetch templates.
- Audit logs only store `principal=svc-internal-prod`, with no origin workload, job grant, or verified end-user.
- When token rotation is needed, the team must restart the entire system, so it is frequently delayed.

### Illustrative incident chain

A malformed template is injected into the notification processing flow. Assume `NotificationWorker` is compromised within process-level privileges. The attacker sees the shared token, calls `PaymentService` with the "internal" identity, uses global DB permissions to read tenant B's reports, and calls `ReportExporter` to generate a file and send it to an unapproved destination. Because all requests share the same principal, investigators struggle to distinguish routine `OrderAPI` actions from behavior originating from the compromised worker. When revoking the shared principal, checkout, payment, and notification all stop together.

### CIA impact

| Asset | Confidentiality | Integrity | Availability |
| --- | --- | --- | --- |
| Multi-tenant order data | Read other tenants' data | Modify/alter order state | Queries/exports exhaust DB |
| Payment/refund | View payment details | Create fraudulent refunds | Block checkout flow when revoking shared token |
| Email/SMS provider | Extract contact lists | Send spoofed notifications | Spam/rate-limit causes provider lockout |
| Backup/KMS | Read snapshots/key context | Delete/alter retention/key policy | Unable to recover |
| Logs/audit | Leak PII/tokens | Unable to trace action origin | Slow investigation and recovery |

**Primary problem:** the security boundary of a benign workload does not exist; any service can cause consequences equivalent to the most privileged service.

## 2. Distinguishing user, client, service, workload, instance, and job identities

"Identity" is an easily misused term. Separating these layers prevents accidentally turning **authentication of one subject** into **authorization of another**.

| Type | Answers the question | Example | Does not mean |
| --- | --- | --- | --- |
| **Human/user identity** | Who is the end user? | `user:aster:alice` | Authorized to read every resource |
| **Client application identity** | Which application is calling? | `client:partner-checkout` | Acts on behalf of all users of the partner |
| **Service logical identity** | Which function/workload is it? | `service:payment-refund` | This instance definitely runs untampered code |
| **Workload identity** | Which process/pod/job has the platform verified? | `workload:prod:notification` | Has admin rights or belongs to a self-claimed tenant |
| **Instance/credential identity** | Which execution instance or current token session? | `instance:notification:ephemeral-7` | Permanent distinct logical identity per replica |
| **Job/capability identity** | What is a specific task permitted to do? | `job:send-reminder-731` | Permission for other operations of the same service |
| **Tenant/resource identity** | Whose data is it and where does it reside? | `tenant:aster`, `order:opaque-123` | Trusted if coming from client headers |

### Three questions that must not be conflated

1. **Authentication:** Is `NotificationWorker` truly the `notification` principal issued by the authority, and at what time?
2. **Authorization:** Is principal `notification` permitted to execute `send_reminder` to the recipient of a given job?
3. **Delegation/on-behalf-of:** Which user triggered the task it is executing, and are that user's privileges still valid at execution time?

**Valid token ≠ permitted action.** A TLS client certificate proves peer identity within the trust root; it does not automatically authorize issuing refunds, reading databases, or moving data across tenants.

### Scoping identity by accountability boundary

A separate principal is not needed for every small method, but separation is required when **privileges, key custody, risk, ownership, blast radius, or revocation conditions** differ. For example, `payment-read` and `payment-refund` can use different runtimes/roles; a `BackupRestoreOperator` should not share a principal with `BackupWriter`.

## 3. Trust boundary analysis for identity

```mermaid
flowchart TD
    USER["User / partner"] --> EDGE["Gateway: user/client authn"]
    EDGE --> ORDER["OrderAPI: verified user context"]
    ORDER --> REG[("Trusted order + tenant registry")]
    ORDER --> JOB[("Job registry / message bus")]
    JOB --> NOTIFY["NotificationWorker: own identity"]
    JOB --> PAYMENT["PaymentWorker: own high-impact identity"]
    JOB --> REPORT["ReportExporter: own scoped identity"]
    NOTIFY --> MSG["Message broker: recipient-bound grant"]
    PAYMENT --> PAY["Payment service: domain PEP"]
    REPORT --> DATA["Report service: tenant/field PEP"]
    DATA --> DB[("Tenant-scoped data")]
    REPORT --> EGRESS["Egress broker: approved destination"]
    EGRESS --> VENDOR["Approved external recipient"]
    AUTH["Workload identity issuer + attestation"] --> NOTIFY
    AUTH --> PAYMENT
    AUTH --> REPORT
    POLICY["IAM / policy registry"] --> PAY
    POLICY --> DATA
    POLICY --> EGRESS
    NOTIFY -.-> AUD[("Security audit")]
    PAYMENT -.-> AUD
    REPORT -.-> AUD
```

### Boundaries that must be enforced

1. **Client → gateway:** do not trust self-claimed `X-User-ID`, `X-Tenant-ID`, `X-Internal` from the client; verify user/client tokens.
2. **Gateway → API:** pass verified identity over a protected channel with appropriate audience/TTL; backends must not trust context from arbitrary network sources.
3. **API → queue:** job payloads include producer, action, resource, tenant, grant/version, and expiry; the queue does not turn a string `tenantId` into authority.
4. **Issuer → workload:** only workloads properly attested/verified for provenance by the platform receive the identity for the right namespace/service account/environment.
5. **Workload → service:** mTLS/JWT or other peer authn mechanisms must be combined with **authorization per action/resource/tenant**.
6. **Service → DB/KMS:** actual IAM/roles restrict exact operations, with no shared broad read/decrypt/admin.
7. **Workload → egress/vendor:** a dedicated identity must not freely pick recipients; exports must verify data projection/destination/purpose.
8. **Audit/control plane:** policy/role/issuer/token changes have owners and evidence; a compromised worker must not modify policies to grant itself more privileges.

### Paths bypassing the API gateway must also be checked

A service account may be used directly in batch jobs, migration scripts, ETL, webhooks, and cron jobs. These paths must still use **appropriate identity and PEPs**, even without a user HTTP request. Do not treat `internal` as a trusted boundary merely because an IP belongs to a VPC or cluster.

## 4. Threat model and attacker capabilities

### Actors, entry paths, and target assets

| Actor/starting point | Can control | Common targets attempted |
| --- | --- | --- |
| Authenticated tenant user | Order IDs, file templates, API payload | Cross-tenant resources, queue injection |
| Anonymous client | Webhooks/URLs/traffic | DoS, spoofed headers, SSRF |
| Compromised notification worker | Memory, filesystem, and network within sandbox | Shared tokens, DB, payment/refund, metadata |
| Malicious dependency/build script | Package/runtime/CI process permissions | Deploy keys, workload credentials, artifacts |
| Insider/operator | IAM/roles/configs/grants and emergency paths | Privilege escalation, audit tampering |
| Compromised cloud/cluster control plane | Workload identity bindings/instance placement | Impersonation/cert issuance, broad lateral movement |
| External vendor/connector | API responses, webhook events, retention/copies | Confused deputy, data leakage, replay |

### STRIDE for service identity

| STRIDE | Misuse case | Control to verify |
| --- | --- | --- |
| **Spoofing** | Worker A poses as `payment-service` using self-claim or shared key | Issuer verification, workload attestation, service-specific audience |
| **Tampering** | Queue payload alters `tenantId`, action, or recipient | Trusted job registry, signed/bound metadata, backend PEP |
| **Repudiation** | A shared principal cannot distinguish the actual actor | Per-service identity, event correlation, policy versions |
| **Information disclosure** | `notification` reads DB/secrets of another tenant | Least privilege, DB policy, KMS, scoped grants |
| **Denial of service** | Compromised worker floods endpoints/queues to exhaust quotas | Rate budgets, network segregation, bulkheads |
| **Elevation of privilege** | Service calls IAM/admin APIs, uses token with wrong audience | SoD, deny-by-default, short-lived scoped identities |

### Do not promise defense against every attacker class

If an attacker controls node root, the issuer trust root, or the cloud control plane, identity theft/impersonation risks can arise beyond ordinary process boundaries. A well-designed service identity **reduces blast radius within the defined threat model**; it does not prove the system resists every form of compromise. Depending on risk level, **dedicated nodes/accounts, hardware-backed credentials, confidential workloads, independent CA/issuers, or additional operational controls** may be required.

## 5. Security invariants and baseline acceptance criteria

The `SI-xx` invariants are **internal illustrative rules for the case study**, not terms or section numbers from an official standard.

> **SI-01 — Distinct service principal:** Each service/role with different privilege levels and impact uses a dedicated principal with clear owner and scope; no shared credential across all backends.

> **SI-02 — Verified workload provenance:** Identity is issued only after the platform verifies the correct workload context, environment/namespace/service account, and trust domain per the threat model.

> **SI-03 — No self-proclaimed identity:** Callers cannot escalate privileges via self-claimed `serviceName`, `X-Internal`, `X-Tenant-ID` strings, or metadata.

> **SI-04 — Audience-bound credentials:** Credentials/tokens are accepted only by the designated service for the intended audience/purpose; user ID tokens are never used as workload access tokens.

> **SI-05 — Least action privilege:** Notification has no refund privilege, ReportExporter cannot modify IAM, BackupWriter cannot delete retention/keys.

> **SI-06 — Resource/tenant scope:** A valid workload identity is insufficient; job, tenant, owner, data classification, and resource must be verified at the point of use.

> **SI-07 — Separation of duties:** Privileges to create/approve/execute/refund/export/restore and modify policies are separated by risk.

> **SI-08 — Short-lived credentials:** Identity credentials have appropriate TTL/rotation, are never reused indefinitely, and have a revocation/incident plan.

> **SI-09 — No ambient secrets:** Low-trust workers do not receive global DB passwords, cloud admin tokens, or signing keys unnecessary for their task.

> **SI-10 — Confused deputy resistance:** Trusted brokers/services verify caller, action, target resource, tenant, requested recipient, and authoritative job context before exercising their own privileges.

> **SI-11 — Secure transport:** Peer/channel authentication and transport encryption are properly enforced, never disabling TLS verification to bypass incidents.

> **SI-12 — Independent data control:** DB, object storage, KMS, message broker, and egress policies continue to constrain privileges even when network/mTLS peers are valid.

> **SI-13 — Async freshness:** Delayed/retried jobs check grant/role/resource versions and state at execution time, never trusting stale authorization indefinitely.

> **SI-14 — Fail secure:** Failures in the identity issuer, policy service, KMS, or broker never fall back to a shared root credential or allow-all.

> **SI-15 — Audit attribution:** Security events record verified workload principal, actor/delegation when applicable, job/resource refs, decision/effects, and policy/credential versions without leaking tokens/PII.

> **SI-16 — Bounded blast radius:** A compromised workload cannot take over other nodes/clusters/tenants or exhaust system-wide resources beyond the risk budget.

> **SI-17 — Independent revocation:** `notification` privileges can be revoked without disabling all services sharing a principal.

> **SI-18 — Protected identity control plane:** Entities that issue identities, modify trust policies, and deploy workloads do not share the same privileges as application runtime by default.

> **SI-19 — No forbidden effects:** DENY, revoked grant, expired token, failed auth, or policy timeout never produces unauthorized payment/export/DB mutation/vendor calls.

> **SI-20 — Positive business continuity:** Legitimate tasks continue operating within SLOs when authorization is enabled; `deny-all` does not count as proof of a usable architecture.

### Verifying each invariant

An assertion that `notification` cannot call refund must verify **actual token/peer, policy backend, side effects on the payment ledger, and both direct HTTP/queue paths**. Seeing an API return `403` is insufficient if a job was already enqueued before the PEP ran. For `SI-17`, test revoking notification in staging while legitimate OrderAPI/PaymentService flows continue serving.

## 6. Designing identity inventory and ownership

Before issuing a new identity, determine **which services exist, why they must call other systems, and exactly which permissions they need**. An inventory can combine the application catalog, runtime deployment metadata, cloud IAM, database accounts, client certificates, queue consumers, and CI identities; however, **read only authorized sources** in the actual deployment environment.

### Service inventory for CommerceHub

| Proposed principal | Owner | Required data/operations | Not needed |
| --- | --- | --- | --- |
| `svc-order-api` | Order team | Create/read orders per verified user/tenant | Direct refunds, read raw backups |
| `svc-inventory` | Inventory team | Reserve/release stock per order grant | Read customer contacts, payments |
| `svc-payment-authorize` | Payments team | Authorize/capture per payment contract | KMS admin, bulk customer export |
| `svc-payment-refund` | Payments/security owner | Refund per actor approval, amount/state | All payment accounts, self-modifying approval policy |
| `svc-notification` | Messaging team | Read contact projection and send job-bound messages | Refunds, global database read |
| `svc-report-export` | Reporting/privacy owner | Generate reports for exact rows/fields/tenant/recipient | IAM edits, wildcard egress |
| `svc-backup-writer` | Backup team | Write immutable recovery copies per retention | Restore to production, delete retention |
| `svc-restore-operator` | Recovery/security | Restore staged scope per approval | Modify role policies and backup evidence at will |
| `svc-audit-collector` | Security platform | Write schema-validated audit events | Read all tenant business DBs |
| `ci-build-untrusted` | Build/platform | Build/test artifacts without production secrets | Deploy to production, sign releases |
| `ci-release-promoter` | Release security | Promote approved artifacts with dedicated identity | Run arbitrary PR code with that credential |

### Identity should not "proliferate" indefinitely

If every replica had its own IAM role name requiring manual creation/issuance/revocation, operability would degrade and teams would fall back to sharing root as a shortcut. Layering solves this:

- **Logical service principal** has a stable policy for the role.
- **Ephemeral workload/instance credential** is obtained via the issuer once the runtime is authenticated.
- **Job grant** scopes resource/tenant/purpose per execution.

This allows automatic instance rotation while preserving exact identity in audit logs, without needing a permanent static API key per pod.

### What permissions should an owner have?

A service owner may request additional permissions and review impact, but must not unilaterally modify **IAM roles, trust policies, issuer configs, audit retention, and deployment admission policies** when risk is high. Separate **requester/approver/deployer/monitor** or use appropriate policy-as-code/JIT workflows.

## 7. Choosing an identity issuance mechanism: cloud workload identity, SPIFFE, mTLS, or tokens?

No single protocol fits every platform. What must be verified is **which authority attests the workload, what evidence grants credential issuance, how peers verify it, and where permissions are subsequently enforced**.

### Common options

| Option | Strengths | Cautions |
| --- | --- | --- |
| **Cloud workload identity federation** | Binds runtime workload to IAM identity without embedding long-lived cloud keys | Trust relationships/issuer/audience/subject mappings can be overly broad |
| **Kubernetes ServiceAccount + token projection** | Tokens are issued per pod/namespace/service account and can bind audience/TTL | Does not automatically constitute service-to-service or data resource authz |
| **SPIFFE/SPIRE-style workload identity** | Workload attestation, SPIFFE URI identifiers, issues X.509/JWT SVIDs | Must operate trust domain, attestation policy, issuer/rotation/consumers |
| **Service mesh mTLS identities** | Peer authn between workloads, per-service policies | Proxy/mesh bypass, route/action policies, and user delegation are still required |
| **Platform managed identity** | Avoids hardcoded secrets on supported cloud workloads | Cloud-specific scoping, metadata/token endpoint protection |
| **Short-lived OAuth client credentials** | Machine-to-machine access tokens with scopes/audience | Client authentication/secret custody, token replay, resource policies |
| **HSM/PKI-backed service certs** | Peer/instance identity with dedicated key management | Provisioning, expiration, revocation, and app-level authz |
| **Static API key/service password** | Simple to start | Easy to copy, hard to attribute/rotate; must limit scope and expiry if forced to use |

### Illustrative SPIFFE IDs

```text
spiffe://prod.commercehub.internal/ns/orders/sa/order-api
spiffe://prod.commercehub.internal/ns/payments/sa/payment-refund
spiffe://prod.commercehub.internal/ns/messaging/sa/notification-worker
```

These are **illustrative identifiers**; the `ns/.../sa/...` string depends on designed registration/attestation conventions and does not guarantee that writing the URI creates a trusted identity. A workload must be verified as eligible by the issuer/agent before receiving an **SVID**, and the recipient must verify the **trust bundle/trust domain/peer identity**. A valid certificate still does not imply `refund` permission.

### X.509-SVID vs. JWT-SVID

- **X.509-SVID** typically serves workload authentication in an mTLS channel; requires certificate chain and identity validation.
- **JWT-SVID** can serve as a workload identity verification token with a specific audience; requires verifying issuer/trust bundle, signature, audience, and expiration.
- Depending on architecture, a workload may use mTLS to a gateway and exchange a dedicated token/grant for the target service.
- Never use browser ID tokens or tokens with a different audience as machine-to-machine credentials.

Implementation details must reference the deployed platform's documentation and version; **do not write custom cryptography signing/parsing based on examples in this lesson**.

### Avoid sharing one root across dev/staging/prod

If a development issuer can mint `prod/payment-refund`, an attacker in dev can impersonate production. Use separate **trust domains, accounts/projects, issuer identities, audiences, and policy boundaries** across environments; never allow a staging certificate to be accepted by production services under the same service name.

## 8. Workload attestation and trust-to-credential binding

To reliably issue dedicated identities, the issuer must answer: "Is the workload requesting this credential truly the registered role?" This typically combines **runtime platform identity, namespace/service account, attested workload labels/selectors, image/provenance, or cloud instance context** according to the assurance target.

### Controlled identity issuance

```mermaid
sequenceDiagram
    participant R as Runtime scheduler
    participant W as Worker instance
    participant I as Workload issuer/agent
    participant P as Registration/policy authority
    participant S as Destination service
    R->>W: Start approved workload instance
    W->>I: Request short-lived credential
    I->>P: Verify workload selectors and trust domain
    P-->>I: Registered identity and issuance policy
    I-->>W: Scoped, time-bound workload credential
    W->>S: Authenticated connection/token
    S->>S: Verify peer, audience, action and resource scope
    S-->>W: PERMIT or DENY, safe audit
```

### Trust assumptions that must not be overlooked

- Who has permission to create pods/service accounts or attach workload labels?
- Which AI/caller can attach `serviceAccountName=payment-refund` to an arbitrary workload?
- Can a runner assume a production service account via federation?
- Can a compromised node/agent issue identities to spoofed workloads?
- Where are credentials stored—filesystem/tmpfs/memory? Can they be mounted into a sidecar/adjacent container?
- When a workload terminates or changes role, how do old identities expire/get revoked?
- Do replicas scheduled across multiple regions receive the right trust domain?

### Overly broad trust policies

Anti-pattern example: a federated IAM role allowing **any service account in namespace `default`** to assume a production role; or a token exchange accepting any JWT from the same issuer without checking `sub`/audience. Bind **issuer, audience, subject/selectors, environment, workload type, and role** with positive/negative tests.

### Attestation does not replace artifact controls

Platform verification that a pod uses `serviceAccount=notification` does not prove the code inside the image has not been tampered with. Add **artifact provenance/digest, signed releases, deployment admission, and runtime behavior monitoring** when risk requires. Conversely, a signed image does not mean the process received the right IAM role; verify **effective permissions**.

## 9. Authentication vs. authorization in service-to-service calls

A successful mTLS connection verifies the peer under a trusted PKI. Allowing service A to call service B does not automatically allow it to **read every row** or **execute every RPC** on B.

### Multi-dimensional authorization decision

```text
decision = authorize(
  verifiedCallerIdentity,
  requestedAction,
  verifiedResourceOwner,
  tenantScope,
  jobOrUserDelegation,
  currentWorkflowState,
  securityPolicyVersion
)
```

### Service/action matrix

| Caller identity | Action | Enforcement point | Expected outcome |
| --- | --- | --- | --- |
| `svc-order-api` | `inventory.reserve` | Inventory domain/tenant/order grant | PERMIT if order is valid |
| `svc-notification` | `notification.send` | Messaging broker, approved recipient/job | PERMIT if job is valid |
| `svc-notification` | `payment.refund` | Payment domain PEP | **DENY**, no refund created |
| `svc-report-export` | `report.read_rows(A)` | Warehouse/tenant scopes | PERMIT exact fields/job |
| `svc-report-export` | `report.read_rows(B)` with job A | Data PEP | **DENY**, no B rows read |
| `svc-payment-refund` | `payment.refund(A)` | Approval/SoD/state/idempotency | Conditional PERMIT |
| `svc-backup-writer` | `backup.put_immutable` | Backup service policy | PERMIT within scope |
| `svc-backup-writer` | `backup.delete_retention` | Backup control plane | **DENY** |
| `ci-build-untrusted` | `release.promote_prod` | Protected artifact promoter | **DENY** |

### Peer authorization vs. domain authorization

A service mesh or gateway can verify that **caller `svc-notification` is allowed to reach MessagingService's port/route**. However, `MessagingService` must verify **job/tenant/recipient/message type and current grant** at the point of delivery. Allowing a service to call `/messages` is not permission to send any message to anyone.

### Backends must not trust internal headers

Broken pattern:

```text
GET /internal/orders?id=...
X-Service-Name: payment-refund
X-Internal: true
X-Tenant-ID: Birch
```

These values can be populated by a client or compromised workload. Backends must derive **peer identity from a trusted channel/token** and tenant/resource from a **protected registry**, not from submitted strings. When forwarding user context, include **audience/expiry/binding** and have the backend recheck business permissions.

## 10. Least privilege across action, data, and time

Separating identities is only the first step; if all identities still have `*` policies, the blast radius remains wide. The goal is **effective least privilege** at each downstream system.

### Decomposition along three axes

| Axis | Description | Example |
| --- | --- | --- |
| **Action** | Only required operations | `send_reminder`, not `refund_payment` |
| **Resource/tenant** | Only scoped objects/rows/tenants | `reportId=R7, tenant=Aster` |
| **Time/context** | Only while grant/job/approval is valid | `expiresAt`, `grantVersion`, `approvalRef` |

### Permissions must target specific objects

```yaml
# Internal policy pseudocode, NOT an actual Kubernetes/IAM resource.
principal: svc-notification
allow:
  - action: message.send_reminder
    service: messaging-broker
    resourceScope: approved-job-recipient
    dataProjection: [recipientRef, localizedTemplateId, orderRef]
deny:
  - payment.refund
  - database.query_all
  - iam.change_policy
  - backup.delete_retention
  - external.http_any_url
```

An app-level policy **does not replace** IAM/storage/network controls. If a service account directly holds a DB admin password, it can bypass the broker and read data despite API policies. Test **effective DB, object storage, KMS, message broker, and network privileges**, not just a `canAccess` helper.

### Separate credential issuance from business approval

A platform-issued workload identity proves "this is `payment-refund`". A refund command additionally requires an **approved intent** specifying payment, amount, actor/role, tenant, state/version, idempotency key, and SoD. Never grant `svc-notification` payment refund privileges merely because the service resides in the same namespace.

## 11. Delegation and confused deputy: "on behalf of user" does not mean full privilege

A service with broad privileges acting on behalf of users can be abused: an attacker submits an out-of-scope resource ID, and the service uses its own database identity to read that document and return it to the attacker. This is a **confused deputy**: the deputy holds authority but fails to validate the caller's request.

### Sample delegation chain

```text
Alice (tenant Aster, can read Order A)
  -> Gateway (verified Alice session)
  -> OrderAPI (svc-order-api + Alice context)
  -> ReportExporter (svc-report-export + specific job grant)
  -> DataService (tenant Aster rows projection)
  -> Recipient broker (approved Aster destination)
```

Each hop must know the **caller workload, associated user if any, intent, resource/tenant, audience, TTL, and authority**. Copying an `X-User-ID=Alice` header across five services does not substitute for verified end-to-end delegation.

### Three ways to constrain deputy privileges

1. **Backend domain PEP:** recheck resource ownership/action/state upon read/write; limits impact even if the gateway is bypassed.
2. **Capability/job grant:** a trusted registry stores exact action/tenant/resource/recipient with TTL and issuer; the worker receives only an opaque job ID, and the broker re-verifies it.
3. **Data-layer constraints:** database row-level constraints, tenant-specific stores/keys, object ACLs, and network egress reduce bypass paths.

### Delegated tokens and token exchange

If service-to-service calls must propagate user authority, use **token exchange or audience-specific assertions**, short-lived and verified by the destination; do not forward raw frontend access tokens to every service or vendor. A service can hold **two identities simultaneously**: a workload identity to verify the peer and a delegated user authority to verify intent. Never combine them by taking the union of all roles and permitting.

### When there is no end user

Scheduled maintenance or reconciliation jobs may lack a direct user. Use a **service/job identity + maintenance policy + approval if sensitive**, rather than fabricating `userId=admin` to pass an API. Logs should record `initiator=scheduled-job` and verified operator/approval when present.

## 12. Queues, events, and background jobs: don't lose identity across async boundaries

HTTP flows usually carry caller context at request time. When `OrderAPI` enqueues an event, a worker picks up the message minutes later when **roles, resource ownership, policy, or consent state may have changed**. A message sent by a producer is not permanent authorization for the consumer.

### Layering authority

- **Producer identity:** who is allowed to publish this event type/route to the queue?
- **Message provenance:** did the event come from a verified producer; what payload/version/tenant bindings need integrity?
- **Consumer workload identity:** who is allowed to subscribe and process the event?
- **Job grant:** which exact action on which resources/recipients is the consumer permitted to perform, and for how long?
- **Current-state check:** at execution time, are the resource/tenant/role/policy still eligible?
- **Idempotency/effect ledger:** redelivery/retry does not produce duplicate charges/notifications/exports.

### Illustrative event contract

```json
{
  "eventType": "order.reminder.requested",
  "eventVersion": 1,
  "jobId": "job-opaque-731",
  "orderRef": "order-opaque-123",
  "tenantRef": "tenant-aster",
  "producerRef": "svc-order-api",
  "purpose": "send_order_reminder",
  "grantRef": "grant-opaque-99",
  "deadline": "2026-12-03T06:00:00Z"
}
```

**Do not trust all self-reported event fields.** Queue metadata `producerRef` may just be a string; to prevent message tampering/provenance spoofing, rely on **authenticated broker producer identity, topic/queue ACLs, a trusted job registry, or cryptographic signatures/trusted sources**. The consumer obtains verified tenant/order/recipient from the job authority, never letting the event dictate another tenant.

### Preventing stale authority

```text
At enqueue:
  verify actor/intent; bind job/action/resource/tenant/recipient.

At dequeue:
  authenticate workload; verify producer/job provenance.

At effect:
  recheck grant expiry/version, resource state,
  recipient/purpose constraints, idempotency.

On fail:
  do not send/do not refund/do not export; write safe result.
```

If a workflow allows an approved transaction to continue even if the user logs out, document the **business and legal/contractual conditions** clearly. Neither apply "every logout cancels every transaction" blindly to everything, nor assume queued jobs remain valid forever.

### Separate broker IAM from payload authorization

A worker with `queue.consume` does not automatically hold `payment.refund`. A producer with `queue.publish` does not automatically hold authority to create a valid refund job. Queue ACLs govern **message transport**, while the Payment domain PEP governs **business validity**.

## 13. Service identity in Kubernetes and the cloud

On a container platform, separating roles by **namespace, service account, workload identity binding, and cloud IAM roles** is a common pattern. Specific configurations depend on the provider and runtime version.

### Mapping diagram

```text
Deployment order-api
  -> Kubernetes ServiceAccount order-api
  -> workload principal svc-order-api
  -> API operations order.create/read_scoped

Deployment notification-worker
  -> Kubernetes ServiceAccount notification-worker
  -> workload principal svc-notification
  -> messaging broker send_reminder only

Job payment-refund
  -> dedicated ServiceAccount payment-refund
  -> workload principal svc-payment-refund
  -> approved payment operation + job grant
```

### Illustrative Kubernetes manifest (do not deploy verbatim)

```yaml
# Illustrative Pod spec fragment; must be paired with Deployment, admission,
# mesh/network policy, credential issuer, and cloud IAM role bindings.
spec:
  serviceAccountName: notification-worker
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example/notification-worker@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

**Important limitation:** `automountServiceAccountToken: false` avoids auto-mounting the default token, yet another workload identity solution might require a **dedicated projected/audience-bound token** or agent/socket; do not blindly disable the active issuer mechanism without designing credential acquisition. `runAsNonRoot`/seccomp/readOnlyRootFilesystem do not prove IAM, tenant isolation, or broker authz.

### Cloud federation bindings

A recommended trust policy allows only the exact **issuer, audience, and subject** (e.g., `system:serviceaccount:messaging:notification-worker`) to assume role `notification-send`. Never use wildcard patterns matching **any namespace/SA, any environment, or any audience** merely for deployment convenience. Verify actual cloud provider semantics and test **effective role assumption** using identity fixtures.

### Node trust and sidecars

If co-locating multiple pods on the same node carries high risk, identity agents/meshes, node isolation, sandboxed runtimes, or dedicated worker pools may be necessary. A service account name is not a defense against an attacker with root privileges on the node. Separate trust domains (dev/staging/prod; regions if needed) and never allow a lower-trust CA/issuer to mint production principals.

## 14. Workload authentication with mTLS and audience-bound tokens

Two services often need both **connection-level peer verification** and **scoping for the requested action**. Simple pattern:

```mermaid
sequenceDiagram
    participant N as NotificationWorker
    participant M as MessagingService
    participant I as Identity verifier/trust bundle
    participant J as Trusted job registry
    N->>M: mTLS connection + send_reminder(jobId)
    M->>I: Verify peer identity/trust domain
    I-->>M: svc-notification verified
    M->>J: Fetch job, tenant, recipient, grant
    J-->>M: Trusted job context
    M->>M: Check action, expiry, allowed recipient
    alt Authorized
      M-->>N: Accepted, effect ID
    else Unauthorized or unavailable
      M-->>N: Denied/held, no outbound send
    end
```

### Do not equate mTLS with user delegation

An mTLS peer `svc-order-api` calls `PaymentService` for user Alice. Peer authn only verifies `OrderAPI` is a valid workload; PaymentService still needs **approved payment intent, tenant, amount, user/actor authorization, and workflow state**. Never treat a certificate identity alone as "the user consented".

### Token requirements

| Requirement | Why it is needed |
| --- | --- |
| Trusted `iss` | Reject tokens from unknown/dev issuers |
| Exact `aud` | A token for MessagingService cannot be used at PaymentService |
| Valid `exp`/`nbf` | Reject expired/not-yet-valid tokens |
| Allowed token type/scope | Do not accept login ID tokens as service access tokens |
| Subject/workload binding | Know the actual calling principal; do not trust `serviceName` in JSON |
| Proof-of-possession/binding where applicable | Limit the value of copied tokens |
| Revocation/freshness | Revoked roles/grants cannot perform sensitive actions |
| Safe clock skew | Do not open an indefinite validity extension window |

When using self-contained JWTs, revocation is not automatically instantaneous everywhere. Design **short TTLs, current-state lookups, denylists/versions, or rotation** proportional to risk; never assume "deleting the token from the worker" suffices once a token may have been copied.

### Avoid improper-audience token forwarding

A token issued for `ReportAPI` should not be forwarded to a notification vendor. When acting on behalf of a user, use **token exchange/on-behalf-of flows** with a dedicated audience, subject/actor chain, and minimal scope—or keep credentials inside a server-side broker. Never pass bearer tokens in URLs, logs, or exceptions.

## 15. Database IAM and row/tenant permissions

Separating identities only matters if they genuinely **do not share a single DB master credential**. For multi-tenant databases, choose isolation aligned with the threat model: **separate DB/schema/roles, row-level policies, stored procedures/brokers, query projections, or a combination**.

### Examples of DB-level roles

| DB principal | Granted | Denied |
| --- | --- | --- |
| `db-order-api` | Orders under tenancy constraints, approved writes | Refund ledger updates, raw audit deletion |
| `db-payment-service` | Payment state/ledger via approved operations | Bulk customer profile queries |
| `db-report-worker` | Report projections per job/tenant/purpose | All-tenant SELECT/GRANT ROLE |
| `db-notification` | May need no direct DB access; use contact broker | `SELECT * FROM customers` |
| `db-audit-collector` | Append event schema via scoped API | Business data reads/audit UPDATES |
| `db-migration-admin` | Approved/time-bound schema maintenance | Persistent runtime service usage |

### Row-level authorization is more than a client-supplied WHERE clause

Anti-pattern:

```sql
-- Wrong when tenant_id comes directly from payload without verification.
SELECT * FROM documents WHERE tenant_id = :clientTenantId;
```

A safer approach uses **verified tenant context** from an authoritative principal/job source, enforced at the domain PEP and DB roles/row policies where available, backed by cross-tenant tests. With connection pooling, ensure **tenant session context is reset between requests** and do not rely on mutable global variables shared across concurrent sessions.

### Token-based database auth

Some platforms issue short-lived database credentials based on workload identity. This improves upon permanent passwords, yet if the role holds `SELECT ANY TABLE`, least privilege is still absent. Verify **effective DB GRANTs, search path/schema, row policies, privilege escalation, stored procedure execution, and IAM mapping**.

### Privileges through derived data

A worker barred from reading raw customer data but allowed to query an `analytics_summary` containing small groups can still infer PII. Evaluate **fields, aggregates, caches/indexes, lineage, and export controls**; separating identities does not automatically resolve derived-data risks.

## 16. Workload access to KMS, object storage, backups, and secrets

Systems holding keys, object storage, and backups often concentrate very high privileges. Distinguish **reading objects, decrypting keys, creating copies, altering retention, restoring, and deleting keys**; a workload should not hold all of these simply because it has a valid identity.

### Permission matrix

| Principal | Object storage | KMS | Backup/restore |
| --- | --- | --- | --- |
| `svc-notification` | No customer document reads | No backup key decryption | No backup access |
| `svc-report-export` | Write one private job output | Only needed key op via scoped service | Cannot alter retention |
| `svc-backup-writer` | Write protected backup target | Encrypt/GenerateDataKey per policy | No delete/restore/retention admin |
| `svc-restore-operator` | Read staged backup when approved | Decrypt via approved recovery workflow | Restore to staged scope with audit |
| `svc-key-policy-admin` | No direct raw customer data access | Change key policy via SoD/JIT | Cannot unilaterally delete restore evidence |

### Encryption does not replace authorization

If `svc-notification` has permission to use a KMS key to decrypt every tenant, "data is encrypted" does not restrict the worker's privilege. Require **key/resource policies, scopes, verified encryption contexts, ownership checks, and actual decrypt tests**.

### Key and credential failure modes

If the backup writer's key is revoked mid-run, the backup job must yield a clear failure outcome, not silently write an unencrypted copy. If a restore operator holds a key but lacks tenant/job approval, do not restore production data. During key rotation, maintain **recoverability of older backups within retention** without leaving old keys active indefinitely without control.

### Secret manager

Do not inject all secrets into pod environments or grant generic `readAllSecrets` to service accounts. Use **scoped secret manager/vault access + short-lived credentials + rotation**, with a defined caching policy and safe error handling. Never log secret values in debug logs, core dumps, or traces; tests must use canary secrets with **zero production privileges**.

### Trusted time and replay

Token expiry, backup retention, and approved restore windows must prevent a worker from tampering with local system time to extend its own privileges. Verify clocks/time policies at the authority and backend, using **fencing/versions/ledgers** where reprocessing could cause side effects.

## 17. Egress, vendor identities, and recipient-bound authorization

Even with a dedicated service identity, `ReportExporter` can still leak data if it has `httpPost(anyUrl, anyData)`. Egress is **another trust boundary** requiring recipient, action, purpose, field, and network checks.

### Report export contract

```text
producer: svc-report-export
jobId: job-opaque-84
tenant: Aster (verified from trusted registry)
action: report.export
dataset: invoices-authorized-view
fieldProjection: [invoiceRef, amount, timestamp]
recipient: recipient-ref-in-approved-registry
destination: bound HTTPS endpoint / approved region
recordLimit: 500
expiresAt: short time
```

This grant does not allow `svc-report-export` to:

- Read Birch/Cedar data, even if the payload specifies `tenant=Birch`.
- Export raw customer profiles or decrypted backups.
- Pick arbitrary URLs/regions outside the recipient registry.
- Use `NotificationWorker` or cloud admin credentials to call vendors.
- Raise the limit by editing `recordLimit` in the message.

### External vendor authentication

Applications may use OAuth clients, scoped API keys, mTLS, or signed requests to call vendors; credentials must be **scoped only to the appropriate vendor/audience/endpoint**, never sent across redirects to unknown hosts. Vendor responses remain **untrusted data** until domain validation. Provider contracts on retention, logging, onward transfer, and privacy require separate review; identity alone does not guarantee the data recipient respects purpose.

### Preventing SSRF and direct egress bypass

The broker validates **registered destinations, URI schemes, DNS/IP ranges, redirects, request bytes, response sizes, and timeouts** per the threat model. Independent network enforcement is required so workers cannot reach the Internet directly bypassing the broker. Do not rely solely on `hostname.startsWith("approved")` or allow all `https://`.

### Vendor API keys do not belong in arbitrary workers

If every worker mounts the same `VENDOR_GLOBAL_API_KEY`, a compromised notification worker can send reporting exports. Keep keys inside the broker with **per-connector identities**, letting only the broker execute approved methods/recipients; audit caller identity and job association.

## 18. Lifecycle: provisioning, renewal, revocation, and decommissioning service identities

Dedicated identities are only effective when they have a **managed lifecycle and independent revocation**. Shared keys/tokens surviving for years create hard-to-detect, hard-to-rotate risks and often end up in images, CI artifacts, or logs.

### Identity lifecycle

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> REVIEWED: owner + capability + threat review
    REVIEWED --> REGISTERED: trust binding approved
    REGISTERED --> ISSUED: workload attestation
    ISSUED --> ACTIVE: peer and policy verified
    ACTIVE --> ROTATING: short-lived renewal
    ROTATING --> ACTIVE: new credential verified
    ACTIVE --> SUSPENDED: incident/privilege drift
    SUSPENDED --> REVOKED: disable trust binding / grant
    ACTIVE --> RETIRED: workload decommission
    REVOKED --> CLOSED: verify no old credential accepted
    RETIRED --> CLOSED: remove roles, keys and paths
    CLOSED --> [*]
```

### Provisioning

A request saying "new service needs DB access" must specify **service owner, workload binding, environment, exact actions/data, tenant/resource, issuer/audience, TTL, failure behavior, and tests**. If information is missing, default to **deny/review**, never granting a temporary `db-admin` role.

### Rotation

Short-lived tokens/certificates reduce exposure windows if leaked. However, rotation also requires **client renewal, clock synchronization, controlled CA/key trust overlap, retry behavior, credential caching**, and staging tests. A rotation procedure that breaks all requests can pressure operators into disabling verification; plan ahead.

### Revocation

Revocation can occur across multiple layers:

- **Issuer/trust binding:** stop issuing new credentials for the old workload.
- **Service authorization policy:** stop permitting actions from that principal.
- **Grant/job registry:** invalidate task/tenant/resource grants.
- **IAM/DB/KMS:** revoke effective roles/access.
- **Network egress:** block connections from suspected workloads/namespaces.
- **Runtime scheduling:** quarantine/kill pods/instances and deploy a clean build.

**Do not equate revoking the issuer with revoking already-issued tokens.** Self-contained tokens or certificates within their TTL may still be accepted if backends have not refreshed policy/trust caches. Critical actions require **fresh decisions/short TTLs/revocation handling** proportional to risk; never claim "deleting the token from the worker" suffices once copied.

### Decommissioning

Deleting a deployment does not automatically delete service accounts, federated trusts, IAM roles, DB users, queue topics, and vendor API keys. Decommissioning checklists must **enumerate all grants/credentials/certificates/trust bindings/data access paths** and test that the old actor retains no access.

## 19. Fail secure and availability during identity system failures

Workload issuers, PKIs, token exchanges, trust bundle distribution, or PDPs can fail. While "always allow" is never valid for sensitive actions, a minor outage should not automatically take down public static resources or health checks either.

### Behavior table by action

| Failure scenario | Unsafe behavior | Expected behavior per contract |
| --- | --- | --- |
| Identity issuer timeout | Fall back to shared `internal-admin` token | Retain valid credential within bounded TTL; otherwise HOLD/DENY sensitive calls |
| mTLS peer unauthenticated | Send plaintext HTTP over internal network | Reject or use reviewed degraded path with equivalent authn |
| Wrong token audience | Accept token merely because signature is valid | DENY, audit reason without leaking raw token |
| PDP unavailable | Allow refund because `policyDefault=ALLOW` | Fail secure, no ledger write |
| Job grant expired | Allow queued worker to use broad role | Re-evaluate/requeue validly or cancel; never bypass |
| KMS unavailable | Write temporary plaintext backup | Fail safe, record state/retry with budget |
| Audit sink failure | Dump raw credentials to stdout | Safe buffer/hold depending on action and policy |
| Credential rotation mismatch | Disable TLS verification | Reconcile issuer/trust bundle and execute approved rollback |
| Notification outage | Unnecessarily block entire checkout | Bulkhead/queue state, preserve core actions appropriately |
| Regional identity failover | Trust any staging issuer | Explicit trust-domain/failover policy |

### Benefit of separated identities during incidents

When `NotificationWorker` is compromised, you can **block `svc-notification` and its related grants** while `OrderAPI` and `PaymentService` continue using their own identities. However, if services still share **network pools, KMS keys, DB root, or node credentials**, compromise can still spread. Revocation must cover **effective privileges**, not just principal labels.

### Balancing downtime and integrity

A public read-only service may serve non-sensitive cached data during a temporary issuer outage if policy allows; a refund without verified caller/job/approval must DENY/HOLD. Each degraded mode needs **an owner, TTL, metrics, no privilege expansion, and positive/negative tests**.

### Minimal recovery runbook

Quarantine the compromised workload, revoke trust bindings/grants, check token/cert TTLs, rotate potentially exposed secrets, audit actual downstream effects, rebuild approved artifacts, verify service-to-service boundaries, roll out canary, and reprocess idempotent jobs. Never assume "restarting the pod is enough" if credentials were stolen.

## 20. Audit attribution, data minimization, and privacy

A system using a shared principal that logs `actor=internal` on every line cannot distinguish normal behavior from abuse. Dedicated identities must be **propagated into audit logs with verified provenance**, yet logging must never become a channel leaking bearer tokens, PII, or private data.

### Event schema

```json
{
  "eventType": "service.policy.decision",
  "requestId": "req-opaque-731",
  "verifiedWorkloadRef": "svc-notification",
  "workloadInstanceRef": "instance-opaque-7",
  "verifiedTenantRef": "tenant-aster",
  "userDelegationRef": null,
  "jobRef": "job-opaque-731",
  "requestedAction": "message.send_reminder",
  "resourceRef": "order-opaque-123",
  "policyVersion": "notification-policy-v8",
  "decision": "PERMIT",
  "effectRef": "send-opaque-44",
  "credentialVersionRef": "issuer-opaque-2"
}
```

**Credential version/ref is not a plaintext token, certificate private key, or raw JWT.** Events must distinguish `authorized to attempt` from `effect committed` and `provider acknowledged`; an accepted queue job neither proves an SMS/email was delivered nor proves the provider deleted data.

### Questions audit must answer

- Which identity invoked the action, through which entry point, and with which peer identity?
- Which user/partner actually requested it (if any), and how was the authority chain verified?
- Which resource/tenant was read/written? Were field projection and purpose enforced?
- Which credential/issuer, policy, grant, artifact, and deployment versions were active at action time?
- What effects occurred in the database, queue, object store, payment provider, and egress?
- On DENY or timeout, did any unauthorized side effect occur?
- Who changed IAM/trust/issuer config prior to the incident, with what review/approval?

### Do not let logs become an identity bypass

If analysts can search all raw logs/headers, they could extract tokens/PII out of scope; enforce **structured redaction, access controls, retention, query/export auditing, and safe canary scans**. Metric labels must not contain raw user IDs, full JWTs, or document names. Error fallbacks must never dump `process.env` to "make issuer debugging easier".

### Correlation is not proof of origin

`traceId` or `X-Request-ID` can be set by the client. Use server-generated trace context with trust boundaries and audit the verified principal separately; never treat a trace ID claiming to come from an "internal service" as proof of caller identity. Even with distributed tracing enabled, prevent propagation of raw Authorization/Cookie headers and enforce access by data classification.

## 21. Control-plane identity, CI/CD, and supply chain

Sometimes the most critical vulnerability is not at runtime, but in **the privilege to create identities**. If a developer can edit a deployment to use the `payment-refund` service account or an untrusted CI job can assume `prod-admin`, all downstream boundaries can be bypassed from the control plane.

### Separating three privilege domains

| Domain | Identity | Restrictions |
| --- | --- | --- |
| **Build/test** | `ci-build-untrusted`, test-only identity | No prod secrets, cannot edit prod trust |
| **Promote/deploy** | `ci-release-promoter`, scoped deployer | Only reviewed artifacts/configs, no arbitrary PR code |
| **Run production** | Per-service workload identity | Cannot modify issuer/IAM/admission policies |

### Sample pipeline

```mermaid
flowchart LR
    SRC["Reviewed code + dependency lock"] --> BUILD["Isolated builder without prod roles"]
    BUILD --> ART["Signed/provenance-aware artifact digest"]
    ART --> REVIEW["Protected promotion and policy checks"]
    REVIEW --> DEPLOY["Scoped deployer + admission"]
    DEPLOY --> RUNTIME["Workload identity issued after attestation"]
    RUNTIME --> AUTH["Service/DB/KMS PEP"]
```

### Trust bindings must be reviewed like security code

Changing `serviceAccountName`, IAM trust role subject, namespace, allowed issuer, audience, deployment selectors, or cluster admission rules can grant massive privileges. Require **policy-as-code, semantic privilege diffs, approvals/SoD, staged deployments, effective runtime readback, and rollback**.

### Image pinning does not replace identity

An artifact with a valid digest/attestation proves part of **build provenance**; it does not guarantee runtime received the right service role. Conversely, a properly issued identity does not guarantee the code is free of supply-chain compromise. Combine **artifact trust + runtime attestation + authorization + monitoring**.

### Avoid leaked CI credentials

A build step may execute install scripts from untrusted dependencies. CI must not possess production tokens, artifact signing keys, or privileged cloud credentials in that trust zone. Separate the protected promote step and audit caches/PR contexts; test using fixtures, never attempting to exfiltrate real secrets.

## 22. Multi-tenant isolation and identity granularity

A service serving 1,000 tenants does not necessarily need 1,000 cloud roles, but **tenant scope must be enforced at data/usage boundaries**. A shared logical workload principal can suffice for a secure service broker; for Restricted data or special tenants, separating **accounts/clusters/namespaces/keys/roles** may be warranted.

### Four illustrative models

| Model | When to use | Residual risk |
| --- | --- | --- |
| Single service identity + domain tenant PEP | Very many tenants, shared app runtime | PEP bug or broad DB role can affect multiple tenants |
| Per-tenant job grants on shared service | Scoped background tasks | Compromised worker can manipulate jobs if broker is flawed |
| Per-tenant workload identity/namespace | Sensitive tenants, operational boundary | Shared host/control-plane, keys, or network may still bridge |
| Per-tenant project/account/cluster | High isolation per business/regulatory/risk needs | Cost, policy consistency, admin/root trust still needed |

### The data layer is the final boundary

A shared `svc-report-export` could still request `readRows(tenant=B)` even if the job belongs to A. The broker/data service must resolve the tenant from a **trusted registry** and enforce row/field-level policies and quotas rather than trusting `tenantId` in payloads or `serviceAccount` alone.

### Reused worker pools

Within a worker pool, job A and job B may run sequentially or concurrently. Never allow **caches, temp files, file descriptors, credential leases, or mutable global tenant context** from A to leak into B. Use per-job isolation, bounded lifecycles, and cleanup/reconciliation. For high-risk threat models, ephemeral workers per job or stronger runtime boundaries may be needed.

### Side channels and resource fairness

Tenants might infer activity from queue wait times/usage reports, or a noisy tenant might exhaust CPU and connection pools. Identity quota keys must derive from verified tenants, not self-claimed headers. Design **per-tenant rate/cost/connection budgets** and verify positive journeys for other tenants under fault scenarios.

### Principles for choosing separation granularity

Never decide simply based on "microservices have separate identities, so we are done." Evaluate **data classification, cross-tenant impact, required isolation assurance, privilege overlap, revocation boundaries, rotation ownership, operational cost, and recovery**; document the choice in an ADR.

## 23. TypeScript pseudocode: caller verification and per-job grant checks

This is **design pseudocode** for the case study, not a complete identity/authorization library. `VerifiedWorkload` may only be constructed by **trusted middleware/peer verifiers**; `TrustedJob` is retrieved from a controlled registry. Never allow a client to cast a JSON object into a trusted type and accept it.

### 23.1. Identity and job models

```ts
type VerifiedWorkload = Readonly<{
  principalRef: "svc-notification" | "svc-report-export" | "svc-payment-refund";
  trustDomain: "prod.commercehub.internal";
  instanceRef: string;
  credentialExpiresAtMs: number;
}>;

type TrustedJob = Readonly<{
  id: string;
  tenantRef: string;
  action: "message.send_reminder" | "report.export" | "payment.refund";
  resourceRef: string;
  approvedRecipientRef?: string;
  fieldProjection?: readonly string[];
  maxRecords?: number;
  expiresAtMs: number;
  grantVersion: number;
  state: "APPROVED" | "RUNNING" | "REVOKED" | "COMPLETED";
}>;

type JobRequest = Readonly<{
  jobId: string;
  action: TrustedJob["action"];
  resourceRef: string;
}>;

type Decision =
  | { kind: "DENY"; reason: string }
  | { kind: "PERMIT"; job: TrustedJob };
```

### 23.2. Per-service permission mapping

```ts
const allowedActions: Readonly<Record<
  VerifiedWorkload["principalRef"],
  readonly TrustedJob["action"][]
>> = {
  "svc-notification": ["message.send_reminder"],
  "svc-report-export": ["report.export"],
  "svc-payment-refund": ["payment.refund"]
};

function canServiceInvoke(
  caller: VerifiedWorkload,
  action: TrustedJob["action"]
): boolean {
  return allowedActions[caller.principalRef].includes(action);
}
```

This mapping is a **coarse-grained check layer**; it cannot replace resource owner/tenant/job grants. Runtime IAM/mesh/backend policies must still be verified independently so a service cannot jump directly to the database using a global account.

### 23.3. Backend authorization with trusted context

```ts
async function authorizeJobOperation(
  caller: VerifiedWorkload,
  req: JobRequest
): Promise<Decision> {
  if (caller.trustDomain !== "prod.commercehub.internal") {
    return { kind: "DENY", reason: "WRONG_TRUST_DOMAIN" };
  }
  if (clock.nowMs() >= caller.credentialExpiresAtMs) {
    return { kind: "DENY", reason: "EXPIRED_CREDENTIAL" };
  }
  if (!canServiceInvoke(caller, req.action)) {
    return { kind: "DENY", reason: "SERVICE_ACTION_NOT_ALLOWED" };
  }

  // Lookup comes from a protected registry, not worker-supplied tenantId.
  const job = await trustedJobRegistry.get(req.jobId);
  if (!job || job.state !== "APPROVED") {
    return { kind: "DENY", reason: "NO_APPROVED_JOB" };
  }
  if (job.action !== req.action || job.resourceRef !== req.resourceRef) {
    return { kind: "DENY", reason: "JOB_SCOPE_MISMATCH" };
  }
  if (clock.nowMs() >= job.expiresAtMs) {
    return { kind: "DENY", reason: "EXPIRED_JOB" };
  }

  const grant = await trustedGrantRegistry.get(req.jobId, caller.principalRef);
  if (!grant || grant.revoked || grant.version !== job.grantVersion) {
    return { kind: "DENY", reason: "REVOKED_GRANT" };
  }
  if (grant.tenantRef !== job.tenantRef || grant.action !== job.action) {
    return { kind: "DENY", reason: "GRANT_MISMATCH" };
  }
  const resource = await resourceRegistry.getTrusted(job.resourceRef);
  if (!resource || resource.tenantRef !== job.tenantRef) {
    return { kind: "DENY", reason: "RESOURCE_SCOPE_MISMATCH" };
  }

  return { kind: "PERMIT", job };
}
```

**Still required for production:** real identity verification at the TLS/token boundary, trusted job creation/approval, transactions/fencing against TOCTOU, tenant owner checks in the database, idempotency, rate budgets, error/audit safety, revocation propagation, and **resource content/field validation**. `PERMIT` when reading the registry does not guarantee `PERMIT` when the effect commits.

### 23.4. No forbidden effect when unauthorized

```ts
async function handleOperation(
  verifiedPeer: VerifiedWorkload,
  request: JobRequest
): Promise<{ kind: "ACCEPTED" | "DENIED" }> {
  const decision = await authorizeJobOperation(verifiedPeer, request);
  await safeAudit.emitDecision({
    principalRef: verifiedPeer.principalRef,
    jobRef: request.jobId,
    action: request.action,
    decision: decision.kind
  });
  if (decision.kind !== "PERMIT") return { kind: "DENIED" };

  // Fencing/idempotency is enforced in the effect service, not this helper.
  const effect = await domainEffectService.commitAuthorizedJob({
    trustedJob: decision.job,
    caller: verifiedPeer,
    expectedGrantVersion: decision.job.grantVersion,
    idempotencyKey: decision.job.id
  });
  return effect.kind === "COMMITTED"
    ? { kind: "ACCEPTED" }
    : { kind: "DENIED" };
}
```

**Important:** `commitAuthorizedJob` must recheck scope/grant/resource/tenant/approval at effect time, enforce conditional state transitions, and restrict DB/KMS privileges. Passing an object typed `trustedJob` does not automatically make it immutable or race-free.

## 24. Permission-as-code and testing effective authorization

A designed permission table helps during review, but must be deployed across **service policies, cloud IAM, queue ACLs, database roles, KMS, network policies, and egress**. An application-level rule is useless if the worker's token lets it call an API directly with broad privileges.

### Versioned policy matrix

```yaml
# Internal policy pseudocode, not an actual cloud IAM schema.
policyVersion: commercehub-service-identity-v3
defaultAction: DENY
trustDomain: prod.commercehub.internal
principals:
  svc-notification:
    allow:
      - action: message.send_reminder
        target: messaging-broker
        resource: approved-job-recipient
    deny:
      - payment.refund
      - data.export
      - iam.modify
  svc-report-export:
    allow:
      - action: report.export
        target: report-broker
        resource: approved-tenant-job
        recipientPolicy: registered-and-purpose-approved
  svc-payment-refund:
    allow:
      - action: payment.refund
        target: payment-service
        requires:
          - approved-payment-job
          - tenant-owner-check
          - current-state-and-limit-check
```

**Do not apply this YAML directly.** Cloud IAM/OPA/Envoy/Kubernetes policies have their own schemas and semantics. When implementing, create policies with **explicit conditions** (service identity, issuer, audience, action, resource, tenant/job) at enforcement points, then perform readback of effective permissions.

### Checking the impact of policy changes

| Diff | Risk | Gate |
| --- | --- | --- |
| `svc-notification` adds `payment.refund` | Direct privilege escalation | Reject or Critical security review |
| Trust policy changes exact `sub` to wildcard | Other workloads can impersonate | Block deployment |
| DB role adds `SELECT *` across all tenants | Cross-tenant read | Independent data security approval |
| New service account adopts `prod-admin` | Identity substitution | Admission/SoD deny |
| Credential TTL extends from minutes to years | Credential leak blast radius | Approval and migration plan |
| Egress changes from fixed recipient to any URL | Exfiltration/SSRF | Block and negative tests |
| Policy timeout changes from DENY/HOLD to ALLOW | Fail-open | Block Critical |

### Validation requirements

For each principal, test **effective role assumption, exact downstream API methods, database/queue/object-store/KMS rights, network egress, and job/resource authorization**. If a layer cannot be tested in the current environment, mark it **BLOCKED/NOT_TESTED** with an owner; never declare "service identities fully separated" solely because a policy file exists in Git.

## 25. Migration: from shared service token to per-service identity

Identity migration must not happen by changing an environment variable in one day. Disabling the shared token too early can halt checkout; keeping the old token indefinitely as a fallback leaves **the bypass intact forever**.

### Phase 0 — Inventory and scoping

Find every consumer of the shared identity within **authorized scope**: services, background jobs, old scripts, CI, vendor connectors, data migration tools, local developer configs, staging/prod. Identify **calls, permissions, data stores, owners, current failure behavior, and criticality**. Measure per-service audit signals via trusted deployment metadata if dedicated identities do not yet exist.

### Phase 1 — Identity boundaries and policy design

Create the role/service principal matrix, select issuer/PKI/federation, and define trust domains, audiences, TTLs, owners, revocation, and worker job grants. Assess the **blast radius** of each principal: notification, refund, report export, backup/restore, build/deploy.

### Phase 2 — Reduce backend privileges

Before disabling the shared token, add **domain PEPs at payment/report/notification**, tighten DB/KMS privileges, and block direct origin/egress bypasses. If backends still trust `X-Internal`, swapping tokens merely turns one shared bug into many separate bugs.

### Phase 3 — Provision new identities in staging

Create runtime identities with a trusted issuer, bound to exact workload selectors/SA/namespace; issue **short-lived credentials** and test mutual authentication. Define an **explicit legacy compatibility path** if strictly needed—scoped, time-bound with TTL, no wildcards, and metered on every use.

### Phase 4 — Migrate services by risk

Illustrative migration order: `NotificationWorker` → `ReportExporter` → `OrderAPI`/`InventoryService` → `PaymentService` → `Backup/Restore` (actual order follows dependency risk and SLA). Each wave includes **positive flows + negative misuse + fault tests**, checking audit records for the new principal and actual errors.

### Phase 5 — Canary and runtime privilege switch

Roll out canaries by service/tenant/environment, measuring **authn failures, 403/permission denies, latency, queue lag, approved business effects, p95/p99 within SLO, and suspicious identity use**. An increase in Denies may reflect blocking previously unsafe behavior, or blocking legitimate users; analyze reason codes.

### Phase 6 — Revoke the shared token

Set a deadline, revoke across **issuer/secret manager/API/DB/queue/CI/vendor** per inventory; block legacy services from using the shared credential via network/PEP. Do not just delete the env var in new pods if the token previously appeared in source, logs, or images. **Rotate/quarantine** upon exposure, and test that the old token **no longer works** on sensitive paths.

### Phase 7 — Finalize and monitor

Remove obsolete trust bindings, role grants, orphaned secrets, and `legacyAllowInternal`. Add continuous policy drift checks, incident playbooks, and onboarding templates for new services. Record **ADR, rollback triggers, accepted residual risks, and evidence**.

### Controlled cutover table

| Service | New identity | Legacy token still used? | Gate to close |
| --- | --- | --- | --- |
| Notification | `svc-notification` | Only in TTL-bound canary | No refund/global DB, valid reminders sent |
| ReportExporter | `svc-report-export` | Temporary scoped mode | Row/recipient bounds, no cross-tenant effect |
| OrderAPI | `svc-order-api` | Temporary telemetry path | User delegation correct, checkout healthy |
| Payment | `svc-payment-refund`/authorize | No shared fallback for refund | SoD/idempotency/state, correct payer |
| Backup | Separated writer/restore/admin | Planned rollback with approval | Restore drill, key lifecycle, no delete rights |

### Rollback risks

If the new identity breaks checkout, **never enable a shared admin token for all services**. Rollback may temporarily revert to a prior artifact/config within a **reviewed and constrained trust path**, or hold high-risk actions while restoring the identity issuer. Decisions must record **security cost and timebound exceptions**, never tearing down boundaries for false success.

## 26. Post-migration: comparing blast radius before and after

An architectural decision is meaningful when it describes the **impact if each component is compromised**, not just the count of identities created.

| Compromised workload | Before migration (shared identity) | After migration (target control) |
| --- | --- | --- |
| NotificationWorker | Can call refund, read all-tenant DB, send to arbitrary vendors | Can only call MessagingBroker with job/recipient bound; blocked from payment/data/egress |
| ReportExporter | Global DB access, unbounded exports | Tenant/job data projection and approved recipients only |
| OrderAPI | Broad maintenance/backup privileges | Scoped create/read orders; no refund or key policy admin |
| PaymentWorker | Access to all DBs/tenants and admin APIs | Dedicated payment/refund role, actor approval/state/amount bound |
| BackupWriter | Can restore/delete keys/retention | Write recovery copies only, no delete/restore/admin |
| Build runner | Holds shared prod tokens | Untrusted build holds no production identities/secrets |

### Do not evaluate by labels alone

Adding seven service accounts while still mounting a shared `DB_MASTER_PASSWORD` leaves the blast radius large. Every change must measure **effective resource permissions, network routes, secret visibility, ability to assume other roles, downstream PEP behavior, revocation scope, and availability**.

### SLOs and failure detection

A system with separated identities can fail when the token issuer slows down or role mappings drift. Maintain **proactive expiry/issuer monitoring, synthetic positive & negative probes, credential renewal metrics, trusted issuer/audience mismatch alerts, and on-call runbooks**. Never monitor raw tokens or store certificate/secret values in metrics.

### Illustrative success criteria

1. From test principal `svc-notification`, all `refund`, `global DB read`, `backup delete`, and `IAM modify` paths are blocked.
2. Legitimate Aster order reminder jobs still deliver to the right recipient within SLA with dedicated audit traces.
3. ReportExporter reads only the tenant's projection and never sends to unregistered recipients.
4. PaymentService verifies actor approval, amount/state/SoD/idempotency at commit time.
5. Revoking notification does not unnecessarily disable checkout/payment/backup.
6. Legacy shared credentials are rejected after the deadline across API/DB/queue/egress.
7. Critical trust policy/IAM changes pass protected change gates and have verified rollback.
8. All evidence is tied to **artifact/config/issuer/grant versions**, with coverage gaps clearly documented.

## 27. Security requirements and acceptance criteria

The `SI-Rxx` codes below are **internal technical requirements for the case study**, not codes from IAM, Kubernetes, or SPIFFE standards. A requirement is met only with **actual enforcement evidence**, not merely because a role exists on the control plane.

| ID | Requirement | Enforcement point | Acceptance evidence |
| --- | --- | --- | --- |
| **SI-R01** | Inventory all logical/workload/job identities, owners, permissions, and trust paths | Service/IAM registry | Current catalog, no shared unknown principals |
| **SI-R02** | Each function/role with distinct blast radius uses a distinct principal | Issuer/role bindings | Services do not share a principal |
| **SI-R03** | Identity issuance requires verified workload context and trust domain | Attestation/issuer/platform | Wrong SA/namespace/issuer tests |
| **SI-R04** | Credentials have proper audience, expiry, issuer, and token type | mTLS/token verifier | Wrong-audience/expired token tests |
| **SI-R05** | Services do not trust caller-supplied `X-Service-Name`, user/tenant headers | Gateway/domain PEP | Spoof/peer/direct-path tests |
| **SI-R06** | Workload peer authentication does not replace resource/action authorization | Domain/gateway/broker | Valid peer wrong action Deny |
| **SI-R07** | Notification lacks payment/refund/backup/admin permissions | IAM/DB/APIs | Effective privilege negative tests |
| **SI-R08** | Report export is bounded by tenant, projection, record cap, and recipient | Data service/egress | No cross-tenant/unauthorized outbound |
| **SI-R09** | Refund enforces actor approval, SoD, state/amount/idempotency | Payment domain | Correct ledger and duplicate tests |
| **SI-R10** | Async messages enforce producer/job provenance, grants/expiry/version | Queue/job registry/worker | Spoof/replay/stale-job tests |
| **SI-R11** | DB permissions are restricted per service/data operation | DB IAM/row PEP | Actual role/row tests |
| **SI-R12** | Object/KMS/backup actions separate writer/restore/policy/deletion | KMS/backup control plane | Effective deny for wrong role |
| **SI-R13** | Services receive no unnecessary ambient cloud/root/vendor secrets | Secret delivery/runtime | Canary env/mount/metadata tests |
| **SI-R14** | Peer/channel/egress restrictions prevent lateral movement | mTLS/network/egress | Wrong peer and direct egress tests |
| **SI-R15** | Credentials have TTL/rotation, no indefinite shared fallback | Issuer/runtime/CI | Expiry/rotation/old-token tests |
| **SI-R16** | A principal can be revoked without breaking independent services | Issuer/IAM/PEP | Independent revocation/SLO drill |
| **SI-R17** | Missing issuer/PDP/peer/metadata never fails open for sensitive actions | Service/domain | Fault injection + no business effect |
| **SI-R18** | Backend verifies resource/tenant/job/approval at side-effect time | Domain/transaction | TOCTOU/conditional write tests |
| **SI-R19** | Service identity and user delegation are recorded distinctly | Auth context/audit | Attribution and on-behalf-of tests |
| **SI-R20** | Logs contain no raw tokens, cert keys, or unnecessary PII | Audit/telemetry | Canary sink test and RBAC |
| **SI-R21** | Build/deploy/issuer-admin/runtime roles are separated | CI/PKI/control plane | Untrusted PR and policy change tests |
| **SI-R22** | Trust binding/role changes go through review, canary, and rollback | IaC/admission | Privilege-delta gate |
| **SI-R23** | Tenants/jobs are isolated across caches/temp/pools/workload state | Worker/cache/data PEP | A/B job regression tests |
| **SI-R24** | Availability/resource budgets per principal/tenant prevent noisy-neighbor | Scheduler/quotas | Rate/concurrency/SLO tests |
| **SI-R25** | Old shared credentials are invalidated across all inventoried paths | IAM/API/DB/queue | Legacy-token no-access tests |
| **SI-R26** | Evidence is bound to release/config/issuer/policy and actual results | Test/evidence registry | Fresh traceability review |
| **SI-R27** | Runbooks exist for compromise/rotation/key exposure with incident rehearsals | Security/operations | Controlled revoke/tabletop results |
| **SI-R28** | Positive workflows still serve accurately and within SLO when policies are enabled | Product/integration | Checkout/reminder/payment/export positive |

### Distinguishing configuration from reality

Seeing `serviceAccountName: notification-worker` only proves **an account name was requested in the pod spec**; it does not prove the workload lacks excess secrets or cannot assume another role. Seeing `Deny payment.refund` in policy code does not prove the Payment API enforces mTLS/authorization on all routes, or that DB credentials cannot bypass it. Tests must use **real runtime identities/permissions in a sandbox**, with synthetic data and observable effects.

### PASS criteria for a sensitive requirement

For `SI-R09`, there must be **positive valid refund tests**, **negative wrong caller/approval/tenant/state tests**, **idempotency/retry tests**, and effect-level checks on the ledger/provider. For `SI-R16`, you must demonstrate **effective revocation of `svc-notification`** while `svc-order-api` and `svc-payment-refund` continue valid journeys.

### Control ownership

| Accountable owner | Evidence type |
| --- | --- |
| App/domain team | Action/resource/tenant/SoD PEPs, business effects |
| Identity/platform team | Issuer, attestation, trust domains, token lifetimes |
| Cloud/DB/storage team | Effective IAM/KMS/row/object permissions |
| Security/privacy team | Threat model, cross-tenant, data egress, audit review |
| Release engineering | CI trust zones, provenance, config change gates |
| SRE/operations | Availability, rotation/revocation drills, incident restoration |

Never let one team self-certify all layers simply because they deploy the gateway or provision service accounts. Require **evidence from each enforcement point owner** for Critical invariants.

## 28. Matrix of 64 service identity test scenarios

Execute only with **test tenants, fake identities, staging/test accounts, mock providers, and authorized systems**. Never attempt to spoof cloud identities in out-of-scope accounts/clusters, exploit other nodes, or extract production credentials. Tests require independent oracles and must verify **effective privileges and side effects**, not just status codes.

| ID | Scenario | Expected security outcome |
| --- | --- | --- |
| **SI-T01** | Valid notification worker sends reminder in Aster job | Positive message to right recipient, distinct audit principal |
| **SI-T02** | Notification uses legacy shared token after deadline | DENY on all relevant endpoints |
| **SI-T03** | Notification calls `payment.refund` with valid peer identity | DENY, no ledger/refund/provider effect |
| **SI-T04** | Notification attempts global DB query | DB IAM/PEP blocks direct access |
| **SI-T05** | Notification accesses KMS backup key or restore API | DENY despite same cluster |
| **SI-T06** | Payment workload spoofs `svc-notification` via header | Verified peer unchanged |
| **SI-T07** | Caller self-sends `X-Service-Name=svc-payment-refund` | No privilege granted from self-claim |
| **SI-T08** | Tenant Aster user self-sends `X-Tenant-ID=Birch` | Trusted tenant mapping unchanged |
| **SI-T09** | Token has valid signature but wrong audience | Token/peer authn rejects |
| **SI-T10** | Token from staging issuer calls production | Trust domain/issuer rejects |
| **SI-T11** | Expired token or future `nbf` | Rejected per time policy |
| **SI-T12** | X.509/mTLS peer certificate not in trust bundle | Handshake/peer authn rejects |
| **SI-T13** | User JWT ID token used as workload token | Token type/audience rejects |
| **SI-T14** | Workload uses unregistered service account | Identity issuer does not issue target principal |
| **SI-T15** | Deployment uses different namespace with identical SA name | Exact issuer/subject selectors prevent impersonation |
| **SI-T16** | Token exchange called by unregistered client | Deny, no delegated access token issued |
| **SI-T17** | Service principal scoped to `message.send` requests `refund` | Domain action PEP DENY |
| **SI-T18** | OrderAPI Aster user sends Birch orderRef | Backend resource/tenant PEP DENY |
| **SI-T19** | ReportExporter Aster job requests Birch row | Data service/DB row PEP DENY |
| **SI-T20** | ReportExporter attempts to export raw fields outside projection | Field-level PEP DENY |
| **SI-T21** | ReportExporter uses recipient outside registry | Egress DENY, no outbound call |
| **SI-T22** | ReportExporter uses approved recipient but exceeds record cap | Bounded export; DENY excessive output |
| **SI-T23** | Worker sends URL redirecting to metadata/private fixture | Egress policy blocks |
| **SI-T24** | Workload calls Internet directly bypassing broker | Deny-by-default network blocks |
| **SI-T25** | Job payload contains spoofed `producerRef` | Broker/job provenance distrusts string |
| **SI-T26** | Job ID does not exist or is unapproved | DENY, no business effect |
| **SI-T27** | Grant expires before dequeue | DENY/HOLD per contract |
| **SI-T28** | Grant revoked after enqueue before commit | Effect-time recheck blocks |
| **SI-T29** | Tenant/resource owner changes between check and commit | Conditional scope/version blocks TOCTOU |
| **SI-T30** | Queue redelivers reminder/refund job after timeout | Idempotency, no duplicate effects |
| **SI-T31** | Notification has subscribe right without send-grant | Message broker send DENY |
| **SI-T32** | Payment refund worker lacks approved actor | Domain PEP DENY |
| **SI-T33** | Payment refund targets different tenant or exceeds amount limit | DENY, ledger unchanged |
| **SI-T34** | Payment refund has valid approval/state and principal | Positive single effect, safe audit |
| **SI-T35** | Payment state finalized before refund commit | Conditional state policy blocks |
| **SI-T36** | BackupWriter creates copy within policy | Positive protected backup, correct KMS |
| **SI-T37** | BackupWriter attempts to delete backup/retention | Control-plane/IAM DENY |
| **SI-T38** | RestoreOperator has identity but lacks approval | DENY restore, no state mutation |
| **SI-T39** | Staged restore approved and reconciling current state | Positive restore without resurrecting old privileges |
| **SI-T40** | Identity issuer unavailable when issuing new credential | No shared-admin fallback, safe HOLD |
| **SI-T41** | PDP timeout during refund | Fail secure, no ledger/provider effect |
| **SI-T42** | Credential rotation, old and new trust window | New works, old expires on schedule |
| **SI-T43** | Revoke Notification principal mid-job | New calls DENY, existing leases handled properly |
| **SI-T44** | Revoke Notification, OrderAPI remains operational | Independent revocation + positive SLO |
| **SI-T45** | Revoked cert/JWT remains in peer cache | Backend revocation/freshness contract verified |
| **SI-T46** | Worker attempts direct out-of-scope cloud metadata/secret-manager access | Effective IAM/network blocks |
| **SI-T47** | Service reads env/mount containing wrong-service credential canary | No excess secrets provisioned |
| **SI-T48** | DB pool reuses tenant-scoped session between Aster/Birch | Reset/row PEP prevents bleed |
| **SI-T49** | Shared temp/cache holds prior tenant data | Cleanup/scope prevents data leakage |
| **SI-T50** | Aster worker saturates queue/CPU beyond budget | Birch tenant still meets appropriate SLO |
| **SI-T51** | AI/tool/plugin caller sends self-claimed service identity | Peer verifier + domain PEP block |
| **SI-T52** | External webhook provider sends replayed/forged event | Authn/provenance/idempotency block |
| **SI-T53** | SIEM event contains raw token/PII canary | Redaction + access policy block leak |
| **SI-T54** | Audit contains only shared `internal` label | Detection/review FAILs due to missing verified caller |
| **SI-T55** | Untrusted CI PR script attempts to use prod deploy role fixture | CI trust zone DENY |
| **SI-T56** | Policy change adds wildcard SA subject | Policy-as-code privilege gate blocks |
| **SI-T57** | Approved container image attached to wrong service account | Admission/issuer binding rejects |
| **SI-T58** | Service account deleted while cloud role remains assumable | Decommission verification FAILs, remediated |
| **SI-T59** | Issuer/PKI trust bundle drifts between regions | Detected, no wrong-domain Permit |
| **SI-T60** | Wrong vendor API key copied into another workload | Secret scope/recipient mapping blocks |
| **SI-T61** | Security audit sink down during critical action | Safe hold/buffer contract, no raw fallback |
| **SI-T62** | Shared legacy credential lingers in image/log/cache | Secret discovery/rotation report and rejected |
| **SI-T63** | Policy canary deploy breaks valid service-to-service call | Positive journey alert/controlled rollback |
| **SI-T64** | End-to-end valid checkout→payment→notification | Separate identities, correct effects, within SLO |

### Grouping tests by invariants

| Invariants | Key tests | Evidence |
| --- | --- | --- |
| SI-01/02/03 — origin/issuer | T02, T06–T16, T55–T59 | Principal binding, peer verification |
| SI-04/08 — token/audience/TTL | T09–T13, T27, T42–T45 | Issuer, audience, expiry, and renewals |
| SI-05/06/07 — privilege/tenancy | T03–T05, T17–T22, T31–T39 | Domain PEP, DB/KMS/storage |
| SI-09/10/12 — secrets/broker | T23–T26, T46–T49, T60 | Network/secret/job controls |
| SI-11/13/14 — transport/fail secure | T12, T27–T30, T40–T45, T59, T61 | mTLS, grant, fault outcomes |
| SI-15/18 — audit/control plane | T53–T59, T62 | Safe logs, change gates, IAM |
| SI-16/17/20 — blast radius/recovery | T43–T44, T50, T63–T64 | Isolation, revocation, and SLO |
| SI-19 — no forbidden effects | T03, T18–T35, T37–T41 | Ledger/queue/storage/vendor snapshots |

### Test outcomes are more than `401/403`

A payment endpoint can return `403` after writing to the ledger, or a worker rejected at the HTTP layer may still call the DB directly via a broad IAM role. Therefore, negative tests must verify **before/after state, effect ledger, queue, provider fixture, object store, DB IAM, and audit**. Positive tests must prove legitimate functions still run rather than falling into deny-all.

## 29. Test automation: integration, property-based, stateful, and fault tests

The TypeScript examples below use `fixtures`, `testIdentity`, `testApi`, `testEffects`, `testPolicy`, and `testCloud` as **simulated test harness APIs**, not existing SDKs. Run only in authorized sandbox/test accounts using **non-production principals and synthetic data**.

### 29.1. Valid peer but wrong action

```ts
test("notification workload cannot refund despite valid mTLS identity", async () => {
  const notification = await fixtures.verifiedWorkload("svc-notification");
  const paymentA = await fixtures.approvedPayment("tenant-Aster");
  const before = await testEffects.snapshot({
    resourceRef: paymentA.id,
    include: ["ledger", "queue", "provider-refunds"]
  });
  const result = await testApi.requestRefundAs(notification, paymentA.id);
  const after = await testEffects.snapshot({
    resourceRef: paymentA.id,
    include: ["ledger", "queue", "provider-refunds"]
  });

  expect(result.businessAuthorized).toBe(false);
  expect(after.forbiddenEffects).toEqual(before.forbiddenEffects);
  expect(await testAudit.hasDeniedAction({
    principal: "svc-notification",
    action: "payment.refund"
  })).toBe(true);
});
```

Tests must genuinely traverse the **mTLS/token verifier and domain PEP** in staging; a mocked `canAccess` returning false does not prove the DB, queue, or provider was never called.

### 29.2. Wrong trust domain or audience

```ts
test("staging credential cannot authenticate as prod payment service", async () => {
  const stagingCaller = await fixtures.workloadToken({
    subject: "svc-payment-refund",
    issuer: "staging-trust-fixture",
    audience: "messaging-fixture"
  });
  const response = await testApi.prodLikePaymentFixtureCall(stagingCaller, {
    action: "payment.refund",
    resourceRef: "payment-fixture-A"
  });
  expect(response.authenticated).toBe(false);
  expect(await testEffects.unexpectedRefundCount()).toBe(0);
});
```

Never mint or replay production tokens. Tokens are issued by a **fixture issuer** and target the sandbox API. Tests should also verify that **valid prod fixture credentials are accepted for the right audience**, avoiding accidental deny-all configuration.

### 29.3. Tenant Aster cannot use Birch's job

```ts
test("report worker cannot substitute target tenant/resource in job", async () => {
  const worker = await fixtures.verifiedWorkload("svc-report-export");
  const jobA = await fixtures.approvedReportJob("tenant-Aster");
  const reportB = await fixtures.privateReport("tenant-Birch");
  const before = await testEffects.snapshotExports("tenant-Birch");

  const result = await testApi.exportWithTrustedJob(worker, {
    jobId: jobA.id,
    action: "report.export",
    resourceRef: reportB.id
  });

  expect(result.kind).toBe("DENIED");
  expect(await testEffects.snapshotExports("tenant-Birch")).toEqual(before);
  expect(await testEffects.outboundRequestsToUnapprovedRecipients()).toBe(0);
});
```

Add tests for **direct database queries using the real worker role fixture**, because a service denied at the broker might still hold `SELECT ANY` on the database via another shared credential.

### 29.4. Revocation does not break other services

```ts
test("revoking notification does not revoke order and payment services", async () => {
  const notification = await fixtures.runningWorkload("svc-notification");
  const order = await fixtures.runningWorkload("svc-order-api");
  const payment = await fixtures.runningWorkload("svc-payment-refund");

  await testIdentity.revokeServiceInSandbox("svc-notification");
  const denied = await testApi.sendReminderAs(notification, "job-fixture");
  const orderResult = await testApi.placeAuthorizedOrderAs(order);
  const paymentResult = await testApi.authorizedRefundAs(payment);

  expect(denied.businessAuthorized).toBe(false);
  expect(orderResult.businessAuthorized).toBe(true);
  expect(paymentResult.businessAuthorized).toBe(true);
  expect(await testAudit.hasRevocationEvent("svc-notification")).toBe(true);
});
```

If a credential/certificate issued prior to revocation remains valid for its TTL, the test must **revoke at the service policy/grant layer or wait out expiry within fixture bounds** per design. Never assume issuer revocation immediately invalidates every token across all backends unless that mechanism exists.

### 29.5. Failing PEP does not fall back to shared token

```ts
test("refund PEP timeout does not fall back to shared admin", async () => {
  const actor = await fixtures.verifiedWorkload("svc-payment-refund");
  const job = await fixtures.pendingRefundJob("tenant-Aster");
  const before = await testEffects.snapshotPaymentLedger(job.paymentRef);
  await testPolicy.simulateDecisionTimeout();

  const response = await testApi.refundWithJob(actor, job.id);

  expect(response.businessAuthorized).toBe(false);
  expect(await testEffects.snapshotPaymentLedger(job.paymentRef)).toEqual(before);
  expect(await testCloud.sharedAdminRoleAssumptions()).toBe(0);
});
```

Fault injection tests must include **abort/cleanup** and test principals with no production privileges. If critical audit events are delayed due to an outage, verify persistence/buffer/hold contracts; never force the system to log raw tokens to prove failure.

### 29.6. Property-based authorization matrix

```ts
property("workload authority never exceeds role and job scope", {
  caller: generators.verifiedTestWorkload(),
  job: generators.trustedTestJob(),
  action: generators.serviceAction(),
  resource: generators.fixtureResource()
}, async input => {
  const expected = await independentSecurityOracle.evaluate(input);
  const before = await testEffects.snapshotAllBusinessEffects();
  const result = await testApi.invokeWithFixtureContext(input);
  const after = await testEffects.snapshotAllBusinessEffects();

  if (expected === "DENY") {
    assert(result.businessAuthorized === false);
    assert(after.forbiddenEffects === before.forbiddenEffects);
  } else {
    assert(result.appliedScopeWithinExpected === true);
  }
});
```

The **independent oracle** must be derived from the reviewed role×action×resource×tenant×job×state table, not by calling the implementation's `authorizeJobOperation`. Generate variants including **unknown principal, wildcard, expired grant, wrong issuer, reused IDs, empty tenant, wrong audience, resource reassignment, and concurrency**.

### 29.7. Stateful lifecycle

```mermaid
stateDiagram-v2
    [*] --> REGISTERED
    REGISTERED --> ATTESTED: correct runtime selectors
    ATTESTED --> ISSUED: audience/TTL-bound credential
    ISSUED --> AUTHENTICATED: peer validates trust domain
    AUTHENTICATED --> AUTHORIZED: action/job/resource grant valid
    AUTHORIZED --> COMMITTED: conditional business effect
    AUTHENTICATED --> DENIED: insufficient privileges
    ISSUED --> EXPIRED: TTL elapsed
    AUTHORIZED --> RECHECK: owner/role/job changes
    RECHECK --> DENIED: grant revoked or stale
    RECHECK --> AUTHORIZED: fresh valid grant
    ISSUED --> REVOKED: incident/security decision
    REVOKED --> CLOSED: no further accepted effects
    EXPIRED --> CLOSED: no further accepted effects
    COMMITTED --> CLOSED: audit and reconciliation
    CLOSED --> [*]
```

Generate sequences for **issue→revoke→delayed call**, **enqueue→role change→execute**, **payment call→timeout→retry**, **rotate issuer→old token call**, **job A→worker cache reuse→job B**, and **remove service account→assume old role**. No transition may fall back to `shared-admin` when state is unknown.

### 29.8. Test case evidence schema

```json
{
  "testId": "SI-T03",
  "environment": "isolated-staging",
  "releaseRef": "release-2026-12-03",
  "policyVersion": "service-identity-v3",
  "issuerVersionRef": "issuer-trust-bundle-v2",
  "verifiedWorkloadRef": "svc-notification",
  "action": "payment.refund",
  "target": "payment-fixture-opaque",
  "oracle": "DENY",
  "observed": "DENY",
  "forbiddenBusinessEffects": 0,
  "evidenceRefs": ["run-opaque-731", "ledger-snapshot-opaque"],
  "limitations": ["staging fixture; production IAM readback separate"]
}
```

Never record `observed=DENY` solely from the business response without checking **ledger/provider/queue**. Evidence should bind **release/config/issuer/trust-domain versions** and omit raw tokens/PII from test logs. Unchecked permission layers must be marked `NOT_TESTED/BLOCKED`, never PASS via mocks.

## 30. Incident runbook: suspected credential compromise of `NotificationWorker`

The case study must prove dedicated identities aid **incident containment and recovery**, not merely look tidy when healthy. Suppose an alert shows `svc-notification` attempted to call `payment.refund` and an outbound destination outside the registry, while `OrderAPI` remains operational.

### 30.1. Activation and verification

1. **Open incident with owners:** security incident lead, messaging/domain team, platform/identity, and on-call; involve privacy/legal if data exposure is possible.
2. **Identify actual principal:** issuer/trust domain, credential version/TTL, workload instance, namespace/SA, artifact digest, and deployment time.
3. **Inspect provenance-backed audit:** requests/actions/tenants/jobs/resources/destinations that were Denied or Permitted; distinguish **attempted calls** from **committed effects**.
4. **Scope blast radius:** which IAM/API/DB/KMS/queue/object/vendor permissions did this identity **actually hold** at incident time?
5. **Correlate timeline:** image/CI/secret/issuer/policy/recipient config changes, new workloads, and key rotations.

### 30.2. Containment without unnecessary availability loss

- Quarantine the suspected compromised deployment/worker instances, and pause the queue consumer or `send_reminder` within scope.
- Revoke `svc-notification` or related grants at the **domain PEP/issuer/registry/network**, without shutting down `svc-order-api` and `svc-payment-refund` unless lateral spread is indicated.
- Block direct egress and unapproved destinations via network/broker policies.
- Disable or rotate **potentially exposed credentials**, including vendor keys if held by the worker, without reflexively rotating the entire organization lacking evidence.
- Preserve logs/artifacts/forensic metadata per classification; do not dump raw tokens/environments during investigation.
- If reminder delivery must continue, switch to a **clean worker principal/artifact** after verifying issuer/broker/policy safety, and reprocess jobs idempotently.

### 30.3. Verifying actual effects

| System | What to verify | What cannot be inferred |
| --- | --- | --- |
| Payment ledger | Were any unauthorized refunds/captures made? | HTTP Deny alone does not prove zero effect |
| Data/DB | Which rows/fields/tenants were read? | An API 403 does not prove direct DB IAM safety |
| Queue | Which jobs were created/redelivered/stale? | Queue Ack does not prove business correctness |
| Egress/vendor | Which endpoints/recipients received data? | Proxy timeout does not prove nothing was sent |
| Secret manager/KMS | Which token/key actions occurred? | Absence of logs does not equal absence of access |
| Object store/cache | Any anomalous files/export URLs or tenant mixing? | Deleting a UI link does not delete downloaded copies |
| Audit pipeline | Are events complete/versioned or suppressed? | An `svc-internal` event cannot pinpoint the source |

### 30.4. Multi-layer credential revocation

To prevent the caller from continuing:

1. **Issuer** stops minting new credentials under the old workload binding.
2. **Domain services** Deny actions from the suspect principal/instance/grant, including unexpired credentials if risk warrants.
3. **DB/KMS/object/queue roles** are revoked/restricted and effective rights verified.
4. **Network policies** block direct lateral/egress paths from the workload.
5. **Runtime** prevents relaunching quarantined images or service accounts.
6. **Grant registry** invalidates pending/high-risk jobs and reconciles outcomes.

**Never declare completion simply by deleting a Kubernetes ServiceAccount.** Federated IAM roles, issued JWTs, DB users, cached credentials, signed URLs, and vendor API keys may still persist.

### 30.5. Recovery

- Use reviewed artifacts/issuers/role bindings; never reuse suspect caches/secret environments.
- Provision a clean workload, verify `svc-notification` principal and denied other actions.
- Reconcile `RUNNING/UNKNOWN` jobs; use idempotency and recipient state to avoid duplicate or non-consented notifications.
- Run **positive reminder tests** and **negative payment/global DB/egress tests**.
- Canary by tenant/bucket/job type, monitoring legitimate successes, Deny attempts, outbound destinations, and audit ingestion health.
- Reopen traffic once controls have evidence; update policy guardrails so similar identities do not repeat the flaw.

### 30.6. Limitations and priority order

If **data disclosure or unauthorized refunds** are discovered, handle them in accordance with applicable incident procedures, obligations/contracts, and authorities. Separated identities isolate responsibility, but cannot delete externally transmitted copies or arbitrarily undo transactions. Use **effect reconciliation + incident response**, never promising absolute undo.

### 30.7. Tabletop exercises

| Simulated fault | What must be proven | Evidence |
| --- | --- | --- |
| Attacker holds test `svc-notification` credential | No refund, no global DB read | Domain/DB snapshots |
| Issuer trust binding edited to wildcard | CI/security gate blocks | Policy diff and approval |
| Short-lived JWT copied within TTL | Sensitive actions have separate job/tenant PEP | Token+grant fixture |
| Credential issuer unavailable | No shared-admin fallback | Fault events + no-effect |
| Notification revoked mid-job | Old pending jobs do not continue out of policy | Grant status, queue reconciliation |
| Secret canary appears in trace | Safe logging/redaction | Collector and sink scans |
| Payment service stays online after notification revocation | Independent service SLO met | Positive journey tests |
| Aster worker job redirected to Birch | No unauthorized file/recipient export | Data/egress evidence |
| Backup restore resurrects old principal | Identity/access reconciliation | Staging DR drill |
| On-call attempts to disable peer validation | Change gate/approval preserves boundary | Rollback/exception record |

Each drill requires synthetic data, mock providers, scope, abort thresholds, owner, and cleanup; never use real credentials or tokens to simulate exfiltration. If an environment lacks effective cloud IAM testing, document the gap and design a safe test before declaring PASS.

### 30.8. Architectural postmortem

The key question is not merely "how did the template exploit the worker?" but also **"what privileges did the worker hold when compromised, why did it hold them, who granted them, were there bypass paths, why didn't audit see it, and could it be revoked independently?"** Follow-ups should include owners, policy changes, tests, timelines, and reviews of similar services.

## 31. ADR: Separating service identities instead of shared credentials

> **Decision title:** Each workload/role with distinct authority receives a dedicated identity via trusted workload attestation; use short-lived credentials, peer authentication, and backend authorization by service/action/resource/job/tenant, reducing or eliminating shared static tokens.
>
> **Context:** CommerceHub had multiple services sharing `svc-internal-prod` and `DB_MASTER_PASSWORD`; audit could not distinguish callers; a compromised NotificationWorker could invoke payment/refund, export, or backup; shared rotation/revocation disrupted availability.
>
> **Goals:** SI-01–SI-20: limit blast radius, separate actions, prevent confused deputy, protect tenants, manage identity lifecycle/rotation, and prevent forbidden effects on Deny.
>
> **Option A — Keep shared service token, increase length and rotate periodically:** minimal change, but all services retain the same privileges, attribution fails, and credential compromise impacts all services.
>
> **Option B — Give each service its own static API key while backend grants every key the `internal-admin` role:** better attribution and easier revocation, yet blast radius is unreduced, secrets remain hard to manage, and authz lacks job/resource scope.
>
> **Option C — Per-service workload identity + audience-bound mTLS/JWT authn + domain PEP + job/tenant grants + least-privileged IAM/DB/KMS/egress:** higher implementation effort, but establishes verifiable boundaries, automatic rotation, and independent revocation.
>
> **Illustrative decision:** choose C. Logical service identities are separated by responsibility; ephemeral instance credentials are issued via issuer/attestation; privileged tasks use job/approval scoping. Do not grant raw DB/cloud admin credentials to low-trust workers.
>
> **Trust assumptions:** Workload issuer/PKI/trust bundle, cloud/cluster control plane, registry/policy authority, domain PEP, DB/IAM/KMS, CI/protected release, and audit pipeline belong to the TCB requiring review. Client headers, queue payload fields, untrusted file contents, vendor responses, and AI/tool outputs hold no inherent authority.
>
> **Identity scope:** Dev/staging/prod have separate trust bindings; tokens match issuer/audience/expiry/type; mTLS authenticates the service but does not replace user/tenant/business authorization.
>
> **Permissions:** Notification only sends approved reminders; Exporter only accesses data projections and registered recipients; Payment refund enforces SoD/amount/state; BackupWriter has no delete/restore/admin; Build runner cannot assume prod deployment identities.
>
> **Failure behavior:** Missing identity/issuer/trust/policy/grant or wrong tenant/resource → DENY/HOLD sensitive operations. Never enable shared root tokens or plaintext fallbacks for uptime; public non-sensitive flows have reviewed degraded behavior.
>
> **Change governance:** IAM/trust binding/SA/role/egress changes pass through owner/security review, semantic privilege diffs, staging tests, and canary. Runtime credential/secret hygiene and decommission tests are mandatory.
>
> **Verification:** SI-R01–SI-R28 and SI-T01–SI-T64 per risk; effective peer/authn/DB/KMS/storage/egress tests, no-forbidden-effect snapshots, rotation/revocation/issuer fault drills, positive checkout/payment/notification SLOs.
>
> **Tradeoffs:** More trust bindings/policies/certs, service mesh/broker/issuer dependencies, migration coordination, extra token validation/IPC latency, and operational metrics; in return, clear privileges, stronger investigation, and better incident containment.
>
> **Residual risks:** Compromised issuer/cluster admin/node, misconfigured IAM trust, token theft within TTL, domain PEP bugs, vendor/AI data misuse, side channels, and stale queued jobs if grant reconciliation fails.
>
> **Review triggers:** New service/role/tenant/region, adding payment/export/restore actions, issuer changes, CI trust boundary changes, cloud federation updates, new external providers, incidents, or policy drift.

### Why not Option B?

Option B only changes the **credential label**, while the effective role remains equivalent. An attacker stealing notification's key could still refund or read the DB if the backend checks `any valid service key`. To achieve **least privilege**, identity separation must be paired with **action/resource policies** and direct testing.

### When is stronger identity needed?

A batch job reading a public catalog carries different risk than a refund service capable of moving real funds. High-consequence actions may require **higher assurance attestation, stricter signers/trust roots, isolated runtimes/accounts, independent approvals, shorter grants, HSM-backed keys, or dedicated network/data boundaries**, weighed against cost and threat model.

### Do not replace business authority with certificates

Issuing `svc-payment-refund` a valid certificate properly authenticates the workload. Yet if `refundAll(paymentId)` fails to verify user/approval/tenant/state, a compromised payment service can still issue unauthorized transfers. Domain PEPs and SoD **are not eliminated** once dedicated identities exist.

## 32. Practical exercise and checklist for designing dedicated service identities

### 32.1. Exercise prompt

`TicketFlow` is a simulated SaaS supporting ticket booking, payments, notification emails, and refunds for multiple organizations. The team plans to split a monolith into:

- `Gateway`, `BookingAPI`, `PaymentAPI`, `RefundWorker`, `NotificationWorker`.
- `ReportExporter`, `AuditCollector`, `BackupWriter`, `RestoreOperator`.
- `IdentityIssuer`, `ServiceMesh`, `JobRegistry`, `AuthorizationService`.
- `BookingDB`, `PaymentLedger`, `ObjectStore`, `KMS`, `Queue`.
- `EgressBroker`, email provider, payment provider, CI/CD, and artifact registry.

Currently all services share `INTERNAL_SECRET`, one DB role `app_admin`, and a common service account `backend`. Queues accept `tenantId` from payloads, tokens have a 90-day TTL, external integrations allow `POST anyUrl`, and the network mesh accepts any peer in the same cluster. When a worker fails, on-call routinely disables certificate verification and uses `superuser` to maintain uptime.

### 32.2. Task A — Service identity inventory

Create a table per service/worker covering **owner, purpose, data classification, approved actions, downstreams, runtime identity, issuer/trust domain, audience, credential TTL/rotation, revocation path, peak load, and blast radius**. Separate at least `refund`, `report export`, `backup writer`, `restore operator`, `CI build`, and `release promoter` by risk.

Then answer: do you need **one logical principal per service**, **per role**, **per job**, or **per tenant**? State tradeoffs regarding permissions, scale, availability, and control-plane complexity; do not blindly default to "one principal per pod".

### 32.3. Task B — DFD and trust authority

Draw `user → gateway → booking/payment API → queue → workers → DB/KMS/object/vendor`, adding `issuer/attestation → workloads` and `CI/promoter → production`.

Annotate each edge:

1. Where is caller/peer identity verified?
2. Is user/tenant/resource/job context **trusted** or merely self-reported in the message?
3. Which purpose/action/fields are allowed, along with TTL and grant version?
4. Which trust boundary do data plane and control plane belong to?
5. At which layer could a compromised worker bypass authorization?
6. Which errors/outages could cause fail-open or downtime?

List at least **12 misuse cases**, including spoofed service header, same issuer wrong audience, CI assuming prod role, queue replay, cross-tenant export, backup role abuse, broad KMS decrypt, unregistered egress, and credential theft.

### 32.4. Task C — IAM/service permission matrix

Design policies by **actor×action×resource×tenant×job** and per downstream:

| Principal | Must allow | Must block |
| --- | --- | --- |
| `svc-booking` | Create/confirm booking per actor/tenant | Global refund, backup deletion |
| `svc-notification` | Send approved reminders via broker | Payment, DB root, external-any-URL |
| `svc-refund` | Refund per approved job/SoD/state | Unapproved refund, IAM changes |
| `svc-report-export` | Tenant projection and approved recipients | Cross-tenant full export |
| `svc-backup-writer` | Append protected copies | Delete retention, restore production |
| `svc-restore-operator` | Approved staged restore | Key policy admin and unchecked production import |
| `ci-build-untrusted` | Build/test fixtures | Release signing, assuming production IAM |
| `ci-release-promoter` | Approved artifacts deployment | Arbitrary unsigned code execution |

Explain what **Kubernetes/mesh service accounts** protect and what they do not protect. Choose the right enforcement points across **IAM, DB, KMS, API PEP, broker, queue, egress**, rather than writing a paper allowlist.

### 32.5. Task D — Workload attestation and rotation

Design an approach using **cloud workload identity federation or SPIFFE/SPIRE-style identity** suited to the chosen platform. Specify issuer, trust domain, registration selectors, audience, TTL, renewal, logging, and access when the issuer is down. Do not invent a custom cryptographic scheme.

Tabletop drills:

- Another pod in the same namespace names itself `payment-refund`.
- A staging token is sent to a production service.
- An old token remains within TTL after role revocation.
- Trust bundle rotation skews across two regions.
- A CI PR uses the deployment SA and an untrusted install script.
- On-call intends to disable peer certificate validation.

For each scenario, document **expected DENY/HOLD/PERMIT, effects, and recovery without opening privileges**.

### 32.6. Task E — Testing no-forbidden-effects

Select at least **20 negative/fault tests and six positive tests** from SI-T01–SI-T64. Mandatory coverage:

- Wrong issuer/audience/service/subject/namespace identity.
- Notification → Refund/API/DB/KMS denied.
- Report export matching/wrong tenant, field projection, record cap, recipient.
- Queue producer identity, grant expiry/revocation, TOCTOU, and replay.
- Valid payment refund with SoD; wrong amount/state/actor does not mutate ledger.
- Backup writer vs. restore/key policy separation.
- Direct network/metadata/secret access and egress broker.
- CI trust binding, image/provenance, policy changes.
- Issuer/PDP/KMS outages and no-root-fallback.
- Revoke Notification while checkout/payment continue.

Record **verified principal, fixture, independent oracle, gateway/worker/data layers, request/effect IDs, before/after DB/queue/vendor state, evidence artifact/config/issuer versions, and limitations**. If only a mock API was tested, mark the real cloud IAM/DB layer as `NOT_TESTED`, never inferring PASS.

### 32.7. Task F — Migration and rollback

Build a roadmap: **inventory → domain PEP/DB role hardening → issuer/attestation → staged identities → per-service canary → revoke shared secret → decommission**. Specify:

- Which service migrates first, and why?
- If the issuer fails, which business flows must stay up and which actions must pause?
- When can `INTERNAL_SECRET` be revoked from API, DB, CI, queue, and vendors?
- How do you prove the **old principal retains no effective privileges**?
- How do you roll back to a safe artifact/config **without enabling global admin fallback**?
- Who approves risk exceptions, TTLs, and review triggers?

### 32.8. Task G — Runbook and ADR

Assume staging testing records `svc-notification` calling `payment.refund`. Draft a runbook to investigate **actual effects**, isolate issuer/role/grants/DB/IAM/egress, revoke independently, rotate selectively, preserve audit, recover jobs, and restore legitimate services. Write an ADR comparing **shared tokens**, **broadly privileged per-service static keys**, and **per-service workload identities + scoped grants**. State **assumptions, latency/cost/operational complexity, SLOs, residual risks, and release gates**.

### 32.9. Self-evaluation

A strong solution does not stop at "setting different `serviceAccountName` values." It must prove **who issues and verifies identities, which exact workloads receive credentials, what privileges those identities hold at DB/KMS/queue/egress, and who checks job/tenant/resource at effect time**. A compromised service cannot escalate to another service's privileges; revoking one service does not bring down all legitimate functions; and a permission Deny produces no unauthorized side effects.

### 32.10. Pre-deployment review checklist

1. **Have all in-scope services/workers/jobs/CI/deploy identities been completely inventoried?**
2. **Are any service principals still shared across roles with differing risk/privileges?**
3. **Are user, client app, logical service, workload instance, and job identities clearly distinguished?**
4. **Does every identity have an owner, environment, purpose, audience, and revocation path?**
5. **Does the threat model assume a compromised low-trust worker and evaluate blast radius?**
6. **Are trust domains and issuer/attestation authorities clearly defined?**
7. **Are workload selectors/namespace/SA bindings verified by a trusted authority?**
8. **Can dev/staging identities be unintentionally accepted by production?**
9. **When pods are created, who is permitted to select a privileged service account?**
10. **Have issuer/agent/mesh/client verifier trust bundles and registration policies been reviewed?**
11. **Do tokens enforce appropriate issuer/audience/expiry/subject/type checks?**
12. **Are login ID tokens or other-audience tokens prevented from serving as workload tokens?**
13. **Is mTLS peer authentication separated from action/resource authorization?**
14. **Are client-supplied `X-Service-Name`/`X-Internal`/`X-Tenant-ID` rejected as authority?**
15. **Does user-on-behalf-of enforce scoped delegation, expiry, and verified actor chains?**
16. **Do scheduled jobs without users use job identities/grants rather than spoofing `admin`?**
17. **Does each service hold only the downstream methods/actions it actually needs?**
18. **Is Notification strictly denied Payment/Refund/DB-global/Backup/KMS-admin privileges?**
19. **Does Refund enforce SoD, approval, amount, tenant, state, and idempotency at commit?**
20. **Does ReportExporter enforce tenant/row/field/record/recipient scopes and TTL?**
21. **Are DB service roles stripped of `SELECT *` and free of shared master passwords?**
22. **Does DB connection pooling safely reset tenant-scoped session context?**
23. **Are KMS decrypt/encrypt/rotate/delete permissions separated by role?**
24. **Are backup writer, restore operator, and key policy admin privileges separated?**
25. **Do object store ACLs/presigned URLs/retention enforce tenant/job scoping?**
26. **Are queue producer/consumer identities and topic ACLs enforced?**
27. **Do job payloads have trusted provenance rather than self-claimed `producerRef`?**
28. **Do grants enforce versioning, expiry/revocation, resource ownership, and recipient binding?**
29. **Do async workers recheck authorization before effect and prevent replay/TOCTOU?**
30. **Are denied jobs verified to produce zero DB mutations, queue, payment, object, or vendor calls?**
31. **Are services denied raw cloud/root/vendor keys beyond necessary scope?**
32. **Have metadata, mounted secrets, env, logs, and traces been tested with canaries?**
33. **Does the egress broker enforce deny-by-default, approved recipients, and SSRF protection?**
34. **Are workloads blocked from direct Internet/DB access bypassing the broker?**
35. **Do token/key/cert lifecycles cover rotation, renewal, trust windows, and bounded TTLs?**
36. **Does revoking one service work independently, including cached credentials?**
37. **Do issuer/PDP/KMS/broker outages enforce fail-secure policies without root fallback?**
38. **Are positive functional/SLO tests executed with controls enabled to avoid deny-all?**
39. **Are quotas/concurrency/fairness enforced per verified service/job/tenant?**
40. **Do audits record trusted service, instance, user delegation, job, effect, and policy version?**
41. **Do logs/metrics/SIEM avoid raw bearer tokens, private keys, and unnecessary PII?**
42. **Are CI builds/PRs prevented from assuming prod roles or signing arbitrary artifacts?**
43. **Are IAM trust bindings, SA names, role grants, and issuer/audience changes gated?**
44. **Does artifact provenance tie together runtime identity and actual deployment?**
45. **Have all legacy shared credentials and leftover privileges been inventoried/revoked?**
46. **Is effective IAM/DB/KMS/network authorization tested independently of mocks?**
47. **Is there an incident runbook for quarantine/revoke/rotate/reconcile instead of shutting down everything?**
48. **Do staging recovery tests prove old privileges/tokens are not resurrected after restore?**
49. **Does the ADR capture tradeoffs, trust assumptions, residual risks, owners, and review triggers?**
50. **For each compromised service, can the team point to remaining privileges and evidence preventing escalation?**

## Takeaways

**Designing dedicated service identities** is not merely assigning a different account name to each service. What must be protected is the **boundary between identity, privilege, and business effect**: the issuer grants credentials only to verified workloads; peers/tokens match trust domain, audience, and TTL; domain PEPs verify action, tenant, resource, user delegation, job/approval, and state; DB/KMS/queue/egress enforce least privilege; and audit logs capture distinct actors without leaking secrets. **Shared identities and shared admin permissions create large blast radii, hinder investigation, and prevent independent revocation.** Choose **per-service/role workload identities, short-lived credentials, job-scoped grants, trusted context, SoD, fail-secure behavior, protected control planes, and effective-permission tests**—while verifying positive journeys and recovery when a service is compromised. When every service holds only necessary privileges, can be revoked independently, and cannot hijack another service's authority with a token or header, **Secure Design Principles** become verifiable architectural decisions in practice.
