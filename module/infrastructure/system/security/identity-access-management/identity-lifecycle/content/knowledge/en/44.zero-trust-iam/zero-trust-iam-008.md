# Continuous Policy Enforcement in Zero Trust IAM

> **Chapter:** Zero Trust IAM  
> **Lesson:** Continuous Policy Enforcement  
> **Scope:** Identity and access lifecycle management in IAM under **Joiner–Mover–Leaver (JML)**, from verification and account creation to provisioning, review, and revocation upon role changes. This lesson connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **continuous policy enforcement** as ensuring access decisions are evaluated, applied, and re-evaluated at appropriate checkpoints when relevant state changes—rather than checking once at sign-in.
2. Distinguish **authentication**, **authorization**, **policy decision**, **enforcement**, and **policy administration**.
3. Design coordination flows across **Policy Enforcement Point (PEP)**, **Policy Decision Point (PDP)**, **Policy Administrator (PA)**, attribute sources, IdP/SSO, SCIM, and resource-owning systems.
4. Build rules over **subject, action, resource, and context**, combining RBAC/ABAC, JML state, sessions, devices, and workloads to output allow/deny/challenge or accompanying obligations.
5. Explain latency between revocation events and request blocking, as well as limits of JWTs, caches, long-lived sessions, WebSocket connections, and background jobs.
6. Design **fail-safe** behavior, policy change controls, auditing mechanisms, and tests covering cross-tenant access, stale tokens, Mover/Leaver, delayed events, and policy unavailability.
7. Propose metrics evaluating **enforcement coverage, decision freshness, revocation latency, policy drift, and availability**.

## 2. What Is Continuous Policy Enforcement?

In a traditional system, an application might execute:

1. User logs in via SSO.
2. Application checks roles at the start of the session.
3. Application stores an `isAdmin` flag or permission list inside the session.
4. Subsequent requests rely on cached session permissions, rarely re-evaluating.

This model breaks when **roles change, accounts are disabled, devices incur risk, temporary privileges expire, or new policies roll out**. A previously valid session can keep performing actions that are no longer authorized.

**Continuous Policy Enforcement (CPE)** is a design approach ensuring **every operation in policy scope is blocked or permitted by a currently valid decision**, with pathways to react to material changes throughout usage.

The word **continuous** does not mean calling a remote PDP over the network every millisecond. Depending on risk and resource type, enforcement can occur:

- On **every API request** or every sensitive action.
- When establishing, maintaining, elevating, or terminating a **session/connection**.
- Before each side-effecting step inside **long-running workflows**.
- Upon receiving **events**: Mover, Leaver, privilege expiration, policy updates, high-risk posture.
- Under clearly defined **decision/cache age limits**.
- At sensitive boundaries: exports, payments, secret access, credential creation, cross-tenant access.

### Example

At 08:30, employee Ha signs in via SSO with Sales permissions. At 09:00, HRIS confirms Ha transferred to Finance, revoking Sales rights. At 09:05, Ha calls the API to export Sales data using an access token still valid until 10:30.

If the API relies solely on `role=sales` inside the old token, the request may be wrongly permitted. If the PEP/PDP accesses **current permission state** and export policy requires active Sales permissions, the API must **deny**, regardless of valid token signature and unexpired lifetime.

**The value of continuous enforcement lies not in how often the PDP is queried, but in ensuring material changes reach access points in time.**

## 3. Distinguishing Six Responsibilities Often Conflated

| Responsibility | Primary Question | Typical Components | Cannot Replace |
|---|---|---|---|
| **Identity proofing** | How is the initial identity proven? | HR/contracts, onboarding, registry | Permission to use a specific resource |
| **Authentication (AuthN)** | Who is proving the right to use this identity? | IdP, SSO, MFA, workload issuer | Tenant, role, and action checks |
| **Authorization (AuthZ)** | Is the subject permitted to perform this action on this resource? | Policies, PDP, application, database | Credential integrity |
| **Policy decision** | Given current evidence, what does policy decide? | PDP / policy engine | Blocking requests without a PEP |
| **Policy enforcement** | Where is the decision enforced, and are bypasses closed? | PEP, gateway, backend, data layer | Identity lifecycle governance |
| **Policy administration** | Who authors, approves, publishes, updates, revokes, and versions policies? | IAM/Security, owners, PA/policy delivery | Proof that a specific request is permitted |

A **PDP returning deny while the API still writes data** is an enforcement failure. A **gateway returning allow for a valid token while the backend skips tenant checks** is an object-level control gap. A **role deleted in the IdP while the target app keeps a direct grant** is a lifecycle and permission-sync problem.

### Connection to the Three Zero Trust Principles

- **Verify explicitly:** gather and validate evidence required for decisions.
- **Least privilege access:** restrict actions/resources/scopes/duration policies may grant.
- **Assume breach:** assume components can be compromised; PEPs/PDPs, telemetry, and revocation must contain damage.

Continuous enforcement is **how these principles enter the real access path**, rather than a single standalone product.

## 4. Overall Architecture: Policy, Identity, and Data

In the NIST SP 800-207 model, core roles include:

- **Policy Engine / PDP:** evaluates whether a subject may access a resource under policies and context.
- **Policy Administrator (PA):** assists in establishing or terminating access paths/connections per decisions; do not confuse with human IAM administrators.
- **Policy Enforcement Point (PEP):** controls access paths and enforces permits or blocks.
- **Attribute sources:** IdP, lifecycle sources, device/workload systems, inventory, resource backends, and risk telemetry.
- **Subjects:** users, service accounts, workloads, partner apps, automated jobs.

~~~mermaid
flowchart TB
    HR["HRIS / contracts / JML"] --> IAM["IAM lifecycle & desired entitlements"]
    IAM --> IDP["IdP / SSO / Workload issuer"]
    IAM --> SCIM["SCIM / provisioning"]
    SCIM --> APPSTATE["Target app: actual permissions"]
    IAM --> EVENTS["Permission-change / revocation events"]
    RISK["Device / workload / session risk"] --> ATTR["Trusted attribute sources"]
    IDP --> ATTR
    IAM --> ATTR
    APPSTATE --> ATTR

    U["User / workload"] --> PEP["PEP: gateway / API / service"]
    PEP --> PDP["PDP / policy engine"]
    ATTR --> PDP
    RES["Resource metadata: tenant / owner / classification"] --> PDP
    GOV["Policy repository / review / version"] --> PA["Policy administration & rollout"]
    PA --> PDP
    PA --> PEP
    EVENTS --> PDP
    EVENTS --> PEP

    PDP -->|"Permit / Deny / obligations"| PEP
    PEP -->|"Permit after checks"| API["Backend / data resource"]
    PEP -->|"Deny / challenge"| STOP["Block or require extra condition"]
    API --> LOG["Audit / security telemetry"]
    PEP --> LOG
    PDP --> LOG
    LOG --> OPS["Monitoring, investigation, reconciliation"]
    OPS --> GOV
~~~

**Note:** the diagram is a role model; it does not require every component to be an independent service. Systems may embed policy engines inside backends, run layered PEPs, and cache decisions. Regardless of deployment style, ensure **paths to sensitive data cannot bypass the PEP**.

### Two Flows Must Connect

The **control plane** handles administrative state: active vs. inactive users, desired rights, updated SCIM groups, deployed policy versions, sessions to revoke.

The **data plane** handles live requests: whether tokens are valid, what permissions the subject currently holds, which tenant owns the resource, whether the action is allowed, and whether decisions apply before actual side effects.

**Success in the control plane does not prove the data plane has blocked access.** A revocation task is complete only when critical enforcement points stop allowing old permissions within defined SLAs.

## 5. Every Decision Must Have Clear Inputs and Meaning

Conceptual formula:

**Decision(t) = Evaluate(PolicyVersion(t), SubjectState(t), Action, ResourceState(t), Context(t))**

Here **t** is decision time; attributes may arrive from multiple sources with differing latencies. You must know each datum's **source, trustworthiness, and age**.

| Dimension | Example | Protection Requirement |
|---|---|---|
| **Subject** | usr-123, svc-invoice-sync | Stable Subject ID; never rely on email as sole key |
| **Authentication** | issuer, audience, MFA, auth_time | Accept only verified claims/proofs from trusted issuers |
| **Lifecycle** | active, effective role, contract dates, JML version | Authoritative sources and clear effective times |
| **Action** | invoice.read, payment.approve, customer.export | Differentiate operations; avoid bare "logged in" flags |
| **Resource** | invoice ID, tenant, owner, classification | Fetch from backend; never trust client-declared values |
| **Context** | session age, device/workload posture, risk | Sufficiently fresh with clear fallback behavior |
| **Governance** | ticket/approval, SoD, JIT rights, expiry | Controlled approvers, scope, and expiration |
| **Policy version** | finance.invoice.read v12 | Traceable policy version behind each decision |

A policy may use **RBAC** to confirm baseline roles and **ABAC** to narrow tenant, resource type, environment, device type, and risk. **Relationship checks (ownership, assignee, membership)** may be needed when roles alone cannot identify accessible records.

### Policy Example: Reading Invoices and Approving Payments

~~~text
PERMIT invoice.read IF
    subject.status == "active"
    AND subject.hasRole("finance_analyst")
    AND subject.tenantId == resource.tenantId
    AND resource.businessUnit IN subject.allowedBusinessUnits
    AND context.sessionAssurance >= requiredAssurance("invoice.read")
ELSE DENY

PERMIT payment.approve IF
    subject.status == "active"
    AND subject.hasRole("finance_approver")
    AND subject.tenantId == resource.tenantId
    AND subject.id != resource.createdBy
    AND resource.status == "pending_approval"
    AND context.approvalWindowActive
    AND context.stepUpSatisfied
ELSE DENY
~~~

This is **pseudocode**, not the policy language of a specific platform. Fields such as `tenant`, `createdBy`, and transaction status must come from **trusted business sources**, not user-modifiable payloads.

## 6. Permit, Deny Decisions, and Enforcement Obligations

Depending on product, a PDP may support different outcomes. Understand **how PEPs translate decisions into behavior**, rather than assuming every engine shares identical statuses.

| Logical Outcome | Meaning | PEP / Application Responsibility |
|---|---|---|
| **Permit / Allow** | Conditions satisfied within decision scope | Execute only allowed action/resource/scope; apply obligations |
| **Deny** | Violates one or more conditions | Block action before side effects; log suitable reason code |
| **Challenge / Step-up required** | Current auth assurance is insufficient | Initiate supported reauthentication flow, re-evaluate AuthZ with fresh proof |
| **Approval required** | Business approval or JIT elevation needed | Route to workflow; never pre-grant rights before approval |
| **Indeterminate / Evaluation error** | Cannot evaluate reliably | Never convert to allow by default; apply risk-based fallback |
| **Not applicable** | Policy does not apply to request | Let policy combining logic determine final outcome, usually default deny |

**Obligations** are duties the PEP must execute when permitting: writing audit logs, masking fields, capping exported record counts, bounding connection duration, requiring extra approvals, or enforcing access channels.

A common bug occurs when the PDP returns **Permit with a "mask PII" obligation**, yet the API returns unmasked data because it only checked a Boolean allow. Policy looks right on paper while enforcement fails.

### Structured Outcome Sample

~~~json
{
  "policy_id": "crm.customer.export",
  "policy_version": 12,
  "decision": "permit",
  "resource_scope": {
    "tenant_id": "tenant-A",
    "dataset_id": "customers-2026"
  },
  "obligations": {
    "max_records": 500,
    "audit_level": "sensitive_export",
    "mask_fields": ["national_id"]
  },
  "decision_valid_until": "2026-11-23T09:05:00Z"
}
~~~

This sample illustrates concepts, not a standard schema. Applications must define **the consequence when an obligation cannot be enforced**: for instance, if required field masking is unsupported, deny or route to an approved handler rather than returning full data.

## 7. Where Are Policy Enforcement Points Located?

Continuous enforcement requires **multiple checkpoints**, because a single network gateway or login screen cannot see all business attributes.

| PEP Location | Strengths | Limitations to Address |
|---|---|---|
| **IdP / Conditional Access** | Checks conditions before issuing sessions/tokens | Cannot manage ownership of individual app records |
| **API Gateway / Zero Trust Proxy** | Verifies credentials, coordinates policies, blocks boundary actions | May lack tenant/owner/classification from databases |
| **Backend application** | Checks actions, objects, workflows, SoD, tenants | Needs consistency to avoid unchecked routes |
| **Data layer** | Row/column-level security, data scoping, query blocking | Must map subject/tenant accurately, avoid broad shared service accounts |
| **Service mesh / inter-service layer** | Authenticates services, connection policies, path limits | mTLS or mesh allow does not replace business AuthZ |
| **Secret broker / PAM** | Checks before issuing credentials or elevated rights | Already issued credentials may persist until expiry without revocation |
| **Message broker / worker** | Checks producers/consumers, subscription rights, job actions | Async jobs must re-verify before side effects |
| **Storage / object gateway** | Object access permissions and bucket/prefix scope | Issued pre-signed URLs/links carry independent lifetimes |

### Never Check Only in the UI

Hiding a "Delete" button from a user's screen does not stop them from calling the delete API directly. The backend or a trusted enforcement point must validate the action. In GraphQL, query-level gateway checks may miss nested access; individual resolvers, objects, or sensitive fields must be protected appropriately.

### Do Not Miss Secondary Access Paths

A resource may be reachable via REST APIs, batch jobs, export workers, admin consoles, database connections, or object-storage pre-signed URLs. **Policies must cover every path capable of producing equivalent effects**, not just the primary endpoint.

For example, `customer.export` is blocked on the main API, yet a user can still invoke `report-runner` running under an all-powerful service token. That is an **indirect delegation flaw** and requires proper principals/scopes, job controls, caller verification, and full auditing.

## 8. How It Differs from Continuous Authentication

**Continuous authentication** focuses on whether authentication/session proofs remain trustworthy: does the user need step-up, is the session hijacked, or is the device risky?

**Continuous policy enforcement** is broader: even with strong, fresh authentication, an operation must still be denied if **role, tenant, resource state, policy, SoD, or grant expiration** no longer permits it.

For example, a Finance employee completes phishing-resistant MFA at 09:00. At 09:05, they try approving a self-created payment. Even though authentication is brand new, SoD policy must **deny**. Prompting MFA again cannot resolve a duty conflict.

Another example: service account A holds valid mTLS yet tries reading tenant B data while authorized only for tenant A. **A trusted connection does not grant data permissions.**

AuthN, AuthZ, posture, lifecycle, and policies must work together; never collapse them into a single "trust score" that defaults to allow when high.

## 9. Which Events Must Change Decisions?

A system aiming for continuous enforcement needs a **catalog of policy triggers**, not just request-time checks.

| Trigger | Evidence to Update | Expected Outcome |
|---|---|---|
| **Joiner** effective | User active, approved roles, contract expiry | Grant only usable rights at permitted start time |
| **Mover** role transfer | Groups, grants, scope, SoD, policy version | Revoke old rights, apply new rights post-approval |
| **Leaver** / emergency disable | Subject state, sessions, tokens, target accounts | Block relevant access paths within SLA |
| JIT privilege expiry | Elevation grant, session, credential | Halt privileged actions even over open connections |
| Device/workload posture change | Compliance, risk, quarantine, signal timestamps | Re-evaluate sensitive operations |
| Resource owner/tenant change | Ownership, classification, workflow state | Do not reuse old auth results on modified objects |
| New policy published | Policy version, deny precedence, obligations | PEPs/PDPs apply new version per rollout plan |
| Token/credential suspected leaked | Session, secret, revocation, trust state | Block or limit per risk playbook |
| Approval canceled | Approval ID, expiry, approver | Halt actions depending on that approval |
| Policy system failure | Indeterminate result, missing source | Never auto-open access; follow approved fallbacks |

### Permission-Change Timeline

~~~text
08:50  IdP issues access token to Sales employee; valid until 10:50.
09:00  HRIS emits Mover event: user no longer allowed to export Sales data.
09:01  IAM computes new rights, removes customer.export in desired entitlements.
09:02  IdP updates groups, publishes revocation/policy event.
09:03  CRM app receives event, invalidates relevant caches.
09:04  Old token calls POST /customers/export.
09:04  Backend checks current permissions and action; returns Deny.
09:05  SCIM to another app lags; reconciliation continues processing.
~~~

If CRM **misses the event** or reads only old role claims inside the JWT, the 09:04 request could still succeed. Hence design **revocation at the PEP or API**, monitor latency, and reconcile dropped messages.

## 10. JML Lifecycles Must Connect to Runtime Enforcement

### 10.1. Joiner — Granting Right Conditional Access

A new contractor is verified against contract sources with sponsor, project, start time, and end time. Workflow:

1. Create subject ID and IdP identity, configuring suitable authentication methods.
2. Define standard roles, resource scopes, and expiration matching job duties.
3. Sync accounts/permissions to applications via SCIM or API, confirming outcomes.
4. Permit requests only when **effective date, identity status, authorization, and session conditions** all pass.
5. Test before contract start and after contract expiration.

Merely having a user record in the IdP is not sufficient proof to allow production access.

### 10.2. Mover — Revoking Old Rights Without Waiting for Token Expiry

When an employee transfers from Support to Finance:

- Determine new **desired entitlements** and old rights to remove.
- Address inherited roles, direct grants, export rights, and separation of duties.
- Update IdP/SCIM, track apps that have not applied updates, and retry/reconcile.
- Invalidate related decision caches or look up current rights when needed.
- Inspect unexpired sessions/tokens; apply product-supported revocation mechanisms.
- Test sensitive actions from the prior role to prove denial.
- Grant Finance only upon approval and matching conditions, avoiding automatic accumulation.

**A Mover might still need old rights during a handover window**, yet this requires approval, narrow scope, evaluated SoD, an expiration date, and auditing. That is a lifecycle-managed exception grant, not ignoring policy.

### 10.3. Leaver — Stopping Effective Rights on Every Path

Steps:

1. Authoritative source signals end time or emergency disable decision.
2. IAM/IdP blocks new logins and handles sessions, refresh tokens, and active rights.
3. SCIM/API deprovisions accounts and groups in target apps; alerts on failures.
4. Revoke or replace personal API keys, PATs, SSH keys, certificates, delegations, local accounts, and secrets.
5. Inventory automations/service accounts owned by the person; transfer to valid owners or retire.
6. PEPs/APIs enforce inactive subject status or appropriate blocking paths.
7. Test requests with old credentials on critical apps/resources and verify SLA compliance.

**Disabling in the IdP does not guarantee an offline-validated JWT instantly becomes worthless.** Combine bounded token lifetimes, introspection/status lookups, revocation events, application session handling, and data-layer blocks commensurate with risk.

### JML and Completion Evidence Matrix

| Event | Control Plane | Data Plane to Observe |
|---|---|---|
| Joiner | User/role approved, provisioning succeeded | Allowed for right action/resource; denied out of scope |
| Mover | Permission diff, SCIM/group update, new version | Requests with old role denied within SLA; new role scoped rightly |
| Leaver | Disabled/revoked/deprovisioned | Sessions, APIs, and secondary credential paths lose access |
| Exception expiry | JIT/temporary grant expired | Elevated actions denied even over open connections |
| Access review | Keep/revoke decisions and owner recorded | Effective permissions reflect review outcomes |

## 11. JWTs, Sessions, and Why Relying Only on Old Claims Fails

### 11.1. Authentication Proof and Current Permissions Differ

A resource server may validate JWT access tokens by:

- Signature and expected algorithm;
- Trusted issuer;
- Audience matching the API;
- Validity windows (`exp`/`nbf`);
- Token type, scope, sender constraints where applicable;
- Current identity/session status and permissions per policy;
- Authorization against actual action/resource/tenant.

OpenID Connect **ID tokens** let clients verify login events; do not substitute them for API access tokens by default. **OAuth 2.0 access tokens** may be JWTs or opaque; verification depends on issuance and resource-server design.

A cryptographically valid JWT confirms only that certain claims were issued. It does not prove **permission claims remain current after Mover/Leaver**.

### 11.2. Ways to Reflect Revocation

| Mechanism | Benefit | Risks / Limits |
|---|---|---|
| Short-lived tokens | Reduces window for old claims | Not instant blocking; refresh flow needs protection |
| Token introspection | Can read current status from authoritative source | Depends on latency/availability and caching |
| Subject/permission status lookup | Can deny per JML immediately on sensitive APIs | Needs sufficiently fresh authoritative source and fail-safe design |
| Event-driven revocation | Rapidly pushes changes to PEPs/sessions | Events can lag or drop; needs versioning, retries, reconciliation |
| Session/token version or deny list | Blocks issued sessions where supported by policy | Requires version/revocation storage and resource-server checks |
| Sender-constrained tokens | Reduces replay of stolen tokens | Does not replace authZ or guarantee current posture |
| Short-TTL decision caches | Balances performance and freshness | Leaves a stale window; must bound by risk |

No mechanism offers "instant revocation of all tokens across all systems" unless target apps participate in that enforcement design.

## 12. Decision Caching: Performance and Consistency

Requiring every microservice to query multiple upstream systems on every request adds latency and failure points. Hence policy decisions or attribute data are often cached. Caching is a conditional optimization, never permission to preserve rights indefinitely.

### Cache Keys Must Reflect Decision Targets

A cache key holding only a user ID is dangerous if reused across different actions/resources. Keys often need:

- Subject/principal and session state;
- Action;
- Resource ID/tenant or well-defined policy scope;
- Policy version;
- Entitlement/lifecycle version;
- Relevant context signals;
- Evidence expiry, grant conditions, and action sensitivity.

For instance, a Permit for `invoice.read` in tenant A must never be reused to allow `payment.approve` or `invoice.read` in tenant B.

### Caching Principles

1. **Risk-calibrated TTLs:** data exports, secrets, and admin rights require higher freshness than low-sensitivity reads.
2. **Never outlive the underlying grant:** caches must expire at or before related JIT/exception grants.
3. **Event-driven invalidation:** JML, new policies, session revocations, and device/workload risk events invalidate entries.
4. **Versioning:** stale events must never restore a grant after a newer revocation.
5. **No cross-scope sharing:** tenant A cache entries must never yield Permits for tenant B.
6. **Observability:** metrics for stale cache hits, invalidation lag, policy version drift, and expiring decisions.
7. **Controlled fallbacks:** when the PDP is unreachable, use cached Permits only if policy explicitly allows it with matching scope and TTL.

### Example of Out-of-Order Events

~~~text
Sequence 101: user granted role crm_exporter at 09:00.
Sequence 102: role revoked at 09:00.
Network delay: event 102 reaches PEP before event 101.

If PEP applies last-received event:
    crm_exporter permission is mistakenly re-granted.

If PEP compares lifecycleVersion and effectiveAt:
    only the latest/effective-time state is kept.
    old event is discarded, generating audit/alert if needed.
~~~

Correctness requires an explicit contract for **ordering, deduplication, idempotency, and authoritative state**. When events drop, active reconciliation catches desired-vs.-actual mismatches.

## 13. Policies for Long-Lived Connections and Work

Short HTTP requests are easy to block before execution. Many operations, however, span past revocation events:

- WebSockets or streaming connections open for hours;
- Background export jobs queued and writing files 20 minutes later;
- Multi-step payment approval workflows;
- Message queues holding thousands of pending events;
- Long-lived database or service-to-service connections;
- Pre-signed URLs carrying lifetimes independent of SSO sessions.

### Enforcement Boundary Models

| Activity Type | Recommended Checkpoints | Revocation Paths to Plan |
|---|---|---|
| CRUD requests | Pre-execution and at data layer as needed | Next request denied; handle in-flight side effects |
| WebSocket / streaming | On connect, at sensitive actions/messages, or on policy intervals | Close/constrain connection on revoke/risk events |
| Export jobs | On job creation, worker pickup, before reading/writing data, and on link issuance | Cancel jobs, lock artifacts, expire download links per capability |
| Payment workflows | On create, step transitions, and right before commit | Block at sensitive steps if role/SoD/approval shifts |
| Message consumers | On consume, before resource edits; never trust whole message blindly | Halt consumers or reject messages post policy change |
| Secret leases | Prior to issuance and across lease duration | Short TTLs, rotate/revoke leases during incidents |
| Database sessions | At setup and before sensitive transactions per model | Terminate sessions or constrain current permissions |

### Long-Running Export Job Example

An employee holds export rights at 10:00 and submits an export job. At 10:03, the employee becomes a Leaver; at 10:15, a worker starts exporting data.

If the worker trusts only "the job was approved at 10:00," data may still be exported despite revoked rights. Design considerations:

1. Capture **actor/subject ID, action, resource scope, approval, and policy context** upon job creation.
2. Workers hold dedicated least-privilege identities, yet **never turn an expired user permission into permanent service permission**.
3. Re-check authorization **at execution time** and before releasing artifacts, per defined semantics.
4. If an un-cancelable task must proceed after the requester departs, require **explicit business replacement authorization**, never silently reusing old rights.
5. Bind artifacts/download links to still-authorized recipients, expiry limits, and invalidation controls.

Depending on business rules, a system may freeze an approved decision once processing passes a point, but it needs transparent policies on **authorization validity, scope, and cancellation rules**, especially for sensitive data.

## 14. Race Conditions and TOCTOU in Enforcement

**Time-of-check to time-of-use (TOCTOU)** is the gap between checking conditions and executing the actual operation. If the resource or permission changes in between, the decision may become invalid.

Example:

~~~text
10:00:00  API reads payment: status pending, creator is B.
10:00:01  PDP decides user A may approve.
10:00:02  Payment is modified/swapped by another process.
10:00:03  API writes approved relying on the stale check.
~~~

Mitigation depends on architecture:

- **Re-verify decision conditions at transaction boundaries** for irreversible actions.
- Use optimistic locking or resource versioning: update only if state remains `pending` and version matches.
- Combine SoD policies inside the same consistency boundary as business transactions where needed.
- Bind policy decisions to specific **resource IDs, actions, versions, and scopes**; prevent swapping targets post-check.
- Use idempotency keys on retries to prevent unintended side effects.
- Never assume external side effects like emails, webhooks, or bank transfers can be rolled back.

### Payment Handling Pseudocode

~~~java
// Illustrative Java pseudocode, not a production implementation.
ApprovalResult approvePayment(Principal caller, String paymentId) {
    AccessToken token = tokenVerifier.verify(caller.token(), "finance-api");
    SubjectState subject = iamState.current(token.subjectId());

    return transaction.run(() -> {
        Payment payment = paymentRepo.lockForUpdate(paymentId);
        AuthContext context = trustedContext.from(caller);
        Decision decision = policy.decide(
            subject,
            "payment.approve",
            payment.authorizationAttributes(), // tenant, createdBy, state, version
            context
        );

        audit.recordDecision(subject.id(), paymentId, decision, policy.version());

        if (!decision.isPermit() || !decision.obligationsSatisfied()) {
            throw new AccessDeniedException();
        }

        if (!payment.isPending() || payment.createdBy().equals(subject.id())) {
            throw new AccessDeniedException();
        }

        paymentRepo.markApprovedWithVersion(payment.id(), payment.version());
        return ApprovalResult.approved();
    });
}
~~~

The core point is **keeping resource-state checks and side effects within a suitable consistency boundary**. If the policy engine is invoked over the network during a transaction, weigh timeouts, lock durations, and multi-step designs; do not treat this pseudocode as advice to always issue network calls while holding database locks.

## 15. Policy-as-Code and Change Lifecycles

CPE cannot stay secure if policies change arbitrarily or apps run divergent versions untracked.

**Policy-as-code** expresses, versions, tests, and deploys access rules via controlled artifacts. Tools may include OPA/Rego, Cedar, or custom policy engines; syntax, models, and semantics vary across systems.

### A Reference Policy Lifecycle

~~~mermaid
flowchart LR
    A["Business / risk requirement"] --> B["Design rules and data contract"]
    B --> C["Owner + Security + SoD review"]
    C --> D["Static/unit tests + deny/allow cases"]
    D --> E["Staging / shadow evaluation"]
    E --> F["Versioned, scope-bounded rollout"]
    F --> G["PEP/PDP enforcement, metrics + audit"]
    G --> H{"Drift / false deny / bypass?"}
    H -->|"Yes"| I["Controlled rollback / adjustment"]
    I --> D
    H -->|"No"| J["Periodic and event-driven review"]
    J --> A
~~~

### Requirements for Releasing Policies

- **Source of truth:** policy owner and official version store.
- **Reviews:** resource owners, IAM/Security, and SoD reviewers as needed.
- **Tests:** valid allows; denies for wrong tenant, wrong action, stale tokens, expired permissions, and failing posture.
- **Distribution:** which PEPs/PDPs run which versions, and how rollouts/rollbacks are controlled.
- **Compatibility:** whether subject/resource attribute schemas changed, or which clients lack support for new obligations.
- **Telemetry:** post-rollout policy decisions and versions, evaluation errors, false denies, and divergence across PEPs.
- **Emergency procedures:** rollback/hotfix paths that do not open unchecked access and retain audits.

**Rolling back a policy** must never restore grants revoked for a Leaver or security incident. Policy versioning and identity lifecycle states must be governed separately yet cohesively.

## 16. Handling Failures of PDP, IdP, and Required Signals

A system continuously evaluating conditions must specify **what happens when evaluation fails**.

| Failure | Risk | Sensitivity-Based Handling |
|---|---|---|
| PDP timeout | No fresh decision | Never default allow; fail closed or use very tightly scoped approved cache |
| HR/IAM state un-updated | Stale JML state | Monitor lag; sensitive actions require sufficiently fresh entitlement sources |
| SCIM fails to update target | Actual rights differ from desired | Alert, retry, reconcile, add supplemental blocks where possible |
| Device/workload risk service fails | Current posture unknown | Never turn unknown into healthy; limit/deny actions needing the signal |
| Broken policy bundle | PEPs run old versions or fail to load | Validate bundles/versions, controlled rollback, never relax rights against policy |
| Dropped revocation event | Old rights persist in caches/sessions | TTLs, polling/lookups, reconciliation, and block verification |
| Clock skew | Incorrect TTL or validity | Synchronize clocks, bound skew handling, log source timestamps |
| Audit service failure | Loss of investigative trail and evidence | For sensitive actions, define fail-safe policy / durable audit queues |

### Fail Closed Does Not Mean Breaking the Whole System

**Fail closed** avoids permitting actions when mandatory conditions cannot be verified. However, organizations can classify operations:

- **High-impact actions:** granting admin, editing IAM policies, exporting sensitive data, approving payments → require full verified evidence; deny if mandatory conditions are missing.
- **Low-impact actions:** reading public or low-sensitivity content → may allow a dedicated degraded mode if risk-assessed and approved.
- **Emergency operations:** use **break-glass** with identity, scope, duration, monitoring, and approval—never unbounded "allow all" rules.

Failure modes must be tested so policies stay **safe** while preserving avenues for legitimate operations.

## 17. Continuous Enforcement for Service Accounts and Workloads

An API call between two services must enforce **workload identity, resource permissions, and runtime context**. Having no human login never justifies skipping re-evaluation.

### Key Elements

- Workloads hold **dedicated principals** and owners; avoid one admin key shared by many jobs.
- Tokens/certificates issue via workload identity federation, suitable issuers, or trusted secret managers with clear **audiences and lifetimes**.
- Permissions are scoped by **action/resource/tenant/environment**; sharing a cluster or network never grants access to all data.
- Runtime posture or attestations can add conditions for sensitive resources.
- When jobs retire, secrets leak, owners change, or versions quarantine, mechanisms must **stop issuing credentials and block still-usable credentials/rights**.
- Monitor machine principals holding power to mint keys, edit policies, assume roles, or grant rights to others.

### Separating Build, Deploy, and Runtime

| Principal | Permission Need | Avoid Granting |
|---|---|---|
| CI build | Read source and dependencies, write artifacts | Production IAM admin |
| Release signer | Sign/attest artifacts per policy | Uncontrolled shared credentials |
| Deploy job | Update approved workloads in specific environments | Reading all business data |
| Application runtime | Call required APIs/data | Deploy permissions or trust-policy edits |
| Audit collector | Write/read permitted telemetry | Deleting all logs or broad IAM edits |

When an engineer leaves, team-used services must **transfer ownership properly**, never retaining personal API keys. Service accounts follow their own lifecycle: register, change permissions/owner/environment, retire. This is the JML analogy for machine identities, without necessarily using SCIM or HR processes to manage instances.

## 18. Auditing: Proving Enforcement, Not Merely Decisions

To investigate access and prove revocation SLAs, logs must capture **request, policy version, PDP result, PEP behavior, and evidence-source state**.

### Illustrative Record

~~~json
{
  "timestamp": "2026-11-23T09:04:11Z",
  "event_type": "policy_enforcement",
  "correlation_id": "req-731a",
  "subject_id": "usr-123",
  "session_ref": "hash-of-session-reference",
  "application": "crm-api",
  "action": "customer.export",
  "resource_type": "customer_dataset",
  "resource_id": "dataset-2026",
  "resource_scope": "tenant-A",
  "subject_lifecycle_version": 48,
  "policy_id": "crm.customer.export",
  "policy_version": 12,
  "decision": "deny",
  "enforcement_action": "blocked_before_export",
  "reason_code": "ROLE_REVOKED",
  "evidence_time": "2026-11-23T09:03:55Z"
}
~~~

This is a structural example, not a standard schema. **Never log access tokens, refresh tokens, session cookies, passwords, private keys, or full customer data.** Use appropriately processed session references, restrict log read access, protect integrity, and enforce retention per policy.

### Distinguishing Decision from Effect

A PDP "deny" log is insufficient if the app ignores it and writes data anyway. Observe additionally:

- **Enforcement outcome:** `blocked` / `allowed` / `challenge` / `obligation_applied`.
- **Resource effect:** were records modified, files released, or messages sent?
- **Policy/attribute version:** which state drove the decision?
- **Signal sources:** authenticity and observation timestamps.
- **Correlation ID:** linking JML events, requests, and target-app outcomes.

For sensitive operations, durable auditing or an outbox pattern may help minimize gaps between operation outcome and audit logs, depending on architecture requirements.

## 19. Operational Metrics: Measuring Continuity by Real Outcomes

| Metric | Definition | Meaning |
|---|---|---|
| **Enforcement coverage** | Share of sensitive endpoints/actions/resources enforced at checkpoints | Detects bypass paths |
| **Policy version consistency** | Count of PEPs/PDPs running stale policy versions past rollout bounds | Surfaces skewed rollouts |
| **Revocation latency** | From Mover/Leaver/revoke until APIs deny old rights | Measures effectiveness against residual access, p95/p99 |
| **Event-to-enforcement latency** | From posture/policy event until access points alter behavior | Measures speed of reaction to risk |
| **Stale-decision exposure** | Count of requests or duration of Permits relying on state past freshness limits | Measures cache and event-lag exposure |
| **Policy evaluation failure rate** | PDP errors, missing attributes, timeouts, indeterminate outcomes | Measures source stability and quality |
| **Obligation compliance rate** | Share of permits with obligations fully executed | Prevents PII exposure despite right PDP results |
| **Cross-scope deny coverage** | Share of wrong-tenant/wrong-action tests blocked | Measures real resource-level AuthZ |
| **False deny / false challenge** | Investigated blocks or challenges found erroneous | Balances security and UX |
| **Provisioning drift** | Divergence between desired and actual entitlements at targets | Surfaces SCIM errors and direct grants |
| **Orphaned privileged identity count** | Ownerless or no-longer-needed privileged principals/keys | Reduces residual access paths |

**Never treat "100% of requests answered by PDP" as sole proof.** PEPs might ignore denies, misapply obligations, or backends might leave open alternate paths to the same resource. End-to-end tests must verify real data outcomes.

## 20. Continuous Policy Enforcement Testing Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| E1 | Active user, right role, right action, matching tenant, fresh signals | Permit and execute within permitted scope |
| E2 | Same user calls action lacking role | Deny at backend/PEP |
| E3 | Right role, yet resource belongs to another tenant | Deny at object/record level |
| E4 | Unexpired JWT holds old role after Mover | Old permission denied within defined SLA |
| E5 | Leaver retains local application session | Access stops within offboarding SLA |
| E6 | JIT privilege just expired, WebSocket stays open | Next privileged action blocked / session constrained |
| E7 | PDP returns Permit requiring PII masking | PEP/backend masks; if unable to mask, do not return unprotected data |
| E8 | New policy version denies, one PEP caches old version | Events/TTLs/monitoring detect and block within defined window |
| E9 | Old grant event arrives after new revoke event | Out-of-order event does not restore permission |
| E10 | SCIM fails to remove grant on SaaS | Alert, retry/reconcile; do not mark complete |
| E11 | PDP times out on sensitive export | Fail closed per policy |
| E12 | Mandatory posture source lost | Never auto-treat unknown as compliant |
| E13 | Export job queued before user became Leaver, not yet run | Re-check rights before processing/releasing per policy |
| E14 | Payment rights change between check and commit | Do not update on stale state; check version/transaction |
| E15 | Token issued for API A sent to API B | Deny due to wrong audience |
| E16 | Valid workload identity, wrong resource scope | Deny despite valid mTLS |
| E17 | Frontend hides button, user calls API directly | API still denies if unauthorized |
| E18 | Resource has secondary path via worker/storage link | Secondary path also constrained by policy |
| E19 | Policy rollout causes false denies | Detected via audit/metrics, controlled rollback available |
| E20 | Old access token/credential after bot retires | Blocked at target service within SLA |

### Testing Must Observe Down to the Data Plane

In E4 or E5, do not just look for a "revoke succeeded" checkmark on an admin screen. Use authorized test principals/credentials to:

1. Record Mover/Leaver effective time and before/after permission state.
2. Replay a previously permitted request with the old session/token.
3. Confirm denial and **zero side effects or leaked data**.
4. Verify logs include subject, action, resource, policy version, and reason code.
5. Measure the last time a request succeeded and when denials stabilized.
6. Test secondary paths: local accounts, signed URLs, background jobs, API keys, and inherited rights.

Run tests within authorized environments and scopes, avoiding impacts to live data without an approved test plan.

## 21. Scenario Exercise: When Mover, Policies, and Export Jobs Collide

### Context

An enterprise runs IdP/SSO, IAM lifecycle, and SCIM managing users across CRM, Finance, and Data Lake. An API Gateway validates JWTs, while each backend runs a policy engine or queries a PDP. Report exports use a dedicated queue and worker.

**Timeline:**

- **08:45:** Employee Trang signs in, receiving a CRM access token valid until 10:45 with role `support_manager`.
- **09:00:** Trang transfers from Support to Finance per HRIS. Support rights lose validity, yet a direct export grant remains in CRM.
- **09:02:** IdP removes the Support group; SCIM dispatches an update to CRM that errors out and stays incomplete.
- **09:03:** New policy v12 requires a dedicated export permission and restricts to approved tenant data. PEP A loaded v12; PEP B still runs v11.
- **09:04:** Trang calls `POST /reports/export` through PEP B with the old JWT; a job is enqueued.
- **09:06:** Backend records policy deny with reason `ROLE_REVOKED`, yet the export worker holds a service permission able to read all tenants.
- **09:10:** Worker dequeues the job; data could be written to object storage and given a signed URL.
- **09:15:** Security detects drift between desired and actual rights; a v13 revocation event is broadcast across the system.
- **09:17:** An event arrives at PEP B after the v12 grant event due to network delay.

### Questions

1. Identify at least **five control points** where revoked permissions could be bypassed.
2. For the 09:04 request and 09:10 job, where should policies make decisions?
3. How should PEP B running v11 and out-of-order events be handled?
4. Distinguish **Trang's** rights from the **worker's** technical rights; why must the worker never legitimize requests from a user who lost rights?
5. Upon detecting the flaw, which sessions, grants, credentials, caches, and artifacts must be evaluated?
6. Propose testing methods and **three metrics** proving the issue will not recur.

### Suggested Solution

**1. Gaps:** JWT carries stale role; SCIM failure leaves direct grant; PEP B runs old policy; gateway/worker fail to enforce deny; queue holds jobs created pre-check; worker has overly broad service rights; signed URLs can allow downloads post-revocation; out-of-order events can restore permissions.

**2. Decision points:** API checks before enqueuing; worker re-checks **actor, action, resource scope, and effective time** before reading data, controlling artifact creation, and issuing download links. If work is designed to continue under an independent approval from another subject/owner, formal authorization is required—never rely on the service account role alone.

**3. Versions and events:** verify published policy versions, bound rollout windows, monitor PEP version skew, and invalidate caches. Events carry authoritative versions/epochs or effective times; never use **arrival order** as **effective order**. Run reconciliation to fix real state.

**4. Worker rights:** service identity holds only the read scope needed to execute valid jobs. It creates no new business rights for Trang. Carry actor/authorization context through the queue in a tamper-resistant, time-bounded way and re-verify it.

**5. Containment:** revoke the direct `customer.export` grant, inspect CRM sessions/tokens, block export actions if needed, invalidate stale grants/caches, handle pending/running jobs, inspect issued artifacts/signed URLs, review the worker service account, and check secondary access paths. Preserve audits and timelines.

**6. Tests/metrics:** replaying old tokens post-Mover must deny; worker picking up pre-revoke jobs must block before export; old grant events must not restore newly revoked rights; policy version drift is detected. Track **p95 revocation latency**, **policy version consistency**, and **count of jobs/artifacts created after actor loses rights**; optionally add obligation enforcement rate.

### Extension Exercise

A system requires ultra-low P99 latency while the PDP occasionally disconnects. Design distinct **cache keys, TTLs, version sources, and fallbacks** for two actions: viewing general announcements vs. exporting sensitive customer lists. Explain why a single cache/fail-open strategy fails to fit both.

## 22. Implementation Checklist and References

### Checklist

- [ ] Clear boundaries exist between **AuthN, AuthZ, policy decision, and enforcement**.
- [ ] Sensitive actions/resources and equivalent paths are inventoried: APIs, batch jobs, queues, databases, signed URLs, streams.
- [ ] Every policy specifies subject, action, resource, context, trusted attribute sources, and explicit version.
- [ ] RBAC combines with ABAC/relationships and SoD where needed; default deny when unauthorized.
- [ ] PEPs actually block before side effects and execute obligations like masking, auditing, and data caps.
- [ ] JML rights after Joiner/Mover/Leaver reflect in the data plane within SLA.
- [ ] JWTs, refresh tokens, local sessions, credentials, caches, and residual access paths are evaluated.
- [ ] Decision caches key on scope, action, policy/entitlement version, and TTL; invalidation/reconciliation exist.
- [ ] Late, duplicate, or out-of-order events cannot re-grant revoked permissions.
- [ ] Long connections, export jobs, queue consumers, and transactions have suitable checkpoints.
- [ ] Irreversible operations re-verify resource state near commit time; TOCTOU is addressed.
- [ ] Workloads/service accounts have dedicated principals, owners, and narrow rights; never serve as bypasses for expired user rights.
- [ ] Policy-as-code or equivalent workflow uses reviews, tests, rollouts, metrics, and controlled rollbacks.
- [ ] PDP/IdP/posture-source failures have risk-based fallbacks, never auto-allowing sensitive actions.
- [ ] Audits link JML event → PDP decision → PEP outcome → resource effect.
- [ ] Tests cover cross-tenant, wrong permissions, stale tokens, SCIM failures, policy drift, obligations, and async jobs.
- [ ] Owners are assigned for revocation latency, policy coverage, evaluation errors, and false denies.

### Key Terms

| Term | Explanation |
|---|---|
| **Continuous Policy Enforcement** | Applying and re-evaluating access controls at enforcement points as rights/context/policies change |
| **PEP** | Policy Enforcement Point: component blocking/permitting or applying obligations |
| **PDP** | Policy Decision Point: evaluates policy for requests |
| **PA** | Policy Administrator: manages establishing/terminating access paths in ZTA |
| **Policy-as-code** | Managing, testing, versioning, and releasing policies as controlled artifacts |
| **RBAC / ABAC** | Role-based permissions / attribute-, resource-, and context-based permissions |
| **JML** | Joiner–Mover–Leaver: lifecycle from onboarding through role transfer to departure |
| **SCIM** | Standard for user/group sync across systems; does not replace runtime enforcement |
| **Decision freshness** | Freshness of data and versions underlying a decision |
| **Revocation latency** | Time from revocation event until rights are truly unusable |
| **Obligation** | Condition a PEP/app must enforce alongside a Permit decision |
| **TOCTOU** | Gap between checking conditions and using a resource |
| **Fail closed** | Refusing an action when mandatory conditions cannot be verified |
| **Residual access** | Rights, sessions, tokens, or credentials still usable after authorization ended |

### Conceptual References

- **NIST SP 800-207 — Zero Trust Architecture:** roles of PE/PDP, PA, PEP, and access decisions free from implicit trust.
- **NIST SP 800-53 — Security and Privacy Controls:** AC, IA, AU, CM controls and rules related to enforcement and auditing.
- **NIST SP 800-63 — Digital Identity Guidelines:** identity proofing, authentication, assurance levels, and session management.
- **RFC 7643/RFC 7644 — SCIM:** user/group sync data model and protocol in IAM lifecycles.
- **OpenID Connect Core / OAuth 2.0:** distinguishing login identities, access tokens, and resource-server semantics.
- **OWASP API Security Top 10:** object-level/function-level authorization checks and API paths.
- **OPA/Rego, Cedar, and respective policy engine documentation:** reference for defining, testing, and deploying policies; never assume identical semantics across engines.

**Key takeaway:** Continuous policy enforcement does not stop at asking **"did the PDP return allow?"**—it must prove **"at the authorized time and scope, does the PEP ensure only legitimate actions occur, react promptly when rights or risks change, and prevent residual sessions/tokens/permissions from bypassing controls?"** That is the bridge linking **IdP, SSO, SCIM, RBAC/ABAC, JML lifecycles, and real resource protection** in Zero Trust IAM.
