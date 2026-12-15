# Access Control Policy in Security Assurance

An order management system has login, uses HTTPS, and places its API behind a gateway. Yet user A can still read user B's orders simply by changing the order ID in the URL. In another system, an employee transferred departments but still retains database administrator privileges. Both cases show that **authenticating an identity** does not mean **access is controlled according to security requirements**.

An **access control policy** is a set of governance rules defining **who or which entity is permitted to perform which actions, on which resources, under what conditions, who approves, who enforces, and how compliance is verified**. Policy creates a shared foundation for development, security, operations, data owners, and auditors to design and evaluate authorization mechanisms.

In the `SECURITY_SECURITY_ASSURANCE` module, the access control policy connects to **risks → security objectives → requirements → security controls → testing/audit → evidence → findings and remediation → continuous reassessment**. A well-written policy is only the starting point: security assurance must prove those rules **are implemented and operating** within the assessed scope, version, and timeframe.

> **Principle:** Never trust a permission just because a role has a reassuring name, an account is logged in, or a setting says "enabled." You must establish **the source of the permission, effective scope, usage conditions, expiration, accountable owner, and verification evidence**.

## 1. Distinguishing Policy, Standard, Procedure, and Implementation

A common mistake is calling any IAM configuration or authorization code snippet a "policy." In security governance, each layer of documentation and mechanism serves a distinct purpose.

| Component | Question Answered | Example |
|---|---|---|
| **Security policy** | What must the organization protect and under what principles? | "Access to customer data must be granted based on job need and reviewed periodically." |
| **Standard / baseline** | What are the mandatory technical criteria or minimum bars? | "Production administrative accounts must use strong authentication per internal standard." |
| **Procedure / workflow** | Who requests, approves, provisions, revokes, and records access, and how? | Access request workflow via ticket, approver, expiration, and reconciliation step |
| **Guideline** | How should it be implemented in appropriate contexts? | Guidance on using RBAC/ABAC and writing tests for each permission |
| **Technical control / enforcement** | How does the system actually allow or block access? | IAM policy, Spring Security, service-layer permission checks, database row-level security |
| **Assurance evidence** | What basis supports concluding the policy is properly implemented and operating? | Test results, access reviews, configurations, logs, approvals, and remediation records |

Policy sets the criteria; standards and procedures turn criteria into actionable work; technical controls enforce; assurance verifies enforcement. **An approved policy does not by itself prove controls operate effectively.**

For example, the rule "departing employees must have access revoked" is a governance commitment. To evaluate it, you must know the **effective termination date**, **in-scope accounts**, **which systems require revocation**, **completion SLA**, and **reconciliation evidence**. Without those elements, an auditor cannot verify whether the rule is actually followed.

## 2. Policy Objectives and Scope

The policy must serve concrete security objectives:

- **Confidentiality:** only authorized subjects can view data.
- **Integrity:** only authorized subjects can create, modify, delete, or approve changes.
- **Availability:** operational permissions and denial mechanisms do not introduce uncontrolled outage risks; appropriate emergency access procedures exist.
- **Authenticity:** permissions bind to identities and contexts verified from trusted sources.
- **Accountability:** sensitive actions can be attributed to a subject and recorded with appropriate protections.

### What Should Scope Cover?

A policy mentioning only "employee accounts" will miss critical weaknesses. Scope should define:

| Target | Illustration | Governance Question |
|---|---|---|
| **Human identities** | Employees, contractors, users, administrators | Who grants/revokes access and verifies identity? |
| **Machine identities** | Service accounts, workload identities, CI/CD runners, API clients | Who owns them, how long do keys/tokens live, what can they call? |
| **Resources** | APIs, databases, files, object storage, dashboards, secrets | Who is the data/system owner, and how is sensitivity classified? |
| **Actions** | Read, create, update, delete, export, approve, grant/revoke, deploy | Which actions require approval or dual control? |
| **Environments** | Development, testing, staging, production | Is production access separated and more strictly restricted? |
| **Boundaries** | Tenant, network, organization, partner, service, data residency | Is authorization enforced across every access path? |
| **Lifecycle** | Onboarding, role change, temporary elevation, offboarding, key rotation | Which events trigger permission changes and revocation? |

Specify **which systems the policy applies to**, which exceptions are permitted under proper authority, how third-party accounts are handled, and protection levels matched to data classification. Do not infer scope merely because all applications share an IdP.

## 3. Four Elements of an Access Decision

An access decision can be modeled as:

```text
decision = authorize(subject, action, resource, context, policy)
```

Where:

1. **Subject:** an identified and authenticated user or workload, along with trusted attributes such as groups, roles, and tenant.
2. **Action:** read, modify, delete, approve, generate export, change permissions, or access secrets.
3. **Resource:** record, order, file, data store, endpoint, project, or deployment environment.
4. **Context:** time, authentication strength, account status, access origin, environment, ownership relationship, and emergency state.

**Authentication** answers "who is the subject based on what proof?" **Authorization** answers "is the authenticated subject allowed to perform this action on this resource?" **Accounting/audit** records critical decisions and actions for investigation, review, and verification.

For example, validating a JWT does not prove a user may view every order. Policy must also evaluate **resource owner, tenant, and state**. Similarly, a `SUPPORT` role might view support metadata, yet not full card numbers, keys, or private data.

### Separating Policy Decision from Enforcement Point

In an authorization architecture, components can be described as:

| Component | Function | Illustration |
|---|---|---|
| **PEP – Policy Enforcement Point** | Allows/blocks operations based on decisions and applies policy at access points | API service, gateway, database permission check |
| **PDP – Policy Decision Point** | Evaluates rules and returns `PERMIT`/`DENY` | Policy engine or authorization function inside a service |
| **PAP – Policy Administration Point** | Creates, manages, and versions policies | Managing roles/policies under authorized control |
| **PIP – Policy Information Point** | Supplies attributes to the PDP from authoritative sources | Directory, tenant ownership, data classification, account status |

This is a **conceptual model**; simple systems may combine PDP and PEP within one service. The critical condition is that **decisions must rely on trusted attributes and be enforced before the action takes effect**, including on secondary access paths.

## 4. Mandatory Principles When Building Policy

### 4.1. Least Privilege

Subjects receive **only the permissions genuinely required** to perform their duties, with **appropriate scope and duration**. For example, a service that only reads orders does not need table-drop privileges; a CI runner running unit tests does not need production secrets; a support agent does not need permission to export all customers.

Least privilege must consider both **direct permissions and inherited permissions via groups, service accounts, and tokens**. A role named `read-only` can still have IAM modification rights if the actual policy permits it.

### 4.2. Deny by Default

If no matching allow rule exists, or required authorization inputs are invalid, the system denies risky operations. When a policy fails to load, define **fail-safe behavior** appropriate to criticality—never silently "fail open" to preserve user experience.

Deny by default does not mean halting the entire system on any component error. For high-availability functions, you may design read-only modes, bounded-TTL decision caches, tightly controlled emergency paths, or other fallback mechanisms; such exceptions must be **designed, tested, and approved**.

### 4.3. Need-to-Know and Data Classification

Access to sensitive data rests on business need and valid usage scope, not merely belonging to the same company or department. Policy should map **data classification levels** to allowed actions, roles, authentication strength, and logging obligations.

### 4.4. Segregation of Duties

No single individual or account should complete an entire sensitive workflow end-to-end when cross-checks are required. For example, the person initiating a payout request should not simultaneously approve and reconcile that same transaction; an IAM policy administrator should not by default self-approve privilege elevation.

Segregation of duties can use **distinct roles**, **two-step approvals**, or **dynamic transaction policies**. In small teams, apply compensating controls and independent reviews proportional to risk; there is no need to simulate headcount the organization does not have.

### 4.5. Explicit Ownership, Accountability, and Expiration

Permissions need an **owner, justification, scope, approver, effective date, and revocation conditions**. For privileged or third-party access, enforce explicit time limits and monitoring. Shared accounts hinder accountability; if truly unavoidable in special circumstances, apply compensating controls and alternative accountability assignment.

### 4.6. Defense in Depth and Checking Close to the Resource

A gateway can reject unauthenticated requests, yet services and the data tier must still enforce **object-level authorization**. This is especially important for internal APIs, workers, queues, caches, exports, and multi-tenant systems. No single inspection layer covers every execution path.

## 5. Access Control Models: RBAC, ABAC, ReBAC, and ACL

No single model is optimal for every system. Policy governing model choice should consider object count, permission types, access conditions, rate of change, and audit needs.

| Model | Core Rule | Example | Strengths and Limitations |
|---|---|---|---|
| **RBAC** (Role-Based Access Control) | Permissions attach to roles; users are assigned roles | `SUPPORT` can view tickets in an assigned queue | Simple to administer when roles are stable; prone to role explosion or overly broad roles |
| **ABAC** (Attribute-Based Access Control) | Decisions rely on subject, resource, action, and context attributes | Allow read only if `tenantId` matches, data type and state permit | Flexible, expresses complex policies; harder to audit if attributes and sources are unclear |
| **ReBAC** (Relationship-Based Access Control) | Permissions derive from relationships between subjects and resources | Document creator and shared collaborators can read a document | Ideal for collaboration and hierarchical sharing; requires controlling relationships, inheritance, and revocation |
| **ACL** (Access Control List) | Permission list attached to each object | A file maintains a list of allowed readers/writers | Natural for individual resources; hard to govern at large scale |
| **DAC** (Discretionary Access Control) | Owners decide sharing within the system's model | File owner grants read access to someone else | Convenient, but organizational policy must constrain arbitrary sharing |
| **MAC** (Mandatory Access Control) | Permissions are constrained by labels and authority-controlled policy | Cannot read documents above clearance level | Strong for strict classification/labeling; requires disciplined policy operations |

**RBAC and ABAC often combine effectively:** roles establish coarse capabilities, while tenant, owner, resource state, and time determine specific access. For example, role `ORDER_VIEWER` is **not sufficient** to view orders across all tenants; checking `tenantId` and ownership remains essential.

Choosing ABAC while taking `tenantId` from a client-supplied query parameter undermines the entire model. **The trustworthiness of attribute sources is as critical as the policy expression itself.**

### Example Policy Combining RBAC and ABAC

| Subject | Action | Resource | Condition | Decision |
|---|---|---|---|---|
| User with `ORDER_READER` | `read` | Order | `subject.tenantId == order.tenantId` and `subject.id == order.ownerId` | Permit |
| User with `ORDER_READER` | `read` | Order in another tenant | Different tenants | Deny |
| User with `SUPPORT` | `read_metadata` | Support ticket | Ticket is assigned and contains no restricted data | Permit within scope |
| User with `SUPPORT` | `export_all` | Customer data | No approved special permission | Deny |
| Operator with temporary permission | `deploy` | Production | Permission active, right service/env, approval satisfied | Permit |
| Unauthenticated | `read` | Any sensitive data | No trusted principal | Deny |

The table above shows **illustrative rules**, not automatically a technical configuration. Each row must become enforced logic and tests; rule ordering, inherited permissions, and missing attributes must be handled explicitly.

## 6. Translating Policy into Verifiable Requirements

"Only authorized individuals may access" is fairly generic. For assurance, policy must be translated into **evaluable clauses**:

| ID | Illustrative Access Control Rule | Verification Criteria | Suitable Evidence |
|---|---|---|---|
| `POL-AC-01` | Each user has an individual identity; access is granted via an authorized process | No privileged account lacks an identified owner; valid request/approval exists | Identity inventory, IAM export, approval records |
| `POL-AC-02` | Permissions are bounded by job duties and asset scope | Every high-risk entitlement has an owner, justification, and appropriate scope | Role matrix, access review, IAM configuration |
| `POL-AC-03` | Data access is checked at object and tenant level | Cross-user/cross-tenant requests return no unauthorized data | Unit/integration tests, code review, audit logs |
| `POL-AC-04` | Privileged production access requires risk-appropriate authentication and elevation controls | Privileged access shows authentication, approval, and policy-compliant expiration evidence | PAM records, IdP config, access logs |
| `POL-AC-05` | Permissions update when users change roles or depart | Inappropriate entitlements are revoked within defined SLAs | HR events, joiner-mover-leaver tickets, IAM events |
| `POL-AC-06` | Sensitive permissions undergo periodic recertification | Complete population, valid reviewers, recorded decisions, and confirmed revocations | Review campaign, snapshots, remediation tickets |
| `POL-AC-07` | Temporary/emergency access has expiration, justification, monitoring, and post-use review | No emergency privilege exceeds its window without an approved exception | Break-glass logs, alerts, post-use reviews |
| `POL-AC-08` | Service accounts use distinct identities, least privilege, and managed credentials | Workload permissions match scope; secrets are not hardcoded and have lifecycle and owner | IAM/secret configs, CI checks, rotation/usage logs |

**These IDs and clauses are learning examples**, not a default policy or universal standard for every organization. In real deployment, add issuing authority, in-scope systems, review schedule, violation handling, and explicit timing criteria.

### Example of a Verifiable Policy Clause

> In production, every request for `DATA_EXPORT_ADMIN` permission must have resource-owner confirmation of business purpose, approval per the delegation matrix, and explicit start and end timestamps. Permission is valid only within approved applications and must be automatically revoked upon expiration. Granting, using, and revoking access must leave a traceable record; exceptions are managed via the risk-acceptance process.

To complete the clause, the organization still defines **who approves, maximum duration, how scope is verified, which logs are required, what happens if the provisioning system fails, who reviews, and how long evidence is retained**. Concrete numbers in standards/procedures must reflect actual risk and obligations.

## 7. Permission Lifecycle Management: Joiner – Mover – Leaver

A policy focused solely on granting access overlooks accumulated risk. Permissions must be governed from creation through role changes until no longer needed.

```mermaid
flowchart TD
    A["Identity + business need"] --> B["Access request with scope, justification, duration"]
    B --> C{"Valid owner/approval?"}
    C -- "No" --> D["Deny / request clarification"]
    C -- "Yes" --> E["Grant least privilege"]
    E --> F["Usage + log sensitive actions"]
    F --> G["Review: role change, expiration, periodic"]
    G --> H{"Access still appropriate?"}
    H -- "Yes" --> F
    H -- "No" --> I["Revoke/adjust access"]
    I --> J["Verify effective removal and retain evidence"]
```

| Event | Required Actions | Required Evidence |
|---|---|---|
| **Joiner: onboarding** | Verify identity, select role matching duties, owner approval, grant scoped access | Request, approval, granted entitlements, timestamps |
| **Mover: role/team transfer** | Revoke obsolete permissions, check SoD, grant new permissions after approval | Before/after state, change record, role-based review |
| **Leaver: termination/contract end** | Disable identity and active sessions appropriately, revoke access in IdP and standalone systems, revoke credentials as needed | HR trigger, IdP deactivation, service inventory, revocation verification |
| **Temporary access** | Attach expiration timestamp, auto-revoke, alert if overdue | Time-bounded approval, auto-revoke logs, post-check |
| **Privilege escalation** | Verify need, approver, authentication strength, monitor session | PAM/JIT record, session/audit events, post-use check |
| **Credential/key rotation** | Rotate/revoke credentials without uncontrolled outages | Secret manager events, owner, cutover and rollback tests |

**A common risk is entitlement accumulation:** users move across roles while retaining prior access, accumulating privileges beyond current need. Assurance programs must reconcile current roles against effective entitlements, including nested groups, standalone ACLs, and non-IdP application accounts.

### Periodic Access Recertification

An effective review cycle requires:

1. Defining the **complete population**: who has what access, direct and inherited, on which systems, at what point in time.
2. Assigning **accountable reviewers who understand the resources**, avoiding self-approval of sensitive permissions.
3. Providing **context**: justification, last used timestamp, sensitivity tier, role, scope, and expiration.
4. Recording **keep/revoke/modify** decisions with rationale, reviewer, and timestamp.
5. Executing revocations/changes and **reconciling actual IAM state**, not stopping at clicking "review complete."
6. Tracking incomplete reviews, ownerless entitlements, and residual risk.

A report stating "100% of permissions were reviewed" does not prove inappropriate access was **actually revoked**. Review coverage and remediation effectiveness are two separate checks.

## 8. Privileged Access, Break-Glass, and Service Accounts

### 8.1. Privileged Access Management (PAM)

Production privileges such as IAM administration, database administration, network policy changes, credential issuance, or broad data access require stronger controls than ordinary read access. Policy should mandate:

- Attributable individual or workload identities; minimize shared accounts.
- MFA/passkey or strong authentication commensurate with risk.
- **Just-in-time** and **just-enough-access** principles where feasible; avoid standing privileges when unnecessary.
- Authorized approval prior to elevation and segregation of duties for high-risk actions.
- Appropriate recording/monitoring of sessions, critical changes, and grant/revoke events.
- Clear access duration and revocation/re-check procedures.

**PAM is a set of mechanisms and workflows**—it does not automatically prove the right people hold access or comply. Auditors must inspect effective entitlement lists, grant timestamps, approvals, sessions, and bypass paths.

### 8.2. Emergency Access (Break-Glass)

During incidents, emergency access may be needed to restore service if the primary IdP/PAM fails. Without control, this path easily becomes a forgotten privileged backdoor.

Policy must specify **activation criteria, owner, authentication and credential custody, permission scope, logging, alerting, duration, post-use credential rotation/revocation, and independent post-incident review**.

Hypothetical example: break-glass access is used only during severe outages, activation triggers an alert to the security team, sessions undergo post-event review, and credentials are rotated per procedure. Not all environments require identical durations; the organization decides based on risk and availability requirements.

### 8.3. Machine Identities and Service Accounts

Service accounts are frequently overlooked because they are not in HR headcount. Yet service accounts can persist long-term with hard-to-govern keys/tokens and extensive infrastructure privileges.

Policy should require:

- **Technical and business owners** where appropriate, documenting purpose and consuming services.
- Distinct identities per application and environment; permissions scoped strictly to required APIs/secrets/data.
- Preferring short-lived credentials/workload identity where suitable; avoiding hardcoded or long-lived tokens in code, images, and logs.
- Lifecycle governance for creation, use, rotation, deactivation, and compromise handling.
- Auditability of critical workload requests and source attribution.
- Checking permissions that could enable **lateral movement or privilege escalation** into other systems.

Rotating a secret in a vault may not revoke a compromised credential if systems still accept old tokens over a long validity window. Assurance must verify **revocation mechanisms and actual enforcement**.

## 9. Policy Enforcement Architecture in Applications

Decision and enforcement activities may span multiple layers. The diagram below is a **logical illustration** for a multi-tenant application:

```mermaid
flowchart LR
    U["User / Client"] --> IDP["Identity Provider"]
    U --> GW["API Gateway / PEP"]
    IDP -. "Token / identity" .-> GW
    GW --> APP["Order Service / PEP"]
    APP --> PDP["Policy decision"]
    PDP --> PIP["Trusted attributes"]
    PIP --> OWN[("Owner/Tenant DB")]
    PDP -- "PERMIT / DENY" --> APP
    APP --> DATA[("Orders")]
    GW -. "auth events" .-> AUDIT["Audit pipeline"]
    APP -. "access decisions" .-> AUDIT
    PDP -. "policy evaluation" .-> AUDIT
```

**Checks at each layer:**

- **Gateway:** validates incoming credentials/context, rate limits, and routing; must not claim full per-order authorization without resource data.
- **Service / PEP:** checks the action against the **exact object/tenant** before returning data or mutating state, even if requests arrive via alternate paths.
- **PDP:** uses policy and trusted attributes; evaluates rule version, allow/deny precedence, missing data, and fallback behavior.
- **PIP:** fetches owner/tenant/role from authoritative sources; must consider cache state, freshness, and source unavailability handling.
- **Database:** restricts workload privileges, uses parameterized queries; where appropriate adds row-level security and isolation checks.
- **Audit pipeline:** captures critical actions and decisions under proper access control; avoids storing raw tokens or excessive private data.

**Trust must be verified at the right trust boundary:** for instance, a client-supplied `X-Tenant-Id` header must never determine data tenant scope; if the gateway forwards identity context via headers, direct bypass access must be blocked and mechanisms must guarantee the header genuinely originated from the trusted gateway.

## 10. Java 17 Example: Access Control with Subject, Action, and Resource

Suppose `order-service` lets users read orders belonging to their tenant and themselves. An illustrative policy class can be designed independently of HTTP:

```java
import java.util.Objects;
import java.util.Set;

record Subject(String userId, String tenantId, Set<String> roles) {}

record OrderResource(String id, String tenantId, String ownerId) {}

enum Action {
    READ_ORDER,
    DELETE_ORDER
}

final class OrderAccessPolicy {
    private OrderAccessPolicy() {}

    static boolean permits(Subject subject,
            Action action, OrderResource order) {
        if (subject == null || action == null || order == null) {
            return false;
        }
        if (subject.userId() == null || subject.userId().isBlank()
                || subject.tenantId() == null
                || subject.tenantId().isBlank()
                || subject.roles() == null) {
            return false;
        }
        if (!subject.roles().contains("ORDER_READER")) {
            return false;
        }

        // Illustrative policy only permits READ_ORDER.
        if (action != Action.READ_ORDER) {
            return false;
        }
        return Objects.equals(subject.tenantId(), order.tenantId())
                && Objects.equals(subject.userId(), order.ownerId());
    }
}
```

**Intentional limitations of the example:** the method permits only `READ_ORDER` for owners holding the `ORDER_READER` role; it omits rules for admins, sharing, customer support, or order deletion. If the system needs those capabilities, the policy must be extended **under proper authority and with tests**, rather than adding an arbitrary "`ADMIN` can do anything" branch. All `Subject` attributes must come from a **verified authentication context**, never from user-supplied parameters or JSON.

Several JUnit 5 tests illustrate both permitted and denied paths:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

class OrderAccessPolicyTest {
    private final OrderResource order =
            new OrderResource("o-42", "tenant-A", "user-A");

    @Test
    void allowsOwnerWithRequiredRole() {
        Subject owner = new Subject(
                "user-A", "tenant-A", Set.of("ORDER_READER"));

        assertTrue(OrderAccessPolicy.permits(
                owner, Action.READ_ORDER, order));
    }

    @Test
    void deniesAnotherUserInSameTenant() {
        Subject other = new Subject(
                "user-B", "tenant-A", Set.of("ORDER_READER"));

        assertFalse(OrderAccessPolicy.permits(
                other, Action.READ_ORDER, order));
    }

    @Test
    void deniesCrossTenantEvenWithRole() {
        Subject otherTenant = new Subject(
                "user-A", "tenant-B", Set.of("ORDER_READER"));

        assertFalse(OrderAccessPolicy.permits(
                otherTenant, Action.READ_ORDER, order));
    }

    @Test
    void deniesActionsNotGrantedByPolicy() {
        Subject owner = new Subject(
                "user-A", "tenant-A", Set.of("ORDER_READER"));

        assertFalse(OrderAccessPolicy.permits(
                owner, Action.DELETE_ORDER, order));
    }

    @Test
    void deniesMissingIdentityOrRole() {
        assertFalse(OrderAccessPolicy.permits(
                null, Action.READ_ORDER, order));

        assertFalse(OrderAccessPolicy.permits(
                new Subject("user-A", "tenant-A", Set.of()),
                Action.READ_ORDER, order));
    }
}
```

These are **unit tests of an illustrative policy function**, not proof that the production application is secure. To achieve security assurance, the team must also verify:

1. Every order-reading endpoint **invokes the PEP before retrieving/returning data**; the service has no bypass via queues, batch jobs, or exports.
2. `Subject` is mapped from a token/session verified for issuer, audience, expiration, and appropriate trust source.
3. `tenantId` and `ownerId` on `OrderResource` come from an authoritative source, not client-controlled input.
4. HTTP/integration tests verify **no data leakage**, not merely HTTP response status codes.
5. Role/IAM configurations in the release match test assumptions; caches and object storage do not expose orders via side channels.
6. `deny` outcomes are logged appropriately to detect abuse without exposing sensitive details.

Distinguish **policy engine output**, **API response**, and **final data access behavior**. An API returning `403` after already emitting an export message or writing data prior to the permission check is still a policy violation.

## 11. Testing and Auditing Access Control Policy Enforcement

A policy claim requires **active verification tests**, **configuration evidence**, and **operational evidence**. Evaluation rigor should match resource risk.

| Scope | Verification Cases | Evidence to Retain |
|---|---|---|
| **Authentication → authorization** | Expired token, wrong `aud`, unknown identity, missing role | API/security tests, token validation config |
| **Object-level access** | Valid owner, wrong owner, wrong tenant, nonexistent resource | Unit + integration tests, code review, DB fixtures |
| **Privilege escalation** | Standard account calling admin/grant APIs; self-approval | Negative tests, IAM workflow review |
| **Joiner / Mover / Leaver** | Role transfer, contract end, stale sessions/tokens still valid | HR triggers, IAM events, token/session revocation checks |
| **Privileged sessions** | Expired temporary access, JIT access, break-glass | PAM/session evidence, approvals, and post-use reviews |
| **Machine identity** | Workload calling wrong service/tenant, expired secret, overly broad role | IAM policies, workload tests, secret audits |
| **Cache / queue / export** | Secondary-path bypass; cache or export file served to wrong tenant | End-to-end tests, storage policies, queue IAM |
| **Policy changes** | Unauthorized rule edits, stale rule versions still running | Change approvals, Git commits, artifact/config evidence |
| **Logging / oversight** | Sensitive privilege grants/uses have appropriate logs and alerts | Audit events, retention config, incident/review records |

### Evaluating Design Effectiveness and Operating Effectiveness

- **Design effectiveness:** if the control operates as designed, does it reduce risk to the required level? For example, policy requires owner approval **before** granting `DB_ADMIN`, and the workflow enforces approval prior to provisioning.
- **Implementation effectiveness:** has the policy been accurately translated into configurations/enforcement logic across relevant systems?
- **Operating effectiveness:** during the assessed period, did the control **actually operate** consistently? For instance, `DB_ADMIN` grants have valid approvals, durations, and revocation evidence.

A single IAM configuration screenshot at quarter-end does not prove every access grant **throughout the quarter** complied. Conversely, a new integration test run in staging does not prove production complied last month.

### Auditing Samples with the Right Population

Suppose 120 `DB_ADMIN` grant events occurred in a quarter and the auditor inspects 20 events. First, verify **120 is the complete population**, including temporary grants, group-inherited privileges, emergency actions, and applications outside central IAM.

If **2/20 events** lack valid approval, you may conclude **2 deviations in the 20 sampled items** inspected. Do not automatically extrapolate a 10% deviation rate across all 120 events with statistical confidence unless a proper statistical sampling methodology was used. This finding requires triage, scope evaluation, and consideration of expanded risk-based testing.

## 12. Linking Policy to Claim – Argument – Evidence

An access control policy yields **evaluable claims**; security assurance checks whether the argument and evidence are strong enough to support each claim within the chosen scope.

```mermaid
flowchart LR
    R["RISK-AC-01: Cross-tenant order read"] --> Q["POL-AC-03: Object-level authorization"]
    Q --> C["CTRL-AC-03: Tenant + owner authorization"]
    C --> E1["Unit / integration tests"]
    C --> E2["Code review + config review"]
    C --> E3["Operational / audit evidence"]
    E1 --> A["Assurance case"]
    E2 --> A
    E3 --> A
    A --> F{"Claim supported?"}
    F -- "Not yet" --> G["Finding + remediation + retest"]
    G --> C
    F -- "Yes, within scope" --> H["Conclusion and residual risk"]
```

| Component | Example |
|---|---|
| **Risk** | `RISK-AC-01`: user reads another tenant's order via API or export |
| **Claim** | Within the tested release and flows, no unauthorized access path exists to another tenant's order data |
| **Argument** | All in-scope read paths obtain trusted identity, verify tenant + owner, and permit only authorized actions |
| **Security requirement** | `POL-AC-03`: verify permissions at resource and tenant level |
| **Controls** | PEP in service/worker, query-level checks, IAM, object storage controls |
| **Evidence** | DFD/threat model, code review, negative tests, commit-linked CI reports, deployment config, and audit logs |
| **Limitations** | Unassessed flows/objects, recent config changes, or insufficiently representative test data |
| **Follow-up** | Open findings, owner, remediation, due date, and reassessment triggers |

**Good evidence** must state: *what was tested*, *against which criteria*, *on which version/environment*, *when*, *with what result*, *provenance*, *who evaluated it*, and *what remains uncovered*. A CSV file reading "access reviewed" is insufficient without knowing the input population, reviewers, and whether denied permissions were actually revoked.

### Sample Record for Auditing

Below is an illustrative YAML record, **not real verification evidence**:

```yaml
policy_id: POL-AC-03
policy_version: "<approved-policy-version>"
risk_id: RISK-AC-01
requirement: "Tenant/object-level authorization on all order reads"
control_id: CTRL-AC-03
scope:
  application: "order-service"
  environments: ["production"]
  endpoints: ["GET /api/orders/{id}", "order-export-worker"]
owner: "<control-owner>"
assurance_claim: "Unauthorized cross-tenant reads are denied"
assessment:
  method: "integration tests + code/config review"
  build_id: "<approved-release-or-commit>"
  evaluated_at: "<ISO-8601>"
  evidence_refs:
    - "<ci-test-report>"
    - "<review-record>"
    - "<runtime-config-evidence>"
  result: "<PASS-FAIL-INCONCLUSIVE>"
limitations:
  - "Legacy report export not yet assessed"
open_findings:
  - "<finding-reference>"
residual_risk:
  owner: "<authorized-risk-owner>"
  decision: "<risk-treatment-or-approval-reference>"
  review_due: "<date>"
reassessment_triggers:
  - "Authorization policy, tenant mapping or export path changes"
```

Evaluators must distinguish **control implemented**, **control worked in testing**, and **control operated properly during the audit period**. Conclude only to the extent genuinely supported by the layers of evidence.

## 13. Exception Risk, Remediation, and Re-Verification

An organization may need exceptions for emergencies, legacy systems, or technical constraints. Exceptions can be governed without abandoning protective principles.

### Exceptions Must Be Conditional

A high-privilege exception should record:

1. **Policy/requirement waived**, system, asset, subject, and justification.
2. **Impact, likelihood, and residual risk** with explicit assumptions.
3. **Mitigating/compensating controls:** enhanced monitoring, network restrictions, reduced scope, or strong authentication.
4. **Authorized approver**, separated from the requester when required by policy.
5. **Start/end dates**, revocation conditions, and re-evaluation cadence.
6. **Usage evidence and post-use review**; upon expiration, enforce revocation or formal renewal.

An exception **does not turn a missing control into `PASS`**. Assurance records must note which objective remains unmet and the basis for accepting risk.

### Finding Scenario: Transferred Employee Retains Production Access

Suppose an employee moved from operations to analytics yet retained `PROD_DB_ADMIN` through an old group inheritance. An audit flags a deviation from `POL-AC-05`.

| Finding Element | Illustration |
|---|---|
| **Criteria** | Obsolete permissions must be adjusted/revoked upon role change |
| **Condition** | Account A still holds `PROD_DB_ADMIN` after the role-transfer effective date |
| **Evidence** | HR role-change event, IAM group membership, DB entitlement, approvals, and audit logs |
| **Risk** | Unneeded standing privilege could be abused or exploited if the account is compromised |
| **Root cause to verify** | JML workflow failed to review inherited permissions or target system lacked integration |
| **Owner** | Identity team and database system owner |
| **Remediation** | Remove group/entitlement, sweep similar accounts, fix workflow or automation |
| **Verification** | Confirm production entitlement is actually gone, old sessions/tokens cannot connect, JML regression test |
| **Residual risk** | Manual provisioning paths in legacy systems may remain uncovered |

**Closing a finding** requires verifying the actual state change. Removing a group in a portal is insufficient if the account retains credentials, a standalone database role, or previously issued sessions. Conversely, remediating one finding does not prove the entire JML program operated effectively all year.

If signs of unauthorized activity appear, escalate to the appropriate **incident response process** rather than waiting on a routine access-change ticket.

## 14. Governing Roles and Responsibilities

Authorization is not solely the IAM team's job. Policy must clarify **requester, approver, implementer, control operator, and independent reviewer**.

| Role | Access Control Responsibilities |
|---|---|
| **Data/System Owner** | Classify data, define valid permission scopes, approve per authority, and periodically recertify access |
| **Business / Risk Owner** | Determine impact, prioritize remediation, and make residual risk acceptance decisions within authority |
| **Identity/IAM Team** | Manage identity lifecycle, roles, entitlements, grant/revoke workflows, PAM, and evidence sources |
| **Developer / Tech Lead** | Implement object-level authorization, verify context, write tests, and fix logic defects |
| **Platform / Operations** | Configure workload identity, network/IAM, secrets, production, logs, and infrastructure permissions |
| **Security/AppSec** | Issue or advise on security criteria, threat modeling, control checks, and sensitive exception reviews |
| **Auditor / Assurance** | Assess evidence quality, evaluate policy design and operation, log findings, and verify remediation per mandate |
| **HR / Vendor Management** | Supply joiner/mover/leaver events and effective timestamps to trigger permission lifecycles |

Approval workflows must prevent **one person from requesting, approving, and verifying completion** for high-risk access. Small organizations may adapt segregation of duties and add independent post-review commensurate with risk.

## 15. Embedding Policy into SDLC, CI/CD, and Operations

Policy must stay updated as system behavior evolves, and access control evidence must be gathered across both development and operations.

| Stage | Activities | Evidence |
|---|---|---|
| **Design** | Threat modeling and role–action–resource–condition matrix; identify trust boundaries | DFD, role/permission matrix, requirement IDs |
| **Coding** | Authorization at proper enforcement points, verify identity source, negative tests, code review | PRs, unit tests, review evidence |
| **CI / Build** | Run tests/security checks, inspect policies/configs, restrict runner secrets and release permissions | CI reports, config/policy diffs, build identity |
| **Pre-release** | Inspect endpoints/queues/exports, production config, open findings, and exceptions | Release record, integration tests, approvals, and risk decisions |
| **Operations** | Monitor grants/revocations, failed authorizations, privileged access, sessions, and access reviews | IAM/PAM logs, review campaigns, incident alerts |
| **Post-change/incident** | Re-test, adjust policy, revoke improper access, re-evaluate claims | Change records, remediation tickets, retest evidence |

### Triggers Requiring Policy Re-Evaluation

- Changes to tenant model, roles, or ownership rules.
- New endpoints, reporting/export systems, workers, or service-to-service APIs.
- Changes to Identity Provider, JWT claims/audience, session mechanism, PAM, or secrets.
- Addition of sensitive data, third-party changes, or environment/infrastructure migrations.
- Team reorganizations, contract updates, or staffing events altering access needs.
- Incidents, vulnerabilities, audit findings, or anomalous access indicators.
- Changes to internal policies, standards, or regulations affecting requirements.

### Governance Metrics to Track

| Metric | Meaning | Limitation |
|---|---|---|
| Percentage of sensitive entitlements with valid owner and approval | Traceability of access provisioning | Valid approval does not guarantee minimal scope |
| Percentage of leavers/movers revoked on time | JML workflow effectiveness as defined | Excludes accounts missing from inventory |
| Number of overdue or unused privileged entitlements | Detects privilege accumulation | Few leftover privileges do not prove APIs lack authorization bugs |
| Percentage of access reviews with verified revocations | Usefulness of reviews | Must verify completeness of the population |
| Percentage of sensitive APIs with negative authorization tests | Test coverage | Test quality and secondary paths may vary |
| Time from authorization finding to verified fix | Remediation responsiveness | Fast closure does not prove the fix is sound |
| Number of overdue exceptions / break-glass accesses | Unmanaged privileged risk | Must consider actual impact and conditions |

**A "100% access reviewed" metric is not a system security score.** Figures must include denominator definitions, sources, measurement periods, and evidence reliability.

## 16. Common Mistakes

| Misconception or Mistake | Consequence | Better Practice |
|---|---|---|
| "Logged in means allowed to view any record." | BOLA and cross-account data exposure | Check permissions per resource and tenant |
| "Having role `ADMIN` grants every action." | Uncontrolled privilege exceeding need | Define specific permissions, scope, duration, and cross-checks |
| "Enforcing authorization at the gateway is enough." | Secondary endpoints, queues, and direct service calls can bypass | Enforce authorization at services/resources and boundaries |
| "Role name `READ_ONLY` proves read-only access." | Underlying IAM policy may be broad or inherited | Inspect effective permissions, never rely on names |
| "Ticket expiration means access is revoked." | Sessions, tokens, groups, or DB roles may remain active | Reconcile state and test revocation on target systems |
| "`deny by default` config is sufficient." | Override rules, implementation bugs, or bad source attributes | Review policy resolution and run negative tests |
| "Green SAST/DAST proves authorization is secure." | Tools struggle to cover all business logic | Test owner/tenant scenarios and review secondary paths |
| "Service accounts need no owner since they are machines." | Long-lived credentials and excessive scope resist cleanup | Manage owners, scope, lifecycle, and workload identity |
| "Approving an exception makes the control pass." | Masks residual risk | Keep finding status open, track expiration and risk decisions |
| "A signed policy means assurance is achieved." | Unknown whether controls actually work | Gather implementation/operational evidence, test, and audit |

## 17. Checklist for Building and Assessing an Access Control Policy

To execute a practical security assurance cycle, use the following list:

- [ ] **Scope and owners:** systems, tenants, environments, data, subjects, and accountable owners are defined.
- [ ] **Objectives/risks:** which assets does access control protect, and against which abuse scenarios?
- [ ] **Clear policy:** subject, action, resource, context, allow/deny criteria, and valid scope.
- [ ] **Trusted attribute sources:** identity, role, tenant, owner, and permission status are verified.
- [ ] **Least privilege / deny by default:** no excess permissions; missing attributes or check failures fail safely.
- [ ] **SoD and privileges:** sensitive access has approvals, time limits, reviews, and appropriate post-checks.
- [ ] **JML:** grant/change/revoke workflows, inherited permissions, third-party accounts, and tokens/sessions are covered.
- [ ] **Machine identity:** owners, scope, credential lifecycle, and effective permission checks exist.
- [ ] **Enforcement paths:** APIs, workers, queues, caches, exports, DBs, and object storage are all examined in scope.
- [ ] **Testing:** allowed, denied, cross-tenant, insufficient privilege, expired, failure, and bypass cases exist.
- [ ] **Evidence:** tests/reviews/configs/logs include provenance, version, environment, timestamp, and pass criteria.
- [ ] **Audit:** complete permission population, valid owners/reviewers, decisions, and remediation evidence exist.
- [ ] **Exceptions:** proper authority, impact, mitigating controls, expiration, and review date are recorded.
- [ ] **Remediation:** findings have an owner, root cause, regression test, production verification, and residual risk.
- [ ] **Re-evaluation:** changes to policy, identity, tenant, service, partner, or incidents trigger review.

**Key takeaway:** An access control policy answers **"Who can do what, on which resource, under what conditions, and who is accountable?"** In security assurance, the real value of policy is established only when an organization proves those rules **are enforced at the right boundaries, verified with appropriate scenarios, backed by operational evidence, and corrected when deviations occur**. The chain **risks → policy/requirements → security controls → testing/audit → evidence → remediation → re-evaluation** sustains justified confidence across releases and changes.
