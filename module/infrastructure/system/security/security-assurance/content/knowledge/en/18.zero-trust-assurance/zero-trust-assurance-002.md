# Verify Explicitly: Explicit Verification in Zero Trust Assurance

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the **Verify explicitly** principle and why trust must not be inferred solely from network location, device ownership, or a previous login.
2. Distinguish **authentication, authorization, identity proofing, device posture, session assurance, and continuous evaluation**; understand what each signal proves and its limitations.
3. Analyze access requests by **subject, resource, action, environment/context**, and business purpose.
4. Design a decision flow comprising **Policy Engine (PE), Policy Administrator (PA), and Policy Enforcement Point (PEP)** connected to identity, device, risk, and resource attributes.
5. Apply least privilege, deny by default, short-lived credentials, step-up authentication, and policy evaluation for both users and workloads.
6. Design verification for APIs, service-to-service, databases, admin planes, cloud resources, SaaS, and data access.
7. Evaluate evidence covering policies, identities, devices, enforcement, telemetry, negative tests, session revocation, and context changes.
8. Build a **risk–control–evidence mapping** and a positive/negative/failure test plan for a Java/Spring Boot architecture.
9. Assess design effectiveness, operating effectiveness, residual risk, and how to sustain Zero Trust assurance as systems change.

This lesson belongs to the **Zero Trust assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module aims to build evidence-based assessment showing that systems meet security objectives—from risks and security controls to testing, auditing, finding remediation, and continuous assurance. In Zero Trust, **Verify explicitly** is the principle requiring each access decision to rest on trustworthy identity, resource, action, and context, with verification proportional to risk. The assurance question is: **"How do we prove that access conditions are verified and enforced properly across every critical entry point?"**

## 2. What is Verify explicitly?

**Verify explicitly** means authenticating and authorizing based on relevant, verifiable signals before permitting access to a resource. Decisions do not rely merely on a request originating from an internal network, a company-owned device, or a previously logged-in user.

Signals may include:

- Subject identity: user, service account, workload, device, or partner.
- Authentication evidence: login method, MFA, hardware key, certificate, or workload credential.
- Current entitlements: role, group, entitlement, relationship, and purpose.
- Resource: data type, tenant, sensitivity, owner, and state.
- Action: read, update, export, approve, administer, sign, or delete.
- Context: time, location at an appropriate granularity, device, network path, session, and risk signals.
- Current status: whether credentials are revoked, devices are flagged compromised, or policies remain in force.
- Assurance level: reliability and freshness of each signal.

**Explicit verification does not mean forcing users to enter MFA on every operation.** It means the system evaluates permissions and access conditions for each request against policy, while applying step-up or additional checks when risk/context requires.

### 2.1. No implicit trust based on network location

A request from an internal subnet is not inherently safe. Attackers can compromise workstations, steal credentials/tokens, exploit over-privileged services, move laterally between workloads, or leverage breached VPNs/jump hosts.

Network location can still serve as **one context signal**, but it does not replace identity verification, authorization, and resource controls.

### 2.2. Verify explicitly is an evidence-backed decision

Example policy:

> Permit reconciliation employees to read transaction statuses in assigned tenants when identity and session are valid, the device meets the required baseline, access purpose is appropriate, and no severe risk signals exist. Exporting or approving large transactions requires dedicated permissions and strengthened verification.

This statement can be translated into **subject attributes, resource attributes, action, context, decision, and evidence** for testing.

## 3. Zero Trust is a resource-protection model

Zero Trust is not a single product, nor does it mean "trust nobody." It is a way of structuring architecture and controls so **access is not granted by default simply because a subject sits inside a network boundary**.

Common principles:

- Protect resources such as data, applications, workloads, services, and infrastructure.
- Explicitly authenticate and authorize before establishing access.
- Apply least privilege by resource, action, and time.
- Assume compromise may have occurred; limit blast radius and lateral movement.
- Incorporate multiple trustworthy signals into policy decisions.
- Monitor status and re-evaluate when context/risks change.
- Collect telemetry sufficient to inspect decisions and detect anomalies.

An implementation may use network segmentation, identity-aware proxies, mTLS, endpoint management, IAM, policy engines, and SIEM. However, **the presence of components does not prove the principles are enforced**. Assurance must prove requests are checked properly and policies cannot be bypassed.

## 4. Distinguishing authentication, authorization, and assurance

| Concept | Question | Examples | What it does not prove |
| --- | --- | --- | --- |
| **Identity proofing** | How was the identity initially established/verified? | Checking records when provisioning an account | Does not prove the current user is the rightful person |
| **Authentication** | Which user or workload is presenting credentials? | Passkey, certificate, token | Does not by itself prove permission to access every resource |
| **Authorization** | What may the subject do with which resource? | Permitted to read transactions in tenant A | Does not prove current credentials/devices remain safe |
| **Device posture** | Does the device meet required conditions? | OS patches, disk encryption, EDR status | Does not prove the device cannot be compromised |
| **Session assurance** | Does the current session have sufficient assurance and remain valid? | MFA freshness, session binding, expiry | Does not guarantee future requests remain safe |
| **Continuous evaluation** | Have access conditions changed requiring re-evaluation? | Token revocation, new risk signal, lost device | Does not mean every signal is instantaneous or infallible |

A valid token only proves conditions related to token issuance and validation. Applications must still verify **issuer, audience, expiry, signature, scope/claims, and resource-based authorization**.

## 5. Access decision model: subject, resource, action, context

| Component | Example attributes | Question |
| --- | --- | --- |
| **Subject** | user/workload ID, tenant, role, group, authentication method | Who is requesting? |
| **Resource** | resource ID, owner, tenant, classification, state | Which resource is requested? |
| **Action** | read, write, export, approve, delete, administer | What does the subject want to do? |
| **Context** | device posture, session age, time, risk, network, transaction value | Do current conditions permit it? |

The decision can be expressed as:

```text
Decision = Policy(
    Subject,
    Resource,
    Action,
    Context,
    CurrentPolicy,
    CurrentRisk
)
```

Outcomes are not limited to allow/deny. A policy engine may return Permit, Deny, Step-up, Challenge/Remediate, Limited access, or Indeterminate. When data is missing or a policy dependency fails, behavior must be clearly specified.

### 5.1. Attributes must have provenance and freshness

If policy relies on group membership, device compliance, or risk score, you must know the issuing source, who can modify it, update timing, integrity mechanisms, cache/replication delays, behavior when the source is unavailable, and how missing values are interpreted.

Do not default to **missing signal = safe**. Handling must rest on risk level and approved policy.

## 6. Policy Engine, Policy Administrator, and Policy Enforcement Point

In Zero Trust architectures, three logical roles are commonly distinguished:

- **Policy Engine (PE):** evaluates requests against policies and signals, returning permit, deny, or other conditional decisions.
- **Policy Administrator (PA):** establishes/orchestrates the access path based on the decision; may create, maintain, or terminate sessions/connections.
- **Policy Enforcement Point (PEP):** enforces decisions at the access point; unpermitted requests do not reach the resource.

Supporting components may provide identity, device data, threat intelligence, security analytics, PKI, and logging.

```mermaid
flowchart LR
    S["Subject / Workload"] --> PEP["Policy Enforcement Point"]
    PEP -->|"Access request + context"| PE["Policy Engine"]
    ID["Identity Provider / IAM"] --> PE
    DEV["Device Posture"] --> PE
    RISK["Threat / Risk Signals"] --> PE
    RES["Resource Attributes"] --> PE
    POL["Policy Registry"] --> PE
    PE -->|"Decision"| PA["Policy Administrator"]
    PA -->|"Configure / terminate access"| PEP
    PEP -->|"Permit only scoped request"| R["Protected Resource"]
    PEP --> LOG["Decision / Access Telemetry"]
    PE --> LOG
```

### 6.1. PEP must cover every entry point

An API with a PEP at the gateway can still be bypassed if the database, internal admin endpoints, worker queues, or object storage allow direct access.

Identify PEPs at appropriate points: API Gateway/ingress, service-to-service boundaries, application/service layer, database/data access layer, admin console/control plane, message broker/workers, object storage/download endpoints, and cloud management APIs.

Not every request needs the same PEP product, but **every critical access path must have enforcement equivalent to the protection objective**.

### 6.2. PDP/PE/PIP and naming conventions

Some architectures use the term **Policy Decision Point (PDP)** for the decision function and **Policy Information Point (PIP)** for attribute sources. In the PE/PA/PEP model, the policy engine typically aggregates information from supporting sources. Organizations may choose different layering; what matters is clearly delineating **who supplies signals, who decides, and who enforces**.

## 7. Verifying user identity

For human identities, verify:

1. Accounts are provisioned to the right person within valid HR/lifecycle processes.
2. Credentials are enrolled and protected at the appropriate assurance level.
3. MFA/strong authentication is applied per operation/risk.
4. Sessions/tokens carry valid issuer, audience, expiry, and claims.
5. Credentials or sessions are revoked when account/device/risk changes.
6. Authorization checks specific actions and resources.
7. Privileged access has approvals, time-bound access, and auditing.

### 7.1. MFA does not replace authorization

An employee signing in with a passkey and MFA may be strongly authenticated, yet still lack permission to view another tenant's customers, export the entire ledger, modify key policies, approve their own transactions, or read production secrets merely because they belong to the developer group.

Authentication assurance level only answers part of **how identity is proven**. Authorization still requires subject–resource–action–context.

### 7.2. Risk-based step-up

Policy examples might require:

- Reading a standard dashboard: valid session and baseline-compliant device.
- Exporting sensitive data: dedicated export permission, recent MFA, and approved purpose.
- Modifying KMS policies: privileged role, phishing-resistant authentication, approval, and short session.
- Transactions exceeding risk thresholds: additional verification or secondary approval.

Thresholds, freshness windows, and authentication levels must be determined by risk assessment; do not hard-code one number across all operations.

## 8. Verifying workloads and machine identities

Workloads are subjects too. A service account or pod is not trustworthy solely because it runs inside an internal cluster.

Verifiable attributes include: workload identity/subject URI, namespace/service/deployment/environment, certificate/key binding, image digest/provenance, runtime identity/permissions, service owner/purpose, credential expiry/rotation/revocation, and policies defining which resources the workload may call.

### 8.1. What does mTLS prove?

mTLS helps both sides authenticate each other's certificates and protects the transport channel. However, a valid certificate does not automatically grant permission to call all APIs; service identity does not replace end-user authorization; a compromised workload can still use valid credentials; an unrevoked certificate may still be accepted if trust paths have not updated.

Combine **workload identity + authorization policy + least privilege + telemetry + credential lifecycle**.

### 8.2. Delegation and confused deputy

When an API receives a user request and enqueues a job for a worker, the worker needs to know the original requester, delegated action, resource scope, job expiry, when permissions must be re-checked, and how to prevent the worker from exercising broader privileges than the requester.

Do not pass raw user access tokens straight into queues without evaluating exposure, replay, and delegation semantics. Use an integrity-protected job authorization context with clear scope and appropriate lifetime.

## 9. Device posture and endpoint context

Device posture is a set of signals regarding endpoint health, potentially including registered/managed status, OS version and patch status, disk encryption, EDR health, secure boot/hardware-backed keys where appropriate, screen lock, jailbreak/root detection, device certificates, and lost/stolen/quarantined status.

### 9.1. Posture is a signal, not an absolute safety certificate

A compliant device can still be compromised after its latest assessment. Conversely, a device failing to send telemetry due to a network outage is not necessarily under attack.

Policy should distinguish:

- **Compliant:** mandatory signals verified as passing.
- **Non-compliant:** evidence of failing baseline.
- **Unknown/stale:** missing or too old to make a reliable decision.
- **Compromised/quarantined:** high-risk signals requiring restriction or blocking.

Handling each state must depend on resource sensitivity and action risk.

### 9.2. Device attestation and data sources

Evaluate who issues posture, whether the device can spoof it, whether data has freshness, whether device identities can be cloned, and how revocation works when a device is lost. Do not put location or personal telemetry beyond necessity into policies/logging.

## 10. Resource-centric authorization and data access

Zero Trust centers on protecting the **resource**. A resource can be a transaction record/customer profile, dataset/table/bucket/object, API endpoint/business function, service account/secret/key/certificate, cloud control plane, source repository/CI artifact, admin console, or audit evidence.

A policy needs to specify resource owner and tenant, classification/sensitivity, purpose and allowed consumers, action-level permissions, context/approval requirements, data residency constraints if applicable, retention/lifecycle, and relationships to protect.

### 10.1. RBAC, ABAC, and relationship-based authorization

**RBAC** uses roles to group permissions, useful for stable responsibilities. **ABAC** evaluates subject/resource/action/environment attributes. **Relationship-based authorization** models relationships between subjects and resources.

They can be combined: role `RECONCILIATION_AGENT` permits viewing reconciliation status; ABAC restricts tenant and classification; relationship checks whether the employee is assigned the case; context requires a managed device and appropriate session; export actions require step-up and separate approval.

Broad roles like `ADMIN` should not replace resource-level policies.

## 11. Policy design: least privilege and deny by default

Policies must be specific enough to explain why a request was permitted.

Principles:

- **Default deny:** if no explicit allow rule matches, deny or return a policy-defined safe state.
- **Least privilege:** permit only needed resources/actions, within needed scope and duration.
- **Separation of duties:** conflicting actions cannot be completed by the same subject when required.
- **Time-bound access:** privileged access expires and revokes automatically.
- **Purpose limitation:** data is used only for permitted purposes.
- **Context-aware:** incorporate device/session/risk signals when valuable.
- **Explicit exceptions:** exceptions have an owner, rationale, scope, expiry, and evidence.
- **No hidden bypass:** admin/debug/support paths receive equivalent protection.

### 11.1. Avoiding overly broad or overly complex policies

Policies with hundreds of overlapping exceptions are hard to assess and prone to unintended permissions. Layer policies by resource/data class, maintain canonical policy IDs/versions, review rule overlap/shadowing/unreachable rules, test boundary/negative cases, document rationale/owners, and retire unused rules.

### 11.2. Deny and Indeterminate

If the policy engine cannot reach the identity provider or posture service, the system must define **fail closed or restricted mode** by risk. Do not let each microservice interpret dependency errors differently.

For sensitive operations, inability to verify mandatory conditions typically requires denial. For lower-risk operations, an approved, bounded, and monitored degraded mode may exist. Never use a blanket "fail open" across all resources.

## 12. Sessions, tokens, and continuous evaluation

An authenticated session is not an unlimited license.

Controls include risk-aligned token/session lifetimes, refresh token rotation/reuse detection, audience/issuer validation, scope/resource binding, session revocation/continuous access evaluation, step-up when context/actions change, idle timeout/absolute lifetime, client/device binding where appropriate, and revocation upon disabled accounts/compromised credentials/role changes.

### 12.1. Token claims do not replace runtime policy

A JWT can carry roles/scopes, yet permissions may change after token issuance. The system must define which claims are snapshots and how long they live; which changes require revocation/introspection/re-evaluation; what TTL the policy decision cache uses; how group/device posture changes are detected; whether tokens can be replayed from another device; and how verifiers update trust when signing keys rotate.

### 12.2. Continuous evaluation does not mean real-time evaluation of every attribute

Some systems re-evaluate on every request; others use event-driven revocation, session revalidation, or short-lived credentials. Crucially, **triggers, maximum acceptable latency, resource/action types, and behavior when updates fail** must be defined.

Triggers may include user disabled/team transfer, device lost/compromised, credential/certificate revoked, risk signal change, resource classification change, new policy version, or anomalous session behavior.

## 13. Context and risk signals: controlled use

Context can include time, network, device, transaction, threat intelligence, impossible travel, or behavioral analytics. Yet context is not absolute truth.

Evaluate each signal by source, integrity, freshness, coverage, confidence, purpose, privacy, fallback, and explainability.

### 13.1. Do not use a single opaque risk score for decisions

Risk scores can be helpful, but require understanding sources, weights, calibration, thresholds, drift, and false positives. For critical operations, policy should maintain **transparent minimum conditions** and explainability for why permit/deny/step-up occurred.

Do not use geographic location alone to conclude a user is an attacker; VPNs, roaming, and inaccurate geolocation data can cause false conclusions.

## 14. Policy lifecycle and Policy as Code

Policies need to be managed like versioned artifacts:

1. Identify risk scenarios and control objectives.
2. Author policy with clear subject/resource/action/context.
3. Review by owners and security/privacy/legal as relevant.
4. Run unit tests, integration tests, and negative tests.
5. Check for conflicts, shadowing, and unreachable rules.
6. Deploy per environment with controlled rollouts.
7. Monitor decision telemetry and false positives/negatives.
8. Review periodically, modify, or retire.
9. Retain approvals, versions, builds, and evidence.

### 14.1. Policy as Code

Policy-as-code enables version control/code review, automated tests/regression, policy diffs between releases, and reproducible evaluation with test fixtures. However, a policy file in Git does not prove production loaded the right version. **Runtime policy versions, deployment evidence, and enforcement point tests** are required.

### 14.2. Shadow evaluation

New policies can run in observation mode to compare decisions before enforcement. Shadow results are only evidence of simulated evaluation; they **do not prove PEPs enforce the new policy**. Separate shadow metrics from enforcement metrics, with rollout/rollback plans.

## 15. Example policy: who may export transaction data?

Conceptual YAML example:

```yaml
policy:
  id: "TRANSFER-EXPORT-VERIFIED"
  version: "v4"
  effect: "deny_by_default"
  request:
    subject:
      identity_type: "human"
      required_attributes:
        - "authenticated_subject_id"
        - "active_employment_status"
        - "assigned_tenant"
        - "reconciliation_role"
    resource:
      type: "transaction-report"
      required_attributes:
        - "tenant_id"
        - "classification"
        - "owner"
    action: "export"
  conditions:
    all:
      - "subject.assigned_tenant == resource.tenant_id"
      - "subject.reconciliation_role == true"
      - "subject.active_employment_status == true"
      - "context.device_posture == compliant"
      - "context.session_assurance >= approved_level"
      - "context.step_up_is_fresh == true"
      - "context.purpose == approved_reconciliation_purpose"
      - "resource.export_enabled == true"
  decision:
    permit: "only_approved_fields_and_rows"
    otherwise: "deny"
  evidence:
    log:
      - "subject_reference"
      - "resource_reference"
      - "action"
      - "policy_id"
      - "policy_version"
      - "decision"
      - "reason_code"
      - "decision_timestamp"
```

This is an **illustrative policy**, not the syntax of a specific policy engine. Attributes, thresholds, and conditions must match actual identity schemas, classifications, risk assessments, and business rules. Never log raw PII in decision logs.

## 16. Request evaluation flow

A request may flow through:

1. PEP receives the request and identifies subject/resource/action.
2. Authentication layer verifies credentials and tokens.
3. PIP/attribute sources supply identity, device, resource, and risk states.
4. Policy engine checks the policy version and decides.
5. If required, step-up or remediation is requested.
6. PA establishes/adjusts access permissions or sessions.
7. PEP enforces permit/deny at the boundary.
8. Resource layer continues enforcing required invariants, such as tenant scope.
9. Telemetry logs decisions and outcomes with minimal metadata.
10. Subsequent triggers can revoke sessions or re-evaluate.

```mermaid
sequenceDiagram
    participant U as User / Workload
    participant PEP as Enforcement Point
    participant ID as Identity / Credential
    participant PIP as Attribute Sources
    participant PE as Policy Engine
    participant PA as Policy Administrator
    participant R as Resource
    participant L as Audit / Telemetry
    U->>PEP: Request(resource, action)
    PEP->>ID: Verify credential / identity
    ID-->>PEP: Identity result
    PEP->>PIP: Obtain current attributes
    PIP-->>PEP: Device, role, risk, resource context
    PEP->>PE: Evaluate policy
    PE-->>PEP: Permit / Deny / Step-up
    alt Permit
        PE->>PA: Authorize scoped access
        PA->>PEP: Configure access
        PEP->>R: Forward scoped request
        R-->>PEP: Result
        PEP-->>U: Response
    else Deny or challenge
        PEP-->>U: Denied / step-up required
    end
    PE->>L: Decision and reason metadata
    PEP->>L: Enforcement result
```

Not every system needs a network connection established by a PA; this is a logical model. Enforcement can be implemented at gateways, sidecars, service middleware, or data layers.

## 17. Java/Spring Boot: enforcement at API and service layers

Hypothetical example: a Transfer API serves multiple tenants. Employees of tenant A may read only A's transactions. A request carrying a valid token yet passing tenant B must not get through.

### 17.1. Authorization context

```java
public record AccessRequest(
    String subjectId,
    String resourceType,
    String resourceId,
    String action,
    String tenantId,
    String purpose,
    String policyVersion
) {}

public enum AccessDecision {
    PERMIT,
    DENY,
    STEP_UP,
    INDETERMINATE
}

public record PolicyResult(
    AccessDecision decision,
    String reasonCode,
    String policyId,
    String policyVersion,
    Set<String> permittedFields
) {}
```

The records above are **illustrative models**, not built-in Spring Security types.

### 17.2. Never trust tenant from the client

```java
@Service
public class TransactionQueryService {
    private final PolicyDecisionService policy;
    private final TransactionRepository repository;

    public TransactionQueryService(
            PolicyDecisionService policy,
            TransactionRepository repository) {
        this.policy = policy;
        this.repository = repository;
    }

    public TransactionView getTransaction(
            AuthenticatedPrincipal principal,
            String transactionId,
            String requestedTenantId) {

        // Obtain the tenant bound to the principal from a trusted identity source.
        String assignedTenant = principal.assignedTenantId();

        // Do not let the client alter tenant scope.
        if (!assignedTenant.equals(requestedTenantId)) {
            throw new AccessDeniedException("Resource scope denied");
        }

        AccessRequest request = new AccessRequest(
            principal.subjectId(),
            "transaction",
            transactionId,
            "read",
            assignedTenant,
            "reconciliation",
            "current"
        );

        PolicyResult result = policy.evaluate(request);

        if (result.decision() != AccessDecision.PERMIT) {
            throw new AccessDeniedException("Policy denied");
        }

        // The query still enforces tenant binding at the data layer.
        return repository.findViewByIdAndTenantId(
                transactionId,
                assignedTenant,
                result.permittedFields())
            .orElseThrow(() -> new AccessDeniedException("Resource unavailable"));
    }
}
```

This is **pseudocode**. `AuthenticatedPrincipal`, `PolicyDecisionService`, and repository methods must be defined in the application. Real implementations need tenant/subject attributes from verified identity sources; policy versions from a registry; resource owners/tenants from records or trusted metadata; queries with tenant predicates at the data layer preventing IDOR/BOLA; no disclosure of resource existence when policy requires concealment; decision cache keys including subject/resource/action/context/policy version with suitable TTLs; fail-safe policy engine failure handling; and logs recording only opaque references and reason codes.

### 17.3. Spring Security alone does not create Zero Trust

Spring Security can provide authentication filters, authorization managers, and method security. However, configuring `authenticated()` only confirms a request has authentication—it does not prove the user is authorized to access a specific record, that tenant scope matches, device posture passes, purpose is valid, session remains appropriate, or decisions are re-evaluated when risk changes.

Check **object/resource-based authorization**, policy context, and enforcement at real boundaries.

## 18. Service-to-service and workload authorization

In microservices, avoid simply allowing "every pod in the cluster calls every service."

A request between two workloads must verify caller/target workload identity, action/API, resource/tenant scope, delegation context, certificate/token validity, audience, and runtime deployment identity.

### 18.1. mTLS + authorization

mTLS can authenticate that service A is connecting to service B. Subsequent policy must answer whether service A is permitted to call `POST /transfers/{id}/approve`, in which tenant, and on whose behalf.

If all services share one certificate or service account, identity granularity is low and blast radius is large. Assign separate identities per workload/service boundary, with matching lifecycles and permissions.

### 18.2. Queues and asynchronous jobs

- Producers are verified and authorized to create that job type.
- Messages are protected for integrity and anti-replay as needed.
- Jobs carry minimal scope and requester/delegation references.
- Consumers verify producer/job authenticity.
- Workers hold only necessary resource permissions.
- Permissions or approvals may need re-checking at execution time.
- DLQs, retries, and replays must not bypass authorization.

## 19. Privileged access and break-glass

Admin planes carry high impact and thus require privileged identities separate from regular accounts, strong MFA and short sessions, JIT access with rationale/duration, approvals or dual control, command/action-level audits, access reviews, and revocation when no longer needed.

### 19.1. Break-glass is not an unlimited bypass

An emergency may require special privileges, but must record trigger/incident ID and rationale; approver or approved emergency mechanism; subject, resource, actions, and expiry; action restrictions; telemetry/records; post-reviewer and review timing; and revocation plus verification after use.

If an emergency account lacks an owner, is untested, and triggers no alerts when used, it becomes an implicit trust path.

## 20. Evidence for Verify explicitly

| Claim | Evidence |
| --- | --- |
| User/workload identities are verified | IdP configuration, credential policies, token/cert validation tests |
| Every critical request is authorized | PEP coverage, API inventory, negative authorization tests |
| Resource scope/tenant is bound | Data model, query reviews, cross-tenant tests |
| Device/context is used per policy | Posture sources, freshness, decision traces, stale/unknown tests |
| Least privilege is enforced | IAM/policy exports, role mappings, access reviews |
| Privileged access is bounded | JIT records, approvals, expiry/revocation logs |
| Context changes trigger re-evaluation | Trigger tests, session revocation/step-up evidence |
| Correct policy version runs in production | Policy registry revisions, deployment/runtime versions |
| Deny/indeterminate are handled safely | Failure tests, timeout/outage tests |
| Bypass paths are controlled | Architecture/route inventories, direct-access tests |
| Decisions are explainable | Decision logs, reason codes, source references |
| PII in telemetry is minimized | Logging schema reviews, redaction tests, access policies |

### 20.1. Evidence quality

Each artifact needs an evidence ID and claim/control ID, service/environment/region/tenant/resource scope, build/config/policy version, source/collector and UTC timestamp, method/result, population/sample/coverage/exclusions, integrity/provenance, reviewer/owner, limitations, and next review trigger.

Evidence must be **relevant to the claim, properly scoped, and current**. Staging tests do not prove production; policy exports do not prove PEPs loaded the policy; dashboards do not prove all routes are protected.

## 21. Risk–control–evidence mapping

| Risk | Control objective | Control | Evidence |
| --- | --- | --- | --- |
| ZT-01: valid token accesses another tenant | Tenant-scoped resource authorization | Server-side scope + data-layer predicate | Cross-tenant negative tests, query reviews |
| ZT-02: lost device retains active session | Revoke/re-evaluate session | Device state signals, token revocation, session evaluation | Lost-device simulation, revocation traces |
| ZT-03: compromised workload moves laterally | Restrict service identity and actions | Workload identity, mTLS, service authorization | Certificate/identity tests, denied-call logs |
| ZT-04: admin privileges exist indefinitely | Time-bound privileged access | JIT, approval, expiry | JIT records, expiry/revocation tests |
| ZT-05: stale posture treated as compliant | Signals have freshness | Posture timestamp/TTL and stale policy | Stale-signal tests, decision traces |
| ZT-06: PE failure causes PEP fail-open | Do not grant access when unable to evaluate | Fail-safe policy and restricted mode | Policy outage/fault injection |
| ZT-07: PEP bypassed via direct path | Cover all entry points | Network/resource enforcement | Route inventories, direct-access tests |
| ZT-08: stale token claims after role change | Permissions update per risk | Short-lived tokens/revocation/introspection | Role-change and stale-token tests |
| ZT-09: uncontrolled policy drift | Governed policy versions | Policy as code, approval, runtime version | Git reviews, deployed revisions, drift alerts |
| ZT-10: break-glass becomes a backdoor | Bounded emergency access | JIT exceptions, alerts, post-reviews | Tabletop exercises, usage audits, expiry tests |
| ZT-11: spoofed context | Use only trusted attribute sources | Signed/trusted attribute sources | Source validation and tampering tests |
| ZT-12: decision logs expose personal data | Sufficient yet minimized evidence | Structured reason codes, redaction | Log inspections, privacy tests |

One control can mitigate multiple risks; one risk may require multiple controls. Keep canonical IDs and document dependencies, avoiding adding control counts as if coverage were complete.

## 22. Zero Trust testing: positive, negative, and failure

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| ZT-T01 | Valid user, right tenant, right resource/action | Permit within approved scope |
| ZT-T02 | Valid user token, but wrong tenant | Deny, no side effects |
| ZT-T03 | User holds role, but is not assigned resource | Deny |
| ZT-T04 | Token has wrong issuer/audience/signature or is expired | Authentication fails |
| ZT-T05 | Non-compliant device posture | Deny or restrict/step-up per policy |
| ZT-T06 | Stale/unknown device posture | Handled per policy; never assumed safe |
| ZT-T07 | Credential/session revoked | New requests rejected within defined latency |
| ZT-T08 | Role revoked after token issuance | Privileges do not persist past acceptable bounds |
| ZT-T09 | Service A calls API outside scope | Deny despite valid mTLS |
| ZT-T10 | Queue message tampered or replayed | Integrity/replay control detects or blocks |
| ZT-T11 | Policy Engine unavailable | Fail-safe/restricted mode per risk |
| ZT-T12 | PEP bypassed directly via alternate route | Blocked or equivalently enforced |
| ZT-T13 | Break-glass expires | Access does not continue |
| ZT-T14 | Context risk rises mid-session | Re-evaluate/step-up/revoke per trigger |
| ZT-T15 | Decision cache holds old policy version | Cache invalidation/versioning works |
| ZT-T16 | Resource classification changes | New policy enforced within defined time |
| ZT-T17 | Workload identity rotated | Legitimate service continues; old credentials rejected per policy |
| ZT-T18 | Decision log generated | Includes reason/source/version without leaking raw PII/tokens |
| ZT-T19 | Policy has conflicting rules or missing attributes | No unintended permits; tests/alerts present |
| ZT-T20 | Admin attempts unapproved policy change | Change blocked or detected per control |

### 22.1. Checking for zero side effects on deny

An API returning 403 after already enqueueing a job or writing an export file can still leak data. Negative tests must verify no transactions/jobs are created, no objects/caches are written, no data-bearing events are emitted, no resource metadata is disclosed outside policy, workers do not continue revoked jobs, and decision logs do not contain raw data.

### 22.2. Testing latency and consistency

Zero Trust can depend on multiple identity/posture/policy sources. Measure evaluation time, revocation/role-change/lost-device latency, cache TTL/invalidation, event propagation/retries, behavior during attribute source partitions, and consistency across regions/replicas.

Set SLOs and acceptable thresholds based on risk; do not claim "continuous" if re-evaluation has unmeasured latency.

## 23. Failure handling and resilience

| Failure | Risk | Behavior to define |
| --- | --- | --- |
| Identity Provider outage | Cannot verify new identities | Deny or restricted degraded mode |
| Policy Engine timeout | No trustworthy decision | Fail-safe for sensitive operations |
| Device posture unavailable | Insufficient context | Unknown state and handling policy |
| Delayed revocation event | Old credentials remain accepted | Short lifetimes, polling/introspection, or compensating controls |
| PEP unreachable | Resource could be bypassed | Network/resource boundaries prohibit direct access |
| Poisoned attribute source | Policy receives forged data | Integrity/source validation and alerts |
| Faulty policy deployment | Some PEPs run different versions | Version pinning, rollout/rollback, and drift detection |
| Clock skew | Wrong token/expiry validation | Clock health, bounded skew, and monitoring |
| Log pipeline outage | Loss of audit visibility | Protected buffering, alerts, and gap records |

Not every failure must halt the entire system. However, for sensitive actions, **inability to verify mandatory conditions must not turn into a default permit**.

## 24. Telemetry and audit: explaining decisions without leaking data

A useful decision event can record request/correlation ID, opaque subject/resource references, action, policy ID/version, decision/reason code, attribute source/freshness, PEP/service/environment, timestamp/latency, step-up outcome, enforcement result, and exception/break-glass reference.

Avoid logging raw access tokens, cookies, private keys, secrets, full payloads/PII, precise location or unnecessary device telemetry, and full queries/bodies when metadata suffices.

### 24.1. Decision logs alone do not prove enforcement

A Policy Engine may log `PERMIT`, yet the PEP might never receive the decision or another route might bypass it. Combine **decision telemetry + enforcement results + resource access evidence** to prove enforcement.

### 24.2. Protecting logs

Audit logs must have access controls, integrity, retention, monitoring, and gap detection. Personnel authorized to change policies should not be able to arbitrarily delete decision logs. When the log pipeline fails, alerts and methods to identify the missing-evidence window must exist.

## 25. Design effectiveness and operating effectiveness

### 25.1. Design effectiveness

Question: if the architecture operates as designed, can Verify explicitly prevent unauthorized access in critical scenarios?

Review resource inventory/trust boundaries, subject/workload identities, authentication/authorization separation, PE/PA/PEP coverage and bypass analysis, policy attributes/source integrity/freshness, least privilege/JIT/exception models, continuous evaluation triggers/latency, failure handling, telemetry/privacy, and negative test strategies.

### 25.2. Operating effectiveness

Question: are controls actually operating on the assessed build, policy version, environment, and period?

Evidence includes runtime policy versions and PEP deployment states, identity/device attribute health, access decisions/enforcement records, token/certificate revocation tests, role/access reviews and JIT records, negative tests across tenant/service boundaries, direct path/bypass assessments, policy drift/cache freshness/dependency outage records, incident findings/remediation/retests, and properly scoped vendor evidence.

### 25.3. Conclusion statuses

| Status | Meaning |
| --- | --- |
| **Designed** | Architecture/policies reviewed |
| **Implemented** | Code/config exists, insufficient runtime evidence |
| **Verified in scope** | Specified paths/resources/conditions tested |
| **Partial** | Some PEPs, services, or contexts not yet assessed |
| **Failed** | Policy-violating access path exists or enforcement fails |
| **Insufficient evidence** | Inadequate source/scope/freshness to conclude |
| **Accepted exception** | Risk owner accepted an exception with scope/expiry; does not mean control passes |

## 26. Case study: Zero Trust assurance for a money-transfer platform

### 26.1. Context

A Java/Spring Boot platform serves multiple businesses (tenants). Employees access a portal to reconcile transactions. Workloads include APIs, a report service, queue workers, and payment connectors.

Objectives: tenant A employees view only tenant A data; exports require dedicated permissions, suitable sessions, and baseline-compliant devices; workers execute only authorized jobs; admins changing policies require special privileges and auditing; when accounts or devices are compromised, permissions can be restricted/revoked.

### 26.2. Trust boundaries

```mermaid
flowchart LR
    U["Employee / Managed Device"] --> EDGE["Identity-aware Gateway / PEP"]
    EDGE --> API["Spring Boot API / PEP"]
    API --> PDP["Policy Decision Service"]
    PDP --> ID["Identity Provider"]
    PDP --> DEV["Device Posture"]
    PDP --> RISK["Risk / Threat Signals"]
    API --> DB[("Tenant-scoped Database")]
    API --> Q["Authorized Job Queue"]
    Q --> W["Worker / Workload Identity"]
    W --> PDP
    W --> PAY["Payment Provider"]
    API --> AUD["Decision + Enforcement Audit"]
    PDP --> AUD
```

### 26.3. Failure scenario

A tenant A employee holds a valid token. An endpoint accepts an additional query parameter `tenantId=B`; the repository looks up transactions by transaction ID without tenant binding. The gateway checks only the token and a generic role.

**Flaw:** authentication succeeded, but authorization did not bind the resource to the tenant. The request passed the gateway PEP yet lacked enforcement at the resource/data layer.

### 26.4. Investigation and remediation

1. Identify affected builds, routes, timeframes, and roles able to call the endpoint.
2. Measure successful requests, created jobs/exports, and accessed resources; distinguish confirmed from possible.
3. Disable/restrict the flawed route and preserve audit evidence.
4. Inspect other APIs, workers, searches, and exports sharing the repository/query.
5. Fix scope resolution from trusted identity/resource sources and bind queries to tenant.
6. Add policy decisions based on subject/resource/action/context.
7. Check object storage/downloads and async job authorization.
8. Retest cross-tenant, wrong resource, revoked sessions, and bypass routes.
9. Assess customer impact, obligations, and notifications if applicable.
10. Update the risk register, threat model, and assurance claims.

### 26.5. Evidence to close the finding

- Pull requests/code reviews for tenant-bound queries.
- Policy versions and owner approvals.
- Build digests deployed to production.
- Tests using tenant A's valid token against tenant B's resources.
- Direct route and worker path tests.
- Audit evidence for denied requests and absence of side effects.
- Access reviews and policy drift monitoring.
- Scope/limitations of logs prior to the fix.
- Independent retests and residual risk decisions.

Do not close the finding simply because a test request returned 403; confirm **the right token, right resource, right code path, and zero side effects**.

## 27. Phased rollout and migration

A risk-based roadmap can be used:

1. **Discover:** inventory users, workloads, devices, resources, data flows, and access paths.
2. **Prioritize:** select sensitive resources, admin planes, cross-tenant paths, and service identities.
3. **Instrument:** add identity/context/policy decision telemetry and define coverage.
4. **Enforce core controls:** resource authorization, MFA/strong auth, workload identities, and least privilege.
5. **Close bypass paths:** direct DB, legacy APIs, admin endpoints, object stores, and queues.
6. **Introduce continuous evaluation:** revocation, posture changes, short-lived credentials, and step-up.
7. **Automate policy lifecycle:** tests, reviews, versioning, deployments, and drift detection.
8. **Assure and improve:** retests, tabletops, independent assessments, metrics, and risk treatment.

### 27.1. Shadow mode and staged rollout

Begin by observing new decisions before enforcing, while comparing against existing policies, analyzing false allows/false denies, avoiding raw PII logging, having owners approve thresholds/exceptions, rolling out by resource/tenant/canary, ensuring rollbacks do not widen privileges, and measuring gaps between shadow decisions and actual enforcement.

## 28. Metrics: measuring coverage and effectiveness

| Metric | Meaning | Caveat |
| --- | --- | --- |
| Ratio of critical resources with owner/classification/policy | Resource governance coverage | Incomplete inventory skews the denominator |
| Ratio of access paths with PEP | Enforcement coverage | PEP existence does not guarantee correct blocking |
| Ratio of requests with subject/resource/action context | Decision input completeness | Attributes may be wrong/stale |
| Ratio of policies with owner/version/tests | Policy governance | Tested files do not prove production loaded them |
| Ratio of privileged access that is JIT/time-bound | Reduces standing privileges | Must verify actual expiry/revocation |
| Time from revocation to enforcement | Continuous evaluation effectiveness | Measure p50/p95 and bound by risk |
| Stale/unknown posture rate | Signal quality | Never coerce unknown into compliant |
| Deny rate by reason code | Understand policy behavior | High denies do not automatically mean safe |
| Bypass findings | Gaps in PEP coverage | Must inspect alternate paths |
| Policy drift/version mismatch | Runtime governance | Requires complete PEP inventory |
| Unauthorized KMS/data access | Least privilege effectiveness | Must triage false positives |
| Recurring incidents per access path | Remediation quality | Do not use zero reports as sole target |
| Evidence freshness | Is evidence still valid for build/context? | Fresh evidence with wrong scope remains weak |

A coverage metric can be defined as:

```text
PEP Coverage =
  Critical access paths with verified enforcement
  ------------------------------------------------
  Total inventoried critical access paths
```

The metric is meaningful only if **inventory is complete and "verified enforcement" has test evidence**. Do not count a gateway as covering databases/workers/object stores if those paths can be reached directly.

### 28.1. Do not optimize solely for deny rate

An increasing deny rate may mean tighter policy, or misconfiguration disrupting business operations. A high permit rate does not prove safety. Analyze reason codes, false positives/negatives, resource sensitivity, incident signals, and user impact.

## 29. Roles and responsibilities

| Role | Responsibility |
| --- | --- |
| **Security Architect** | Trust boundaries, Zero Trust architecture, policy design, and assurance claims |
| **Identity/IAM Owner** | User/workload identities, credential lifecycles, federation, and access governance |
| **Device Management Owner** | Posture signals, attestation, freshness, and device revocation |
| **Resource/Data Owner** | Classification, ownership, allowed purposes, and resource policies |
| **Application/Platform Engineering** | PEP enforcement, query scoping, service identities, and runtime integration |
| **Policy Owner** | Policy rationale, versions, reviews, tests, and exceptions |
| **SecOps/SOC** | Risk signals, telemetry, alerting, and incident response |
| **QA/AppSec/Assessor** | Negative/failure tests, bypass reviews, and evidence assessment |
| **Risk Owner** | Treatment/acceptance of residual risk within authority |
| **Internal Audit** | Independent assessment within scope |
| **Vendor/Cloud Owner** | Shared responsibility and provider evidence |

Do not let one team grant itself privileges, edit policies, enforce them, and approve its own evidence without proper separation/review.

## 30. Common pitfalls

| Pitfall | Consequence | Improvement |
| --- | --- | --- |
| Viewing Zero Trust as a product | Buying tools without resource policies or assurance | Start from risks, resources, and access paths |
| Trusting all internal network requests | Lateral movement and compromised devices | Verify identity/context and enforce per resource |
| MFA means access granted | Confusing authentication with authorization | Subject/resource/action-based policies |
| mTLS is enough for service authorization | Legitimate service calls APIs out of scope | Action/resource-level workload policies |
| PEP only at the gateway | Direct DB/worker/object paths bypass | Inventory and test all critical paths |
| ADMIN role for everything | Huge blast radius | JIT, least privilege, and separation of duties |
| Compliant device means absolute safety | Ignores stale/compromised states | Freshness, unknown state, and re-evaluation |
| Missing attributes treated as trusted | Policy fails open | Explicit unknown/indeterminate handling |
| Long-lived tokens with static claims | Role/device changes take effect too slowly | Short-lived tokens, revocation/introspection |
| Checking policy only at login | Sessions continue despite context changes | Request evaluation and event-driven rechecks |
| Policy as code is sufficient | Runtime may run a different version | Deployment/runtime version evidence |
| Shadow decisions treated as enforcement | Overstated reporting | Separate shadow telemetry from PEP results |
| 403 Deny means test passed | May have denied for another reason after side effects | Assert the right boundary and state changes |
| Fail open during PE outage | Loss of control during failures | Risk-based fail-safe/restricted mode |
| Over-collecting device/location data | Creates privacy risk | Data minimization and purpose limitation |
| No owner for exceptions | Temporary privileges last forever | Owner, scope, expiry, and reviews |
| Measuring only deny rate | Unaware of false denies/false permits | Combine coverage, quality, and impact |
| Ignoring async jobs | Workers exercise privileges beyond requester | Delegation context and reauthorization |
| Unreviewed break-glass | Becomes a backdoor | Alerts, expiry, and independent reviews |
| Not binding evidence to build/policy | Old tests reused for new versions | Provenance and versioned claims |

## 31. Verify explicitly checklist

- [ ] Are subjects, workloads, devices, resources, and access paths inventoried?
- [ ] Do resources have owners, classifications, tenants, and allowed purposes?
- [ ] Are authentication and authorization clearly separated?
- [ ] Does every critical request check subject, resource, action, and context?
- [ ] Do PEPs cover API, service, worker, data, admin, and storage paths?
- [ ] Are there no direct access paths bypassing enforcement?
- [ ] Do policies have versions, owners, rationale, tests, and approvals?
- [ ] Are default deny, least privilege, and separation of duties enforced?
- [ ] Do identity/device/risk attributes have provenance, integrity, and freshness?
- [ ] Do unknown/stale signals have defined handling behavior?
- [ ] Do user and workload identities have lifecycles, rotation, and revocation?
- [ ] Is mTLS combined with service/action/resource authorization?
- [ ] Is tenant/resource scope bound at the data layer?
- [ ] Do sessions/tokens have expiry, audience, issuer, and revocation semantics?
- [ ] Is step-up required for sensitive actions and privileged access?
- [ ] Does continuous evaluation have triggers and measurable latency limits?
- [ ] Do PE/IdP/PIP outages have fail-safe/restricted modes?
- [ ] Do async jobs/queues/DLQs have integrity, delegation, and replay controls?
- [ ] Does break-glass have owners, scope, expiry, alerts, and post-reviews?
- [ ] Do negative tests verify denial for the right reason with zero side effects?
- [ ] Are there tests for stale posture, revoked credentials, policy drift, and PEP bypasses?
- [ ] Does decision telemetry carry policy version/reason codes without leaking tokens/PII?
- [ ] Does runtime evidence match build, environment, region, and policy version?
- [ ] Do findings have owners, remediation, retests, and residual risk decisions?
- [ ] Do metrics have clear denominators/scopes reflecting true coverage?

Checklists aid design and assessment; they do not replace threat models, policy governance, or expert resource-specific inspection.

## 32. Practical exercises

**Exercise 1 — Verify explicitly.** An employee logs in with MFA from the internal VPN and opens another tenant's profile. Identify which signals were verified, which signals are missing, and what resource authorization and PEPs are needed.

**Exercise 2 — PE/PA/PEP.** Draw an architecture for mobile -> API -> database and explain attribute sources, decision point, enforcement points, and where evidence is recorded.

**Exercise 3 — Device posture.** A device is marked non-compliant after a session was created. Design triggers, acceptable latency, revocation/step-up, and tests.

**Exercise 4 — Workload identity.** Service A holds a valid mTLS certificate but calls an admin endpoint on service B. Build a policy and negative test proving identity does not equal permission.

**Exercise 5 — Stale tokens.** An employee transfers teams while their JWT still holds old roles. Propose short-lived tokens, introspection/revocation/caching, and assurance evidence.

**Exercise 6 — Policy outage.** The Policy Engine is unavailable for 5 minutes. Classify high/low-risk operations, specify fail-safe/degraded modes, alerts, and recovery tests.

**Exercise 7 — PEP bypass.** The gateway checks roles, yet workers can pull jobs directly from the broker. Diagram the attack path and propose producer identity, job integrity, delegation context, and worker authorization.

**Exercise 8 — Spring Boot BOLA.** An API takes transaction ID and tenant ID from the client. Write tests for valid user accessing the right record, cross-tenant user, non-existent resource, and zero side effects upon denial.

**Exercise 9 — Break-glass.** A DBA needs emergency access during a production outage. Design approval, scope, expiry, auditing, alerts, and post-event review.

**Exercise 10 — Evidence package.** Assemble a dossier for the claim "critical API routes enforce tenant-scoped authorization" including inventory, policy version, build, negative tests, runtime logs, and limitations.

**Exercise 11 — Context quality.** A device posture source sends an old timestamp alongside a compliant status. Define freshness policy, unknown state, and how to prevent fail-open.

**Exercise 12 — Metrics.** A dashboard reports 100% of API gateway routes have PEPs, yet databases, queues, and object stores have not been checked. Write an assurance assessment and propose a revised denominator.

**Exercise 13 — Shadow mode.** A new policy generates more denies than the old policy. Design rollout/canary, false positive analysis, enforcement readiness criteria, and non-widening rollback.

**Exercise 14 — Continuous evaluation.** Design a trigger matrix for user disabled, device lost, key revoked, elevated risk, resource classification changed, and policy version updated.

**Exercise 15 — Risk treatment.** A legacy service does not support the new workload identity. Draft a scoped exception with compensating controls, owner, expiry, and evidence required to accept residual risk.

## 33. Conclusion

**Verify explicitly** requires access decisions to be grounded in **trustworthy identity, resource, action, and context**, enforced at resource protection points and re-evaluated when key conditions change. Authentication, MFA, mTLS, device compliance, policy engines, or network segmentation can all contribute, but each component proves only part of a decision. Systems still need resource-level authorization, least privilege, bypass prevention, missing/stale signal handling, and safe behavior when dependencies fail.

In **SECURITY_SECURITY_ASSURANCE**, a credible conclusion must trace **risk -> resource/access path -> policy objective -> identity/context signals -> PE/PA/PEP enforcement -> negative/failure tests -> runtime evidence -> limitations -> remediation and residual risk**. Evidence must specify build, policy version, environment, route/resource scope, signal freshness, and untested paths. Whenever users, workloads, devices, resources, or threat contexts change, controls and evidence must be re-evaluated to maintain continuous assurance.
