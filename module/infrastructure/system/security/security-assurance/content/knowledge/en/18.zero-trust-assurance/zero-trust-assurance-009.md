# Policy Decision Point (PDP): Evidence-Backed Access Decision-Making in Zero Trust

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the **Policy Decision Point (PDP)** in **Zero Trust** architectures and distinguish it from **Policy Enforcement Point (PEP)**, **Policy Engine (PE)**, **Policy Administrator (PA)**, and policy information sources.
2. Identify signals needed for decisions across **identity, device, resource, action, context, risk, and session state**; assess signal quality, provenance, and freshness.
3. Design policies enforcing **least privilege**, **deny by default**, tenant isolation, object/field/action constraints, and **step-up authentication** conditions for sensitive access.
4. Describe the full chain **request -> attribute collection -> policy evaluation -> grant/deny/revoke -> PEP enforcement -> evidence logging and re-evaluation**.
5. Detect flaws including **PDP bypass**, policy conflicts, stale authorization, spoofed attributes, missing data-plane checks, and unapproved fail-open behaviors.
6. Structure **policy-as-code, versioning, reviews, rollouts, rollbacks, and auditing**; design safe operations when PDPs or signal sources experience outages.
7. Propose **security requirements, negative tests, assurance evidence, metrics, and remediation** to prove PDPs are effectively designed, implemented, and operated.

In the **SECURITY_SECURITY_ASSURANCE** module, students learn not only how to enable access controls, but how to **evaluate evidence** proving systems meet security objectives. The **Policy decision point** topic in the **Zero Trust assurance** chapter centers on the question: **Who is permitted to perform which action on which resource, under what circumstances, who actually enforces that decision, and what evidence proves no shortcuts exist?**

> **Core message:** PDP produces the **access decision**; PEP must **enforce the decision** across every relevant access path. A well-built PDP where APIs, batch jobs, or databases remain reachable without traversing a PEP **does not yet provide Zero Trust assurance**.

## 1. What is a Policy decision point?

A **Policy Decision Point (PDP)** is the logical component that makes or orchestrates **decisions on whether a subject may access a resource/perform an action** per relevant policies and signals.

In a common Zero Trust depiction following **NIST SP 800-207**, the PDP is a logical function comprising two components:

- **Policy Engine (PE):** evaluates signals/context and policies to decide granting, denying, or revoking access privileges.
- **Policy Administrator (PA):** orchestrates **establishing or terminating communication paths** and supplies corresponding control instructions to the **PEP** per the decision. Exact token/session/credential mechanics depend on implementation.

The **Policy Enforcement Point (PEP)** is responsible for **enabling, monitoring, or blocking actual flows** between subjects and resources. Other designs may use "PDP" solely for the **policy evaluation service** while treating PA as a separate orchestration layer; during assessment, **explicitly document the model used** rather than forcing every product into one diagram.

### 1.1. Ecosystem components

| Component | Question answered | Typical responsibilities |
|---|---|---|
| **Subject / principal** | Who is requesting? | Users, workloads, devices, or service identities |
| **Resource** | Which target is accessed? | APIs, records, objects, files, DB rows, secrets, functions |
| **Action** | What do they want to do? | Read, export, create, update, delete, approve, decrypt, administer |
| **PE / policy engine** | Given rules and context, what is the verdict? | Evaluation, policy combining, reasons/obligations |
| **PA / policy administrator** | How does the decision apply to sessions/connections? | Orchestrating establishment/termination, sessions/tokens per design |
| **PDP** | Overall access decision function | PE and potentially PA under NIST's model |
| **PEP** | Where is execution actually blocked/permitted? | Gateways, proxies, sidecars, service middleware, DB guards |
| **Policy Information Point (PIP)** | Where do attributes/context come from? | Directories, device posture, risk engines, asset/tenant metadata |
| **Identity Provider (IdP)** | How was the subject authenticated? | Identity proofs/authentication, claims, sessions, credentials |
| **Policy repository** | Which rule version is active? | Policy-as-code, approvals, releases, and provenance |
| **Telemetry / audit** | How was it decided and enforced? | Decision logs, enforcement events, anomalies, and evidence |

**PIP** is a familiar term in authorization architectures, not a mandatory component literally named "PIP" in every Zero Trust implementation. Signal sources can be distributed; what matters is **trustworthiness and ownership** of each signal.

### 1.2. Authentication does not replace authorization

A request involves:

- **Authentication (AuthN):** verifying the entity behind an identity or credential.
- **Authorization (AuthZ):** deciding whether that entity **is permitted to perform a specific action on a specific resource**.
- **Policy evaluation:** evaluating AuthZ against attributes, rules, and real state.
- **Enforcement:** blocking/permitting operations via PEPs and supplementary restrictions.

Successful MFA or a "managed" device **never automatically authorizes** exporting another tenant's data. Likewise, connections from internal networks **create no implicit privileges**. **Zero Trust** requires explicit verification and policy enforcement per relevant access, constraining standing privileges and tracking shifting context.

### 1.3. PDP is a logical component, not necessarily a single server

A PDP can be deployed:

- Centrally as a shared decision service.
- Inside each service/cell using a local policy engine receiving controlled policy distributions.
- In a hybrid model: central decision service for sensitive actions, policy snapshots for certain low-risk read paths.

What matters is not where the code runs, but **consistent decisions, version control, accurate attributes, and enforcement across every identified entry point**.

## 2. PDP–PEP architecture and decision flow

### 2.1. Conceptual diagram

~~~mermaid
flowchart TD
    S["Subject: user / workload"] --> PEP["PEP: gateway, service, proxy"]
    PEP -->|"Decision request"| PA["PDP: Policy Administrator / orchestration"]
    PA --> PE["Policy Engine"]
    PE --> PR["Approved policy repository"]
    PE --> PIP["Trusted context sources / PIP"]
    PIP --> IDP["IdP and identity state"]
    PIP --> DEV["Device posture / risk signals"]
    PIP --> META["Resource / tenant metadata"]
    PE -->|"Decision + reason + constraints"| PA
    PA -->|"Grant/deny/revoke/session control"| PEP
    PEP -->|"Enforced access if permitted"| R["Protected resource"]
    PA --> AUD["Decision audit"]
    PEP --> AUD
    AUD --> MON["Security monitoring + assurance"]
~~~

Simplified diagram. Architectures may have PEPs call the PE directly, PAs manage separate bindings, or policies evaluate at the edge/service. PE/PA functions may merge. **Do not infer from node placement that PA always sits ahead of PE on every request or that every decision mints a new token.**

### 2.2. Example access flow: exporting invoices

Assume the **InvoiceHub** platform serves multiple businesses (tenants). A finance employee of tenant A wants to export an invoice file containing customer data.

1. **Request:** client calls `POST /tenants/A/invoices/export` with a valid session/token.
2. **PEP validates context:** gateway verifies credentials; service validates tenant ID in path and target resource—never trusting a client-supplied `X-Tenant-ID` header.
3. **PDP collects signals:** subject roles, tenant membership, export permissions, authentication assurance level, grounded device posture, dataset sensitivity, time, and risk signals.
4. **PE evaluates policy:** is `invoice.export` allowed for that invoice set and tenant A? Is step-up or approval needed?
5. **PA/PEP acts:** PEP denies, prompts for additional verification, or allows within decided bounds.
6. **Data-plane execution:** export worker uses tenant A scope from verified context—never arbitrary request IDs alone.
7. **Evidence logging:** log decision ID, policy version, subject/resource/action references, timestamp, and outcome; log executed file/row scope.
8. **Re-evaluation:** if export rights are revoked before the job starts or re-checks apply, the workflow re-verifies per policy. Initial decisions do not grant permanent privileges.

### 2.3. Every decision has inputs and conditions

A logical model:

```text
Decision = Evaluate(
    verifiedSubject,
    normalizedAction,
    authoritativeResource,
    trustedContext,
    effectivePolicyVersion,
    decisionTime
)

Decision -> {
    effect,
    obligations,
    scopeConstraints,
    expiryOrReevaluationTrigger,
    policyVersion,
    reasonCode,
    decisionId
}
```

Fields like `effect`, `obligations`, or `reasonCode` are generic examples; actual representations depend on the policy engine. Systems may model **STEP_UP** as a challenge requirement outside `ALLOW`/`DENY`; not all PDPs emit a native step-up status code.

## 3. Input signals: identity, context, and trusted sources

**PDP quality depends on the quality of data it consumes.** A tight rule can still permit wrongly if user tenant, device state, or privileges come from spoofed or stale sources.

### 3.1. Attribute groups

| Attribute group | Examples | Sources to verify |
|---|---|---|
| **Subject** | Subject ID, service identity, groups, roles, tenant membership | Trusted IdP/directory or identity registry |
| **Authentication state** | MFA/step-up state, method, auth time | Verified session/token, authoritative IdP |
| **Device** | Managed status, compliance, health, certificate binding | Trusted device management/attestation |
| **Resource** | Resource ID, owner tenant, classification, sensitivity | Authoritative resource service/data catalog |
| **Action** | `read`, `export`, `approve`, `delete` | Server-normalized API/operation definitions |
| **Session** | Age, assurance, revocation state, bound client | Token/session authority |
| **Environment** | Time, location, network, workload identity | Evaluated sources, never client self-claims |
| **Risk** | Anomalies, threat intelligence, transaction risk | Provenance-backed risk engine/telemetry |
| **Policy** | Policy version, effective time, rule precedence | Approved policy repository and release pipeline |
| **Business state** | Approved invoice, closed payout, active hold | Business source of truth |

Location/network are **supplementary signals**, not proof a subject is trustworthy. IPs shift, proxies mask origins, and context can be spoofed. For workloads, verify **machine identities** instead of treating an IP as a service identity.

### 3.2. Signals require provenance and freshness

For each critical attribute, establish:

- **Source of truth:** which system issues it and who manages it?
- **Integrity/authenticity:** are signatures, transport, sessions, or attestations validated?
- **Subject/resource binding:** does the attribute bind to the right identity/resource without cross-substitution?
- **Timestamp/freshness:** when was it observed; is it fresh enough for the action?
- **Scope:** which tenant, environment, device, and session?
- **Failure state:** if the source times out or desynchronizes, which state applies?
- **Revocation:** when roles are revoked or devices fail compliance, how do PEPs receive updates?

For instance, `device_compliant=true` sent by the client is never trustworthy posture evidence. PDPs must obtain data from verified device-trust sources or bound attestations, honoring **validity windows and change conditions**.

### 3.3. Missing, wrong, or indeterminate signals

Distinguish:

| Situation | Meaning | Decision principle |
|---|---|---|
| **Verified true** | Attribute confirmed within scope | Usable in policy |
| **Verified false** | Trusted source confirms condition unmet | Deny per corresponding rule |
| **Unknown** | Insufficient information to verify | Never default to true |
| **Stale** | Signal may have outlived trust window | Refresh/block per policy |
| **Conflicting** | Two sources disagree | Apply designed source precedence, escalate |
| **Unavailable** | Source errors or times out | Risk-based degraded behavior, no silent allow |

Key point: **observing no risk does not prove absence of risk.** If a risk engine fails to respond, never assign `risk=low` just to let requests proceed.

### 3.4. Normalizing resources and actions

Policies must evaluate **the exact target object**:

- Does the tenant ID in the URL match the owning tenant of the database object?
- Is an invoice legitimately shared across users or organizations?
- Which files and data fields does `download` actually access?
- When a resource changes owner or state, does the prior decision remain valid?
- Can an async export job reuse expired permissions?

**BOLA/IDOR** happens when the gateway permits `invoice.read` while the service fails to verify the invoice ID belongs to the right subject/tenant. PDPs must rely on **authoritative resource metadata**, and PEPs must enforce at the appropriate object/record level.

## 4. Access policies: RBAC, ABAC, ReBAC, and deny by default

### 4.1. RBAC: role-based access

**Role-Based Access Control (RBAC)** ties permissions to roles. For example:

- `invoice_viewer` views invoices in assigned tenants.
- `invoice_exporter` requests exports within approved scope.
- `tenant_admin` manages users within their own tenant.

RBAC is readable, yet **roles alone cannot adjudicate specific objects**. Tenant A's `invoice_viewer` must never read tenant B's invoices.

### 4.2. ABAC: attribute-based access

**Attribute-Based Access Control (ABAC)** evaluates subject, resource, action, and environment attributes:

```text
permit invoice.export when:
    subject.role includes "invoice_exporter"
    AND subject.tenantId == resource.tenantId
    AND resource.classification in approvedExportClasses
    AND session.assurance >= policy.requiredAssurance
    AND device.posture == "verified-compliant"
    AND resource.exportHold == false
```

This is **pseudocode**, not a specific policy engine syntax. `classification` and `exportHold` must originate from authoritative sources. If users can supply `resource.tenantId`, equality provides no real protection.

### 4.3. ReBAC: relationship-based access

**Relationship-Based Access Control (ReBAC)** evaluates relationships between entities:

- User U is a member of tenant T.
- Invoice I belongs to tenant T.
- User U holds delegated read rights on invoice I.
- Team X owns document D.

ReBAC fits sharing/delegation well, yet requires inspecting **relationship graphs, update sources, revocation timing, and delegation bounds**. Expired or cross-tenant relationships must not keep granting access due to stale caches.

### 4.4. Combining rather than picking one model

Real systems typically combine:

1. **RBAC** determines baseline functional actions.
2. **ABAC** constrains by tenant, classification, device/risk, and business state.
3. **ReBAC** verifies ownership, membership, or delegation.
4. **Business invariants** prevent workflow violations even for broad roles.

For example, someone holding a finance approver role still **must not self-approve a payment they created** if separation of duties mandates two distinct individuals.

### 4.5. Implicit deny and precedence

**Default deny:** without a valid allow policy, access is denied. Define states clearly:

- **PERMIT / ALLOW:** permitted within verified scope and constraints.
- **DENY:** denied per rule.
- **NOT_APPLICABLE:** specific rule does not apply; never defaults to `PERMIT`.
- **INDETERMINATE / ERROR:** unable to evaluate reliably; never defaults to `PERMIT`.
- **CHALLENGE / STEP_UP:** workflow needs extra authentication, if modeled by the engine.

When multiple rules apply, choose and prove a **combining algorithm**—such as deny-overrides or an approved priority order. Never let two services interpret simultaneous permits and denies inconsistently.

### 4.6. Avoid overly broad decisions

`ALLOW invoice.read` **does not implicitly grant**:

- `invoice.export`.
- Reading the entire invoice table.
- Reading recipient details or other sensitive fields.
- Sending data to external partners.
- Reading invoices after tenant membership is revoked.

Policies should constrain **action, resource, tenant, purpose, fields, and time** as needed while balancing operational overhead and verifiability.

## 5. Decision lifecycle and re-evaluation

### 5.1. Initial decisions do not suffice for long sessions

Zero Trust stresses **continuously evaluating trust within appropriate bounds**. Calling a remote PDP for every byte of data is unnecessary, yet you must specify:

- Does a decision govern **one request**, one connection, or a session?
- Are time-bounded **scoped capabilities/tokens** issued?
- Which signal shifts force re-evaluation: roles, risk, devices, resource classification, incidents?
- When sessions revoke, when do PEPs learn and block?
- At which stages do streams, long exports, or batch jobs re-verify?
- When policy versions change, how are prior decisions handled?

**Continuous evaluation** is verifiable engineering of **decision points, triggers, and time bounds**, not a slogan about "checking constantly."

### 5.2. Common triggers

| Trigger | Risk | PDP/PEP action to consider |
|---|---|---|
| User role revoked | Stale privileges persist | Invalidate cache, re-evaluate, terminate session/operation if needed |
| Device loses compliance | Endpoint no longer trustworthy | Block sensitive actions or demand remediation |
| MFA/session assurance expires | Insufficient assurance for new operations | Require step-up or deny |
| Resource switches tenant/owner | Prior decision targets wrong scope | Re-evaluate ownership and action |
| Risk score spikes | Potential account takeover | Step-up, restrict, or revoke per policy |
| New policy released | Rules and obligations change | Retire old policy validity per rollout plan |
| Incident/compromise | Untrusted subject or secret | Contain, deny/revoke, monitor |
| Queued export starts post-delay | Permissions at submission may have changed | Recheck before reading and delivering files |

### 5.3. Step-up is a scoped action

For high-risk operations, policies can require **additional authentication**:

- Standard report viewing requires no extra prompt if conditions pass.
- Bulk personal data downloads demand stronger/fresher authentication.
- Changing payment beneficiaries requires re-verification and business authorization checks.

After step-up, **bind results to the exact subject, action, resource/scope, and timestamp**. Never treat MFA just completed for one function as an open ticket for all privileged operations.

### 5.4. Revocation and caching

Caching cuts latency yet risks retaining stale privileges. Cache entries should bind to:

```text
cacheKey = (
  verifiedPrincipalId,
  normalizedAction,
  authoritativeResourceId,
  tenantId,
  relevantContextFingerprint,
  effectivePolicyVersion,
  subjectPrivilegeEpoch
)

cacheEntry = {
  decision: "PERMIT" or "DENY",
  expiresAt: policyBoundedExpiry,
  sourceFreshness: checkedAt,
  constraints: approvedScope
}
```

This is an illustrative model, **not a foolproof cache key**. If membership or resource ownership changes without altering the cache key, PEPs can serve stale verdicts. Implement **bounded TTLs, invalidation/revocation, version/epoch markers, negative tests, and monitoring**. For sensitive actions, limit or avoid caching permits unless acceptable revocation times are proven.

## 6. PEP: a good decision does not mean complete enforcement

### 6.1. Complete mediation

**Complete mediation** requires every access path within protected scope to pass through proper permission checks. Multiple PEPs may operate:

- API gateway checking incoming requests and coarse policies.
- Application services enforcing **object-level/tenant authorization**.
- Database layer or row-level security where designed and supported.
- Worker/queue consumers checking job and resource scope.
- Object storage download gateways or signed URL issuance.
- Admin/debug interfaces and internal APIs.

One PEP at the gateway **is insufficient** if services expose direct internal endpoints, cron jobs, message handlers, over-privileged database service accounts, or presigned URLs skipping downloader checks post-issuance.

### 6.2. Bypasses and confused deputies

**Confused deputy** happens when a high-privileged service is tricked into acting on behalf of an unauthorized user.

Example:

1. User B holds access only in tenant B.
2. Exporter service can read all tenants.
3. API checks user "can export" without binding tenant to the dataset.
4. User B submits tenant A's invoice IDs.
5. Exporter reads tenant A data using service privileges.

Hence PEPs must enforce **the requester's authorization on the specific resource**, not just the exporter's technical privileges. Workload identity proves **who** the service is, not that the business request **is permitted**.

### 6.3. TOCTOU: checked then data changed

**Time of Check to Time of Use (TOCTOU)** is the gap between PDP decision and execution. Meanwhile:

- Role is revoked.
- Invoice changes owner.
- Export job executes an hour later.
- Payment approval status changes.
- Tenant goes on hold or suspended.

Mitigations include:

- Re-evaluating before sensitive execution.
- Checking invariants inside the same data-layer transaction.
- Using optimistic version checks or database constraints.
- Binding decisions to exact targets and contexts.
- Tracking expiry and canceling/terminating jobs when conditions fail.

### 6.4. Obligations must be enforced

A PDP may return execution obligations:

- Read only permitted fields.
- Export at most a capped record count or scope.
- Redact sensitive details.
- Mandatorily log an audit event.
- Require step-up or additional approval.
- Bound session and expiry.

If a PEP **cannot enforce a mandatory obligation**, it must never silently turn the decision into an unrestricted `ALLOW`. The PDP–PEP contract must specify **how unsupported obligations are represented, verified, and rejected**.

## 7. Threat model for PDP and decision paths

### 7.1. Attack scenarios

| Scenario | Root cause | Required controls |
|---|---|---|
| **Attribute spoofing** | Client asserts roles, tenant, device posture | Source authentication, server-side resolution |
| **Policy bypass** | Direct API/DB access skips PEP | Complete mediation, network/service access limits |
| **Policy tampering** | Attacker alters rules in repo or control plane | SoD, signed/approved rollouts, integrity checks |
| **Over-privileged PDP** | Decision service or PEP holds global admin rights | Least privilege and control/data plane separation |
| **Stale permit** | Cache not invalidated on revocation | Bounded TTLs, epochs, revocation events |
| **Cross-tenant authorization** | Resource tenant taken from client | Authoritative ownership, negative tests |
| **Confused deputy** | Over-privileged worker obeys user inputs | Propagated identity/context and resource authorization |
| **Fail-open** | PDP/PIP timeout defaults to allow | Explicit safe fallbacks and deny sensitive actions |
| **Policy conflict** | Conflicting rules, undefined precedence | Approved combining semantics and conflict tests |
| **Decision replay** | Token/decision reused on another object/action | Binding, expiry, audience, and nonces where fit |
| **Log tampering** | Admin deletes audits of unauthorized decisions | Protected logging, separation of duties |
| **PDP denial of service** | Flood of decision requests or slow PIPs | Rate limiting, isolation, capacity, bounded evaluation |
| **Wrong resource mapping** | IDOR, tenant mismatch, stale metadata | Canonical resource IDs and ownership validation |
| **Insecure emergency mode** | Unbounded or unaudited break-glass | Time-bound JIT access, approvals, and reviews |

### 7.2. Threat models must enumerate every trust boundary

~~~mermaid
flowchart LR
    C["Untrusted client"] --> GW["Gateway PEP"]
    GW --> APP["Application PEP"]
    APP --> DB[("Data store")]
    APP --> WRK["Export worker"]
    WRK --> OBJ[("Export storage")]
    GW --> PDP["PDP / policy service"]
    APP --> PDP
    PDP --> DIR["Directory / IdP"]
    PDP --> CTX["Device + risk signals"]
    PDP --> POL["Policy repository"]
    ADM["Privileged administrator"] --> POL
    WRK -. "Authorized job context" .-> PDP
~~~

For each link, identify: data provenance, connection identity and authentication, metadata edit rights, policy change rights, authorization context, PEP bypass potential, and available evidence.

### 7.3. Assessing blast radius if the PDP itself is compromised

If an attacker controls the PDP, forged decisions can open many resources. Limit blast radius by:

- Separating policy admin rights from PEP operations.
- Protecting control-plane identities, deployments, and policy artifacts.
- Partitioning policies by environment/cell/tenant where appropriate.
- Protecting logs independently from PDP admin accounts.
- Constraining grant and token scopes; PEPs still check basic invariants.
- Preparing rollback plans and revocations for impacted policy versions/tokens.
- Monitoring anomalies in permit rates, deny overrides, and policy edits.

Never rely entirely on one omnipotent PDP without analyzing **common-mode failures** and risk exposure.

## 8. Designing policies as testable requirements

### 8.1. Sample requirement set for InvoiceHub

| ID | Objective | Acceptance criterion |
|---|---|---|
| **PDP-01** | No default permissions | Without a valid permit rule, `DENY` |
| **PDP-02** | Tenant isolation | Tenant B subject cannot export tenant A invoices |
| **PDP-03** | Trustworthy resource binding | Tenant/owner sourced from source-of-truth, never client fields |
| **PDP-04** | Role and action scope | Read privilege never implies export/delete |
| **PDP-05** | Strong auth when needed | Sensitive export lacking fresh assurance blocks/challenges |
| **PDP-06** | Versioned policies | Every decision traces to effective policy version |
| **PDP-07** | Effective revocation | Permit caches/sessions expire within approved limits |
| **PDP-08** | Safe failure | PDP/PIP unavailable never creates unverified permits |
| **PDP-09** | Complete mediation | Gateway, services, workers, and export delivery all enforce |
| **PDP-10** | Obligations enforced | Unsupported mandatory obligations never yield unrestricted allow |
| **PDP-11** | Decision evidence | Decision ID captures outcome, reason, subject/resource/action refs, and time |
| **PDP-12** | Protected control plane | Policy changes have approval, auditing, negative access tests, and rollbacks |

These requirements are **educational templates**, not automatic compliance with any specific standard. Supplement every criterion with scope, owner, timing, test method, and evidence.

### 8.2. Traceability: from risk to evidence-backed decisions

~~~mermaid
flowchart TD
    OBJ["Data and tenant protection objective"] --> RISK["Risk scenario:<br/>cross-tenant export"]
    RISK --> REQ["Authorization requirement PDP-02"]
    REQ --> RULE["Approved policy / version"]
    RULE --> PE["Policy Engine decision"]
    PE --> PEP["PEP enforcement"]
    PEP --> TEST["Cross-tenant negative test"]
    TEST --> EV["Decision + execution evidence"]
    EV --> CL["Scoped assurance claim"]
    EV --> GAP["Finding / remediation / retest"]
    GAP --> RULE
~~~

### 8.3. Control categories

- **Preventive:** deny-by-default, object-level authorization, policy integrity, token scopes.
- **Detective:** decision monitoring, abnormal permits, unverified attributes, bypass detection.
- **Corrective:** revoking access, terminating sessions, rolling back policies, quarantining workloads, fixing PEPs.
- **Governance:** policy owners, change approvals, exceptions, risk assessments, periodic reviews.

A control on paper **is not operating effectiveness evidence**. Testing must demonstrate real requests reaching PEPs and getting blocked or permitted **within exact scope**.

## 9. Policy-as-code and sample configuration

### 9.1. Why version and review?

Policies become **executable code capable of granting access**. One small edit—such as dropping `resource.tenantId == subject.tenantId`—can expose data across all enterprises.

Policy-as-code helps:

- Establish a **reviewable and testable** rule version.
- Separate **approved** configurations from active runtime ones.
- Enforce quality gates: static analysis, policy unit tests, negative tests, and simulation.
- Deploy/roll back by change ID, artifact digest, and environment.
- Detect **policy drift** across PDPs or PEPs.
- Retain **decision rationales**, versions, and scopes for auditing.

Policy-as-code does not guarantee correctness alone. If policies read untrusted attributes or **PEPs skip enforcement**, systems remain bypassable.

### 9.2. Sample YAML policy profile

The following template is an **illustrative logical profile**, not official syntax of any authorization product. References must map to actual approved libraries and workflows.

~~~yaml
zeroTrustPolicy:
  id: ZT-INVOICE-EXPORT-PDP-01
  version: "3.2"
  status: approved-example
  systemId: INVOICEHUB-PRODUCTION

  ownership:
    businessOwnerRole: Invoice Data Owner
    policyOwnerRole: Access Governance Owner
    implementationOwnerRole: Platform Authorization Team
    riskOwnerRole: InvoiceHub Risk Owner

  protectedOperation:
    action: invoice.export
    resourceType: invoice-set
    dataClass: restricted
    enforcementPoints:
      - invoice-api
      - export-worker
      - export-download-gateway

  trustedSources:
    principal: verified-idp-and-membership-registry
    resourceOwner: invoice-database-source-of-truth
    authnContext: verified-session-authority
    devicePosture: approved-device-trust-service
    risk: approved-risk-signals

  decision:
    defaultEffect: DENY
    requiredConditions:
      - authenticated-subject
      - active-tenant-membership
      - export-role-granted
      - subject-tenant-matches-resource-tenant
      - resource-not-under-export-hold
      - session-assurance-fresh-enough
    onMissingCriticalAttribute: DENY_OR_CHALLENGE_BY_POLICY
    onPdpUnavailable: DENY_SENSITIVE_OPERATION
    combiningRuleReference: APPROVED-DENY-OVERRIDES-POLICY

  constraints:
    requireServerSideResourceResolution: true
    maximumExportScopeReference: DATA-EXPORT-LIMITS
    requiredAuditEvent: INVOICE-EXPORT-DECISION
    permittedFieldSetReference: EXPORT-FIELD-WHITELIST

  session:
    decisionLifetimeReference: SENSITIVE-EXPORT-TTL
    reevaluateBeforeExecution: true
    reevaluateBeforeDelivery: true
    revocationSignalReference: ROLE-AND-SESSION-REVOCATION

  assurance:
    requiredTests:
      - TEST-CROSS-TENANT-EXPORT-DENIED
      - TEST-REQUEST-ATTRIBUTE-SPOOFING-DENIED
      - TEST-READ-ROLE-CANNOT-EXPORT
      - TEST-MFA-STEPUP-REQUIRED
      - TEST-PDP-OUTAGE-DENIES-SENSITIVE
      - TEST-REVOKED-ROLE-BLOCKS-DELAYED-JOB
      - TEST-DIRECT-WORKER-BYPASS-BLOCKED
      - TEST-AUDIT-OBLIGATION-ENFORCED
    evidenceReferences:
      - EV-POLICY-VERSION-CHECK
      - EV-PDP-NEGATIVE-TEST-RESULTS
      - EV-EXPORT-PEP-DECISION-LOGS
    openFindings:
      - FIND-LEGACY-EXPORT-WORKER-RECHECK
~~~

**Interpretation:**

- `defaultEffect: DENY` states a requirement; it holds meaning only when the engine and PEP **actually enforce it**.
- `trustedSources` must be verified for provenance, freshness, and mapping.
- `enforcementPoints` lists the **population to check**, not proof they are already protected.
- `reevaluateBeforeDelivery` is needed if download happens long after file generation and policy demands active privileges.
- `DENY_OR_CHALLENGE_BY_POLICY` is an illustrative state name requiring deterministic conditional rules in implementation.
- Evidence IDs are references only, not the evidence itself.

### 9.3. Request/decision model

Example request normalized and verified by PEP:

```json
{
  "decisionRequestId": "REQ-12345",
  "subject": {
    "id": "u-104",
    "tenantId": "tenant-a",
    "roles": ["invoice_exporter"],
    "authnTime": "2026-11-28T02:01:00Z"
  },
  "resource": {
    "id": "invoice-batch-77",
    "tenantId": "tenant-a",
    "classification": "restricted"
  },
  "action": "invoice.export",
  "context": {
    "devicePosture": "verified-compliant",
    "risk": "low",
    "checkedAt": "2026-11-28T02:03:00Z"
  }
}
```

Example processed decision outcome:

```json
{
  "decisionId": "DEC-90871",
  "effect": "PERMIT",
  "policyVersion": "3.2",
  "resourceScope": {
    "tenantId": "tenant-a",
    "resourceId": "invoice-batch-77"
  },
  "mandatoryObligations": [
    "audit_export",
    "apply_field_whitelist",
    "recheck_before_delivery"
  ],
  "validUntil": "2026-11-28T02:08:00Z",
  "reasonCode": "INVOICE_EXPORT_CONDITIONS_MET"
}
```

All IDs, timestamps, and values above are **hypothetical illustrations**. In reality, PEPs must never trust `roles` or `tenantId` solely because they appear in client JSON. Context must be **server-side validated** from authoritative sources and results bound to the canonical object.

### 9.4. Policy execution pseudocode

```text
function decideAndEnforce(clientRequest, verifiedConnection):
    subject = resolveVerifiedSubject(verifiedConnection)
    target = loadAuthoritativeResource(clientRequest.resourceId)
    action = normalizeAllowedAction(clientRequest.operation)

    if subject is unknown or target is unknown or action is invalid:
        return denyAndAudit("UNVERIFIABLE_IDENTITY_RESOURCE_OR_ACTION")

    if not isTenantRelationPermitted(subject, target):
        return denyAndAudit("TENANT_SCOPE_MISMATCH")

    context = collectTrustedSignals(
        subject, target, action, requiredFreshnessFor(action)
    )
    if context.hasCriticalMissingOrStaleSignals:
        return safeFailureOrStepUpAsApprovedPolicyRequires()

    decision = evaluateApprovedPolicy(
        subject, target, action, context, effectivePolicyVersion()
    )

    if decision.effect != "PERMIT":
        return denyOrTriggerApprovedChallenge(decision)

    if not canEnforceAllMandatoryObligations(decision):
        return denyAndAudit("UNSUPPORTED_MANDATORY_OBLIGATION")

    result = executeUsingServerValidatedScope(
        subject, target, action, decision.constraints
    )
    auditDecisionAndActualEnforcement(decision, result)
    return result
```

This pseudocode **illustrates reasoning**, not a production-ready library. Real systems must handle errors/contention, concurrency, timeouts, TOCTOU, transaction boundaries, redaction, idempotency, and audit safety. **Never use a policy returning PERMIT to replace permission checks on the resource itself at execution time**.

## 10. Decision points for requests, sessions, and workloads

### 10.1. Three verification levels

| Level | Target | Example | Controls |
|---|---|---|---|
| **Session/connection** | May a channel open to a service? | Managed device connecting to private app | Identity, posture, session expiry |
| **Request/API operation** | May a specific action be called? | `invoice.export` vs. `invoice.read` | Action/role/context policy |
| **Object/data operation** | May specific records/fields be accessed? | Which tenant owns the invoice? | Resource ownership, field scope, and business invariants |

Permitting a connection to a service **does not implicitly authorize every endpoint or record inside**. Conversely, a request hitting the right endpoint can still violate **object/field/tenant** bounds.

### 10.2. Workload-to-workload Zero Trust

PDPs must also govern service identities and **machine workload** actions:

- mTLS or workload tokens authenticate service callers.
- Policies limit **which operations service A may invoke on service B**.
- Data services need **originating user context** when acting on a user's behalf.
- Batch jobs need job identities, scopes, TTLs, submitters, approvals, and **execution-time rechecks** where required.
- Pipelines, admin jobs, and backup processes need dedicated privileges, never abusing a generic "internal service" label.

For instance, an exporter permitted to read DB via machine identity **must not read every tenant for any user request**. Workload authorization and business authorization must work together.

### 10.3. Long-running and asynchronous operations

A job may be approved at 09:00 yet execute at 11:00. Meanwhile, permissions can change.

Proper designs specify:

1. Which permissions are checked at **submit**.
2. Which permissions are checked at **job start**.
3. Which permissions require ongoing checks while **reading data chunks**.
4. Which permissions are checked at **delivery/download**.
5. Whether **cancellation** fires when sessions/roles revoke.
6. How partial outputs are protected/deleted/retained.
7. Which logs prove **decision scope matched actual data scope**.

Never assume every job must abort instantly upon user logout; **obligations and business policies** govern continuation validity. Clear rules are essential, especially for sensitive data exports.

## 11. When PDP or signal sources are unavailable

### 11.1. Safe-failure design

PDPs can suffer network drops, crashes, overload, dependency timeouts, or faulty rollouts. PIPs can also fail to return needed attributes.

For every action, predefine:

- Is a **live online PDP decision** required or can a verified decision cache serve?
- Can the action **delay/queue** instead of executing immediately?
- Within what **duration and version** may caches serve?
- When critical attributes are missing, require **challenge/step-up** or deny?
- Are any emergency actions permitted, and who approves?
- How must PEPs report **indeterminate/error** states and record evidence?

### 11.2. Degraded behavior matrix

| Action | PDP/PIP failure | Potentially approvable behavior | Risks to verify |
|---|---|---|---|
| View public content | PDP unnecessary for public read | Continue per public-access policy | Is content truly public? |
| Read private data | Insufficient verification | Deny or use very short scoped cache if justified | Stale role/tenant membership |
| Export sensitive dataset | Missing signals or PDP unavailable | Deny/queue awaiting re-evaluation | Bulk data leakage |
| Change payment beneficiary | No fresh authorization | Deny/hold | Fraud and integrity |
| Admin login | IdP/step-up unavailable | Block, or separate emergency workflow per policy | Privilege escalation |
| Workload continues active session | PDP disconnected | Bounded continuation if freshness/revocation policies pass | Stale permits, session hijack |
| Audit/decision log pipeline failure | Loss of observability | Durable buffer or controlled halt per criticality | Silent loss of accountability |

**Fail-open/closed is never a single global switch.** Low-risk tasks may continue on validated data while sensitive tasks must fail closed. Outages must never permit **cross-tenant reads, MFA bypass, or skipped policy checks**.

### 11.3. Degraded modes must be tested

Test at minimum:

- PDP times out before returning a decision.
- PDP returns error/indeterminate.
- Policy repository holds a corrupted version.
- Device posture source returns no result.
- IdP revokes a role while event propagation lags.
- PEP holds an expired cached entry.
- Invalid or wrong-audience token/decision signature.
- Audit pipeline drops incoming events.
- Policy rolls back mid-execution of an export job.

Tests must prove **actual enforcement** and capture **degraded decisions/alerts**, not merely a timeout log line.

## 12. Distributed PDPs, caching, and resilience boundaries

### 12.1. Centralized, embedded, and hybrid

| Architecture | Strengths | Risks/trade-offs |
|---|---|---|
| **Centralized PDP** | Standardized policies, centralized decisions and audits | Latency, single-service outages, blast radius |
| **Embedded/local PE** | Low latency, higher network independence | Policy drift, version distribution, revocation lag |
| **Hybrid** | Balances sensitivity and availability | Complexity, ownership, conflict edge cases |

**"Using a single policy engine" does not guarantee policy consistency** if PEPs across systems pass differing attributes or certain paths skip the engine.

### 12.2. Verification points when distributing policies

- Do local PEs load the exact **approved policy artifact/digest**?
- Is signature or integrity protection enforced during distribution?
- Can instances running **stale or invalid policies** be detected/isolated?
- Is failure behavior safe when policy updates break mid-rollout?
- Do decision and enforcement logs record accurate policy versions?
- Can rollbacks happen without inadvertently re-enabling banned rules?
- When permissions revoke, within what bounds do local caches expire?

### 12.3. Availability must not trade away confidentiality and integrity

An HA PDP with many replicas can still fail together if all replicas:

- Depend on the same IdP/PIP and policy store.
- Share the same database/queue or secrets.
- Receive the same faulty policy in a single rollout.
- Share admin credentials capable of altering rules environment-wide.
- Lack independent audits or health monitoring for decision correctness.

Evaluating **common-mode failures and blast radius** matters just as much as decision API uptime.

## 13. Change management, accountability, and exceptions

### 13.1. Policy lifecycle

~~~mermaid
flowchart TD
    A["Risk / requirement / policy proposal"] --> B["Policy authoring and versioning"]
    B --> C["Review: security, business, data owner"]
    C --> D["Static analysis + unit/negative tests"]
    D --> E["Approved release artifact"]
    E --> F["Canary / staged deployment"]
    F --> G["Effective policy + PEP verification"]
    G --> H["Decision telemetry / drift detection"]
    H --> I{"Incident, change or policy gap?"}
    I -- "Yes" --> J["Rollback / remediation / retest"]
    J --> B
    I -- "No" --> K["Periodic policy and access review"]
    K --> A
~~~

### 13.2. Change governance

A change record requires:

1. **Policy ID/version**, system scope, tenants, resources, and actions.
2. Risk scenarios, requirement IDs, and change rationale.
3. Proposer, reviewers, and authorized approvers.
4. Diff between old/new policies and **impact on permit/deny populations**.
5. Unit/negative/integration tests, including requests **that must be denied**.
6. Staged rollout plan, monitoring, rollback, and safe kill switch.
7. Effective policy evidence across each PDP/PEP or environment.
8. Monitoring results and remaining exceptions/gaps.

In particular, any policy change causing a **spike in permits** must be analyzed by action/tenant/resource rather than assumed to be a UX improvement.

### 13.3. Division of responsibilities

| Role | Responsibility |
|---|---|
| **Business/data owner** | Define which operations and data may be accessed |
| **Security architect** | Threat models, Zero Trust principles, and policy requirements |
| **Access governance owner** | Approve RBAC/ABAC/ReBAC models and policy modification rights |
| **PDP/policy-engine owner** | Design, implement, distribute rules, and ensure correctness |
| **PEP/application owner** | Enforce at APIs/objects/jobs, enforce obligations, prevent bypasses |
| **IdP/device/risk source owner** | Supply accurate attributes with freshness and revocation |
| **Platform/SRE** | Capacity, availability, observability, and failure handling |
| **Risk owner** | Handle/approve exceptions within real authority |
| **Security assurance / QA** | Build tests, assess evidence, scope, and findings |
| **Internal audit** | Independent assessment within assigned scope |

### 13.4. Illustrative RACI

**R**: Responsible; **A**: Accountable; **C**: Consulted; **I**: Informed.

| Activity | Data owner | Security/governance | PDP team | PEP team | Assurance |
|---|---|---|---|---|---|
| Define data/business access rules | **A/R** | C | C | C | I |
| Design rules and combining logic | C | **A** | **R** | C | C |
| Version and deploy policies | I | C | **A/R** | R | C |
| Enforce resource/object access | C | C | C | **A/R** | C |
| Verify signal provenance/freshness | C | **A** on standards | R | R | C |
| Independent testing and audit evidence | C | C | C | C | **A/R** |

For risk acceptance, require **genuine risk approval authority**—never assume someone authorized to merge policies is also authorized to waive authorization checks.

### 13.5. Emergency/break-glass

Emergencies may require out-of-band access, provided there are:

- Dedicated identities and appropriate authentication.
- Minimal scope, time bounds, and rationale.
- Independent approval or review per risk tier.
- Logs and alerts reconcilable independently.
- Automated provisioning/revocation controls where appropriate.
- Post-event reviews of accessed data, changes, and residual permissions.

**Break-glass is never "allow all when PDP is down."** An untestable or unbounded emergency path is not a trustworthy resilience measure.

## 14. Testing PDP/PEP across design, implementation, and operations

### 14.1. Three assurance layers

| Layer | Question | Evidence |
|---|---|---|
| **Design effectiveness** | Does the policy model satisfy risk/least privilege/tenant isolation? | Threat model, architecture, policy standard, design reviews |
| **Implementation** | Are PDP, PIP, PEP, identities, and data layers configured as designed? | Effective policies, deployments, source configs, PEP inventories |
| **Operating effectiveness** | Were decisions accurate, enforced, and revoked when needed during the period? | Request traces, negative tests, revocation runs, audit samples |
| **Completeness** | Which access paths and populations were tested? | API/worker/data path enumeration, access logs, inventories |
| **Evidence integrity** | Are logs, change records, and test results trustworthy? | Protected audits, SoD, version/correlation, access reviews |

A diagram showing a PEP does not prove every request hits that PEP. A PE returning `PERMIT` does not prove **constraints were enforced**.

### 14.2. Test matrix

| Test | Expected behavior | Evidence |
|---|---|---|
| User has read but not export | `DENY` export | Decision logs, API response, and zero generated files |
| Tenant B user reads invoice A | `DENY` even with swapped invoice ID | Decision + DB/object access test |
| Client spoofs device compliant | Forged claim ignored | Verified signal provenance and rejection |
| MFA insufficiently fresh | Challenge/deny; no export pre-step-up | Session events and actual export state |
| Resource changes owner between check and action | Operation blocked against wrong owner | Version/transaction assertions |
| PDP timeout | Safe failure per policy | Fault injection, PEP responses, audits |
| PIP/role lookup timeout | Unknown; no silent permit | Degraded status + control tests |
| Role revoked while export sits in queue | Job re-evaluated/canceled per policy | Revocation timings and job logs |
| Export worker invoked directly | Cannot bypass enforcement | Network/identity authorization tests |
| Decision carries mandatory redaction | Output redacted or rejected | Safe test export file inspection |
| Old policy version in one replica | Alert/drift; wrong policy blocked | Version reconciliation/rollout evidence |
| Admin edits policy without approval | Blocked or detected, rolled back | SoD/access negative tests and change audits |
| Audit pipeline drops events | Degraded/alerted, control response | Logging health and synthetic failure tests |

Tests must record **expected and actual**, environment/version, scope, subject/resource references, and PASS/FAIL rationale. Never test against real data outside authorized boundaries.

### 14.3. Gherkin: key scenarios

```gherkin
Feature: Zero Trust PDP and PEP access assurance

  Scenario: A valid login does not authorize a foreign tenant record
    Given user U1 is authenticated for tenant T1
    And invoice I2 is owned by tenant T2
    When U1 requests invoice I2 through the application
    Then the relevant PEP must deny the object access
    And the decision and enforcement outcomes must be auditable

  Scenario: A read privilege cannot be reused for export
    Given user U2 is allowed to read invoices in tenant T1
    And U2 has no invoice.export permission
    When U2 requests a bulk invoice export
    Then the export must be denied
    And no asynchronous export job may be started for the request

  Scenario: Spoofed tenant or device attributes cannot grant access
    Given user U3 has no valid membership in tenant T2
    When U3 submits client-controlled tenant and compliance headers
    Then the PDP must rely on verified authoritative attributes
    And the request must not obtain tenant T2 access

  Scenario: A sensitive export requires fresh assurance
    Given user U4 has an authenticated session
    And the authentication assurance is too old for sensitive export
    When U4 requests restricted invoice export
    Then the workflow must challenge or deny according to policy
    And no restricted file may be delivered before required checks pass

  Scenario: Missing critical PIP data does not become permission
    Given a resource owner attribute is required to decide access
    And the authoritative resource metadata source times out
    When an access decision is requested
    Then the decision must not become an unverified permit
    And a degraded or indeterminate condition must be recorded

  Scenario: A revoked role stops a delayed export
    Given U5 submitted an export while authorized
    And the export worker has not yet started
    And U5's export privilege has been revoked
    When the worker attempts to execute the job
    Then the required authorization recheck must fail
    And the worker must not deliver restricted data

  Scenario: A direct worker invocation cannot bypass PDP enforcement
    Given an export worker can read restricted records
    And caller W6 lacks valid export authority
    When W6 invokes the worker outside the public API gateway
    Then the worker must reject the operation
    And no protected dataset may be exported

  Scenario: Mandatory policy obligations must be enforced
    Given a policy permits export only with field redaction and audit
    And the export component cannot apply the required redaction
    When an otherwise authorized export is attempted
    Then the export must not proceed without the mandatory obligation
    And the failure must be recorded

  Scenario: PDP outage does not grant sensitive access
    Given sensitive payment changes require a live policy decision
    And the PDP service is unavailable
    When a subject requests a beneficiary change
    Then the change must not be committed
    And the PEP must report the approved degraded outcome

  Scenario: Policy rollout does not silently retain an older version
    Given policy version V2 revokes a previously permitted export
    And one PDP instance still runs version V1
    When the deployment verification process runs
    Then it must identify the version mismatch
    And the instance must follow the approved containment policy
```

Scenarios are **test requirements**, not proof of successful execution. Concluding `PASS` requires runner logs, code/test references, environment, timeframe, actual resource states, policy versions, and protected reports.

### 14.4. Testing attribute quality and policy conflicts

Additional scenarios:

1. Role recently revoked while token remains unexpired.
2. Resource owner changed; decision cache uninvalidated.
3. Token carries valid signature yet **audience/scope** does not target the called resource.
4. Subject holds two roles—one permit, one deny; combining rule must stay consistent.
5. Policy has no matching rule; implicit deny must take effect.
6. PIP returns unknown while a secondary source returns stale data.
7. Client submits `risk=low`; service must ignore the self-claim.
8. Policy engine returns evaluation error; PEP must not treat it as allow.
9. Obligation requires auditing while audit sink fails; system must follow safe-failure policy.
10. An already-permitted connection must not freely access other objects.

### 14.5. Testing goes beyond unit tests

A unit test on a rule can pass while production fails because:

- Gateway skips calling PDP for a new route.
- Service calls PDP yet passes the **wrong action**.
- DB mapping pulls tenant from a client parameter.
- PEP checks only on request submission; workers skip checks at runtime.
- Local policy version differs from the approved release.
- Direct admin endpoint skips authorization middleware.
- Over-privileged database service account is exploited via confused deputy.

Therefore run **integration, end-to-end, runtime/config reviews, negative, and failure-path tests**. Testing one API route is insufficient while other ingress/egress paths share the risk scenario.

## 15. Audit evidence and protecting data in decision logs

### 15.1. A useful decision record

Include metadata:

- Decision/request ID linking to PEP/action logs.
- Verified subject/workload reference; **no full PII needed**.
- Safe resource ID/reference; tenant scope.
- Normalized action.
- Policy ID/version and rule/combining outcome.
- Context source versions/freshness or hashes/references as needed.
- Request, evaluation, expiry/re-evaluation timestamps.
- Decision effect and reason code.
- Required obligations/constraints and enforcement status.
- PDP/PEP instance, release, and environment.
- Error/unknown/degraded status and exception reference if applicable.

**Never dump access tokens, passwords, private keys, raw personal data, or full resource contents into logs for "evidence."** Evidence requires access controls, integrity/retention, and logging health checks.

### 15.2. Correlating decisions with actual enforcement

An ideal evidence chain:

```text
Request REQ-12345
  -> PEP invoice-api route invoice.export
  -> PDP decision DEC-90871 (policy 3.2, PERMIT, tenant A)
  -> PEP applies field-scope and audit obligations
  -> Export job JOB-771 created with tenant A scope
  -> Worker rechecks decision before processing
  -> Output FILE-120 contains only approved fields
  -> Download gateway confirms authorized recipient
  -> Outcome recorded in protected audit store
```

With only `DEC-90871 PERMIT` and no job/output/delivery evidence, an auditor **cannot conclude data bounds were enforced**. If policy returns `DENY` yet data access logs show DB still returned rows, that is a **critical enforcement failure**.

### 15.3. Evidence matrix

| Assurance question | Suggested evidence | Limitations to disclose |
|---|---|---|
| Does policy match goals? | Requirements, threat model, policy reviews | Does not prove implementation |
| Is the right policy version active? | Signed artifacts, deployments, effective configs | Other PEPs might still lag |
| Are signals trustworthy? | IdP/PIP configs, provenance tests | Signals may be stale or mis-mapped |
| Do PEPs guard every path? | Endpoint/worker inventories and bypass tests | Unscanned legacy/third-party paths |
| Are DENY requests truly blocked? | PDP+PEP logs, negative tests, actual DB/file states | Limited to tested environments/scopes |
| Is revocation effective? | Revocation drills, cache invalidation/TTL | Uncovered workload/session scopes |
| Are outages handled safely? | Fault injections, degraded logs, and alerts | Does not represent all concurrent failures |
| Are audits tamper-resistant? | IAM/SoD, log integrity, and access reviews | Vendor log limitations |
| Did controls operate over the period? | Production samples, change/incident records | Sample size and window must be disclosed |

### 15.4. Never make assurance claims broader than evidence

Example of an accurately scoped claim:

> **Claim:** In the assessed InvoiceHub production deployment, `invoice.export` requests via Invoice API and Export Worker enforced authorization under policy version 3.2; cross-tenant access attempts were evaluated and denied per requirements.
>
> **Argument:** PEPs resolve subject/resource/tenant from verified sources; PDP evaluates role, tenant, and assurance; workers re-verify pre-export; audits correlate decisions and outputs.
>
> **Evidence:** Policy artifacts, effective configs, identity/resource mappings, cross-tenant negative tests, worker execution logs, and protected audit records.
>
> **Limitations:** Legacy support export paths and one vendor download link were not fully assessed; no conclusion is made that the entire system is immune to all bypasses.

**True Zero Trust assurance** states explicitly what was tested and where evidence is missing, tracking findings and remediation plans.

## 16. Measuring PDP effectiveness and continuous assurance

### 16.1. Metrics to use

| Metric | Meaning | Caveats/warnings |
|---|---|---|
| **PEP coverage** | Ratio of in-scope access paths with verified enforcement | Denominator must include APIs, workers, storage, admin, legacy |
| **Decision trace coverage** | Requests correlating PDP decision <-> PEP actual outcome | Logged success does not prove right action |
| **Policy version consistency** | PDPs/PEPs running approved policies | Digests may match while context mappings differ |
| **Stale decision rate** | Rate of expired or wrong-version cached decisions used | Weak detection yields falsely good numbers |
| **Revocation latency** | Time from privilege revocation until enforcement blocks access | Define exact start/end markers |
| **Missing critical attributes** | Decisions missing required inputs | Never turn into silent permits |
| **Denied request rate** | Denial frequency by action/tenant | High denies are not automatically good |
| **Permit anomalies** | Unusual permit spikes by user/action/policy version | Correlate with rollouts and real business flows |
| **Policy conflict rate** | Conflicting/indeterminate rule evaluations | Separate not-applicable rules from bugs |
| **Decision latency/availability** | Does PDP meet deadlines? | High uptime does not prove correctness |
| **Fallback/degraded use** | Cache/break-glass uses due to outages | Each fallback needs scope and expiry |
| **Open authorization findings** | Open gaps and retest status | Exceptions never count as `PASS` |

### 16.2. Coverage calculation example

Suppose an independent inventory confirms **40 access paths** needing PEPs:

- 30 paths have PEP enforcement evidence and passing negative tests.
- 6 paths have PEPs without sufficient behavioral scope tests.
- 4 legacy paths lack PEPs.

```text
Verified enforcement coverage = 30 / 40 = 75%
Unverified enforcement paths = 6
Known unprotected legacy paths = 4
```

**75% reflects only the 40 known paths**, never 75% of all traffic if inventory is incomplete. Moreover, 30 paths passing tests during the period does not prove real traffic **was never bypassed**; add logs, monitoring, and post-change tests.

### 16.3. Continuous policy assurance

Set reassessment triggers when:

- Adding API routes, queue consumers, admin endpoints, or direct storage access.
- Adding tenants, resource types, sensitive fields, or processing purposes.
- Changing IdP/sessions/tokens, MFA/step-up, or device posture mechanisms.
- Changing role memberships, delegation, and revocation distribution.
- Updating policy engines, PIPs, PEP libraries, SDKs, or service meshes.
- Changing policies, combining semantics, data classifications, or retention.
- Rolling out new versions or detecting policy drift.
- Experiencing cross-tenant incidents, stale permissions, bypasses, or logging gaps.
- Changing vendors, cloud regions, or Zero Trust control planes.

Link each trigger: **change ID -> affected resources/actions -> test suite -> actual evidence -> finding/approval**. PDP assurance is an **ongoing program**, not a one-off diagram review.

## 17. Synthesis scenario: secure login yet cross-tenant export

InvoiceHub uses SSO + MFA and a gateway calling a centralized PDP. The project team reports "Zero Trust deployed" because the gateway permits requests only after AuthN succeeds and PDP responds.

An independent assurance review uncovers:

1. Policy checks only that the user holds `invoice_exporter`, **omitting invoice tenant checks**.
2. Gateway passes `resource.tenantId` from a client header without checking the DB.
3. Export worker runs asynchronously under a service account able to read **all tenants**.
4. Worker uses the authorization decision logged at submit time, **skipping start-time rechecks**.
5. A user's privileges are revoked, yet queued export jobs still run an hour later.
6. File download links use predictable URLs and skip re-authenticating downloaders post-issuance.
7. Decision logs record `PERMIT`/`DENY` only, omitting actual object/tenant scope, policy version, and outputs.

### 17.1. Root causes and risks

| Issue | Failure layer | Impact |
|---|---|---|
| Role-only check | Policy design/ABAC scope | Overly broad export rights |
| Trusting tenant header | PIP/attribute integrity | Attackers forge resource context |
| Global tenant worker rights | PEP/workload authorization | Confused deputy, data leakage |
| Job skips rechecks | Continuous evaluation/TOCTOU | Stale permits post-revocation |
| Unauthenticated downloads | PEP bypass/delivery | Sensitive files exposed to wrong recipients |
| Decision logs lack scope | Evidence/monitoring | Cannot prove actual enforcement |

**Passing MFA does not prevent these flaws.** Authentication identifies the user; authorization must verify **the exact resource/action/context across every access path**.

### 17.2. Defense-in-depth remediation plan

**Step 1 — Containment:** restrict export privileges, disable insecure download links, and investigate potentially exposed files. Preserve evidence and invoke incident procedures if disclosure indicators appear.

**Step 2 — Fix policies:** enforce authoritative tenant/resource ownership, deny by default, bound actions and scopes; add cross-tenant tests.

**Step 3 — Fix attribute sourcing:** pull identity/tenant memberships from verified sources; resolve resource ownership from databases or service authorities. Never trust self-asserted headers.

**Step 4 — Fix PEPs:** enforce object-level authorization inside services/workers, not only at gateways. Grant service accounts only minimal technical privileges.

**Step 5 — Revocation/session management:** re-evaluate at job start/delivery, implement cancellation/revocation and matching TTLs. Measure actual revocation latency.

**Step 6 — Secure delivery:** bind links to recipients, tenants/resources, expiry, and audits; review existing exports and retention.

**Step 7 — Evidence:** correlate decision IDs, effective policy versions, worker runs, resource tenants, output field scopes, and actual deliveries.

**Step 8 — Retest:** negative tests for header spoofing, role mismatches, cross-tenant exports, revoked delayed jobs, direct worker calls, and URL downloads.

### 17.3. Claim–Argument–Evidence after assessment

Before remediation:

> **Supported claim:** Requests traversing the InvoiceHub gateway within tested scope authenticate via SSO/MFA and call PDP for basic role checks before exporting.
>
> **Evidence:** Gateway config, AuthN flow, PDP decision logs, and role-based decision tests.
>
> **Limitations:** Insufficient Zero Trust authorization evidence at tenant/object, worker, delayed-job, and delivery layers; bypass paths exist.
>
> **Action:** Open security findings, prioritize remediation by risk, fix policies/PEPs, and retest before broadening claims.

Post-remediation, expand conclusions only to resources, actions, environments, policy versions, and timeframes **actually verified**.

## 18. Common mistakes

| Mistake | Why it is insufficient | How to improve |
|---|---|---|
| Treating PDP as a firewall or gateway | PDP decides; PEP enforces | Clearly distinguish PE/PA/PEP and access paths |
| Treating MFA as blanket access | AuthN != AuthZ | Subject–resource–action policies |
| Relying on IP/VPN for implicit trust | Network location proves no privileges | Workload/user identity and context |
| Using role-only RBAC | Misses owners, tenants, business state | ABAC/ReBAC/object authorization |
| Reading tenant ID from client headers | Easily spoofed | Resolve from server-side source of truth |
| Using one PERMIT across all actions | Fails to limit scope | Per-action/resource/field permissions |
| Gateway checks while workers skip | PEP bypass/confused deputy | Complete mediation, independent rechecks |
| Infinite allow caches | Revoked privileges survive | Bounded TTLs, revocation, freshness |
| PIP timeouts treated as low risk | Unknown != verified safe | Degraded handling, no implicit permits |
| Step-up unlocks all operations | Unbound to action/resource | Fresh assurance bound to context |
| Policy conflicts resolved by accidental order | Engines behave inconsistently | Approved combining semantics/tests |
| Ignoring obligations | PEPs skip redaction/auditing | Mandatory obligation enforcement |
| Deploying policy edits without negative tests | Overbroad permits go unseen | Diffs, impact simulation, staged releases |
| Using decision logs as end-to-end proof | Misses actual DB/file access | Correlate PDP<->PEP<->resource outcomes |
| PDP downtime triggers allow-all | Fail-open leaks data | Safe failure by risk/action |
| Central PDP = no single point of failure | Shared PIP/IdP/policies fail together | Resilience and common-mode threat models |
| Counting policy rules only | Ignores coverage and correctness | Test access paths and data |
| Accepting indefinite exceptions | Broad rights persist forever | Owners, expiry, risk approvals, retests |
| Audits holding raw tokens/PII | Evidence becomes a leak source | Minimal metadata logs, protect integrity |
| Claiming "Zero Trust complete" from diagrams | Misses operating effectiveness | Scoped claim–argument–evidence |

## 19. Practical exercises

### Exercise 1 — Assigning PE, PA, PEP, and PIP

An architecture has an IdP, device management, policy engine, API gateway, microservice, export worker, database, and logging service.

**Task:** diagram the access flow, clearly marking **PE, PA, PEP, and PIP sources** under your chosen model; describe grant/deny/revoke flows and at least **two bypass paths** if checking happens only at the gateway. Distinguish logical functions from physical products.

### Exercise 2 — Writing tenant isolation policies

A tenant A employee holds `invoice_viewer`; object I2 belongs to tenant B. Another tenant A account holds export rights, yet its session assurance expired.

**Task:** write combined RBAC + ABAC rules, specify authoritative sources, default deny, effects for both requests, and expected/actual tests. Explain why client-declared tenant IDs must not be trusted.

### Exercise 3 — Role revocation and caching

User U holds export rights at 10:00; at 10:05 an admin revokes the role; a job submitted at 10:01 starts at 10:20. PDP decision cache TTL is 30 minutes.

**Task:** pinpoint TOCTOU gaps, propose revocation propagation, rechecks, and cache limits matching approved targets. Write at least three negative tests and a **revocation latency** metric.

### Exercise 4 — PDP unavailable

The central PDP service fails; the risk engine times out; one user wants a public dashboard, another wants to export personal data, and an operator wants to alter a payment beneficiary.

**Task:** design a per-action degraded behavior table ensuring unknowns never become allows. Identify which fallbacks may use verified caches and what evidence must be logged while degraded.

### Exercise 5 — Confused deputy via worker

An exporter service uses a machine identity reading all tenants. The API checks the user holds `exporter` without checking invoice ownership, and the worker accepts arbitrary invoice IDs.

**Task:** analyze the threat model, design PEPs across API/service/worker/database, and write at least five acceptance tests against cross-tenant exports. Distinguish workload authentication from business authorization.

### Exercise 6 — Policy-as-code change

A new rule lets support staff read customer data for support requests. The policy diff potentially widens rights to all tenants.

**Task:** design reviews, deny-overrides, scoped delegation, JIT elevation, expiry, pre-rollout simulation, canary, monitoring, and rollback. Draft the change's evidence package structure.

### Exercise 7 — Gherkin and assurance cases

Developers submit PDP configuration screenshots and 10 passing unit tests, lacking runtime decision traces, PEP bypass tests, or object-level authorization results.

**Task:** write a **Claim–Argument–Evidence–Limitations** dossier using only existing evidence. Propose integration/negative/failure-path tests required before concluding policies are enforced.

### Exercise 8 — Measuring coverage and drift

Inventory lists 40 entry points needing enforcement: 30 pass tests, 6 have PEPs lacking adequate testing, 4 legacy lack PEPs. Another cloud account remains unscanned, and one local PDP runs stale policy.

**Task:** compute verified coverage over the **40 known paths**, explain denominator limitations, propose drift metrics, and identify independent reconciliation sources. Document findings, owners, risk-based severity, and retest criteria.

## 20. Policy Decision Point assessment checklist

- **Scope:** are protected resources, actions, subjects, tenants, environments, and data flows defined?
- **Architecture:** do PE, PA, PDP, PEP, IdP, PIP, and policy repositories have clear functions and owners?
- **AuthN/AuthZ:** are identity/authentication separated from specific access decisions?
- **Trusted context:** do subject, device, resource, risk, session, and business state have provenance/freshness?
- **Default deny:** are missing allows, non-applicable rules, or evaluation errors blocked?
- **Policy semantics:** are RBAC/ABAC/ReBAC and combining rules clear, consistent, and testable?
- **Tenant/object scope:** are resource owners sourced from source-of-truth rather than client headers/URLs?
- **PEP coverage:** are gateways, services, workers, storage, admin/legacy, and download paths covered?
- **Complete mediation:** are direct/batch/storage bypasses eliminated and tested?
- **Obligations:** are mandatory redaction, auditing, caps, challenges, or session constraints enforced?
- **Session:** are decisions bound to actions/resources, bounded by time, with re-evaluation triggers?
- **Revocation:** do role/session/resource changes take effect within approved bounds; do caches invalidate?
- **Step-up:** is additional authentication bound to exact operation, subject, time, and risk?
- **Failure behavior:** do unavailable or indeterminate PDP/PIP states never default to permit?
- **Resilience:** are PDP HA, local policies, shared dependencies, stale versions, and common-mode risks tested?
- **Policy-as-code:** do rules have versions, approvals, integrity, quality gates, rollouts, and rollbacks?
- **Control plane:** who edits policies, deploys engines, grants rights, or alters audits; is SoD enforced?
- **Audit:** do decision IDs link to actual enforcement without logging unneeded secrets/PII?
- **Testing:** are cross-tenant, role mismatch, attribute spoofing, bypass, revocation, outage, and TOCTOU negative tests run?
- **Evidence:** do tests document expected/actual, policy versions, releases, environments, reviewers, and limitations?
- **Metrics:** are enforcement coverage, drift, revocation latency, stale permits, and degraded decisions measured?
- **Findings:** do gaps and exceptions have risk owners, remediation, expiry, and retests?
- **Continuous assurance:** do API, data class, vendor, identity, policy, PEP changes, or incidents trigger re-reviews/retests?

**Key takeaway:** A **Policy decision point** is the function making access decisions from policies and trustworthy signals—not a pass saying "authenticated equals admitted." In **Zero Trust assurance**, organizations must prove **right policy -> right inputs -> right decision -> right PEP enforcement -> timely revocation -> sufficient scoped evidence**. Whenever one link fails—especially object-level enforcement, trustworthy signals, or bypass checks—having a PDP alone does not substantiate Zero Trust protection.
