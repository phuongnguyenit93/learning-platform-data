# Just-in-Time Access in Least Privilege and the IAM Identity Lifecycle

## 1. What is Just-in-time access?

**Just-in-time access (JIT access)** is a method of granting or activating **access right when an approved need arises**, with **bounded scope, purpose, and duration**, instead of leaving users or workloads with broad ongoing rights (*standing privilege*). Once the need ends or the grant expires, the system must revoke usability per policy and **verify actual state**.

For example, an operations engineer normally only has read access to production logs. During a critical incident, they request **`production.restart-service`** for that exact service for 30 minutes. The system verifies the requester is on the eligible list, requires strong authentication and approval as needed, and activates the temporary grant. Once expired, calling the restart API must be denied; permanent admin roles must never be kept just to handle a few incidents per month.

This lesson belongs to the **Least privilege** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The module's goal is managing **Joiner–Mover–Leaver (JML)** identity lifecycles from verification, account creation, and access provisioning to review and revocation when relationships or roles change. JIT access connects directly to **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing **residual access**.

### Questions JIT must answer

1. **Who** is requesting, and is their identity/relationship still valid?
2. **Which permission** is genuinely needed for the task?
3. **On which resource**, tenant, and environment?
4. **Why**, tied to which ticket, incident, or duty?
5. **Are eligibility and approval** satisfied?
6. **For how long**, and are there usage-count or time-of-day limits?
7. **Who or what enforces** the grant?
8. **How is revocation handled** on expiry/Leaver/incident, including old sessions and tokens?
9. **What evidence** proves the permission was properly granted and properly revoked?

**JIT access is not merely a "temporary" label in the UI.** There must be real enforcement, expiration, and reconciliation.

## 2. Why is JIT a Least Privilege technique?

The **Principle of Least Privilege** requires each subject to hold only the minimal permissions needed to complete authorized work. At least the following dimensions should be bounded:

| Dimension | Question | Example |
|---|---|---|
| **Permission (what)** | Which action is actually needed? | `restart-service`, not full `cloud-admin` |
| **Resource (where)** | Where does the permission apply? | `service-payments` in tenant A, not every service |
| **Time (when)** | When is usage permitted? | From 09:00 to 09:30 or until incident closes |
| **Context (under what conditions)** | What MFA, device, approval, SoD rules apply? | FIDO2 + valid change ticket |
| **Actor (who)** | Which exact person/workload activates? | Specific `identityId`, not a shared account |
| **Execution capability (how)** | Is direct continuous access needed, or mediated commands? | Command proxy allowing restart only on the right service |

A **standing admin role** keeps an account permanently high-value to attackers. JIT shrinks the window during which privileges can be abused and narrows blast radius if credentials or sessions are compromised. However, JIT does not automatically fix phishing, session hijacking, broken API authorization, or destructive acts performed inside the JIT window.

### Example of the same task

| Design | Operator's permissions | Risk |
|---|---|---|
| **Standing global admin** | Always, across all services | Huge abuse window and blast radius |
| **Standing scoped admin** | Always, on one service | Narrows resources yet remains standing |
| **JIT scoped admin** | One service for approved duration | Shrinks both time and resource scope |
| **JIT + Just-Enough-Administration** | Only needed commands via mediated mechanism | Further narrows actions; requires securing execution tooling |

**Do not "optimize" JIT by creating a shared admin account lent out to multiple people.** Individual identity, traceability, and SoD remain essential.

## 3. Distinguishing Eligible and Active

Two critical states in many JIT designs:

- **Eligible:** a user or workload **qualifies to request/activate** a privilege. It does not mean the privileged action is already permitted.
- **Active:** a grant has been activated and can currently be exercised within scope, time limit, and policy.
- **Expired/Revoked:** the grant is no longer a valid basis for access.
- **Suspended/Blocked:** permission usage is halted due to an incident, JML change, or policy even if historical metadata remains.

For example, Lan is in the on-call group and **eligible** to activate **`production.deploy`**. Lan becomes **active** for that permission only after passing required checks. After 45 minutes, the grant expires; staying in the on-call group does not mean continuing to deploy without re-activating.

### Two types of entitlements

| Type | Role | Governance |
|---|---|---|
| **Eligibility assignment** | Defines who may request which permission | Needs owner, review, scope, and conditions |
| **Active grant** | Executable permission activated for a specific request | Carries request ID, time limit, conditions, state, and audit |

**Eligible is not an executable permission.** An API that checks only "is the user eligible" before allowing admin commands skips the entire activation gate.

### Grant lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> NotEligible
    NotEligible --> Eligible: Added to eligible list
    Eligible --> Requested: Requests activation for task
    Requested --> Denied: Ineligible / rejected
    Requested --> Approved: Policy and approval passed
    Approved --> Active: Grant provisioned and readback passed
    Active --> Expired: Reached deadline
    Active --> Revoked: Early revoke / JML / incident
    Active --> Suspended: Temporarily locked due to risk
    Suspended --> Revoked: Terminated
    Suspended --> Active: Approved to reopen if still valid
    Expired --> Eligible: Eligibility remains
    Revoked --> Eligible: Eligibility still valid per policy
    Denied --> Eligible: Can re-request after conditions change
~~~

This diagram is an illustrative model. If a user becomes a **Leaver**, eligibility must also be removed or invalidated by policy; it must not automatically revert to Eligible from an expired grant.

## 4. Architectural components of JIT access

A JIT deployment commonly connects multiple systems:

| Component | Role |
|---|---|
| **HRIS / contract system** | Source of work relationships and Joiner/Mover/Leaver events |
| **IAM / IGA** | Identity mapping, eligibility, access requests, reviews, desired state |
| **Identity Provider (IdP)** | Authentication and MFA/step-up; SSO session management |
| **PAM/PIM or JIT broker** | Orchestrates activation, duration, approval, and revocation |
| **Policy engine (PDP)** | Decides whether subject–action–resource–context is permitted |
| **Policy enforcement point (PEP)** | Blocks actions lacking an active grant/conditions |
| **SCIM/API connector** | Updates groups/roles/accounts on target apps when needed |
| **Resource server / cloud / database** | Where permissions are actually enforced |
| **Token/session/secret manager** | Issues, bounds, and revokes related credentials |
| **Audit/reconciliation** | Cross-checks requests, grants, usage, and revocation status |

~~~mermaid
flowchart TD
    HR[HRIS / JML] --> IAM[IAM / IGA]
    U[User / workload] --> IDP[IdP / Strong Authentication]
    IDP --> BROKER[JIT / PAM / PIM Broker]
    IAM --> BROKER
    BROKER --> PDP[PDP: eligibility + scope + time + SoD]
    PDP --> BROKER
    BROKER --> APP[Target API / SCIM / Cloud IAM]
    APP --> PEP[PEP / Resource Server]
    U -->|Requested action| PEP
    PEP --> POLICY[Active grant + RBAC/ABAC]
    APP --> AUDIT[Audit / Reconciliation]
    BROKER --> AUDIT
    PEP --> AUDIT
~~~

**Decision points and enforcement points may live in different systems.** The broker returning "approved" does not prove a cloud group or DB role updated. And a connector updating a group does not prove the API will deny once the grant expires.

## 5. How JIT access differs from JIT provisioning and JEA

Commonly confused terms:

| Term | Meaning | Example |
|---|---|---|
| **JIT access** | Grant/activate permissions when needed and only within proper scope/time | Engineer gets restart access for 30 minutes |
| **JIT provisioning** | Create an app account on first login/event | SaaS creates User on first SSO login |
| **Just-Enough-Administration (JEA)** | Restrict admin privileges to the minimal executable operations | Restart only one service via command proxy |
| **Privileged Access Management (PAM)** | Manage and control privileged access | Vaulting, session brokering, auditing |
| **Privileged Identity Management (PIM)** | Govern eligible/active privileged role states depending on platform | Eligible admin role with activation duration |
| **Break-glass** | Controlled emergency access procedure when normal mechanisms fail | Emergency account unlock with monitoring |
| **Time-bound access** | Permission with a time limit | Grant expires after 1 hour |

**Having an expiration date alone does not make access JIT.** Access auto-granted at the start of the year for an entire quarter scarcely meets "just in time." Conversely, JIT can combine **time-bound roles, per-command approvals, session proxies, or short-lived tokens**.

JIT access usually targets **privileged permissions**, yet also fits sensitive data access, contractors, or business operations needing separation of duties.

## 6. Determining eligibility before permitting activation

Eligibility should be managed as a conditional privilege:

1. **Verified identity:** durable `identityId`, accurately linked accounts.
2. **Valid relationship:** employee/contractor active, no active Leaver or suspension.
3. **Baseline role:** belongs to on-call group, DBA team, or authorized function.
4. **Completed training/prerequisites:** only when genuinely required by business policy.
5. **No SoD violation:** cannot self-grant or self-approve conflicting privileges.
6. **Qualified for tenant/resource:** same project, unit, or sponsored asset.
7. **Eligibility duration:** if tied to a time-bound assignment or rotation, do not keep permanently.
8. **Has owner/approver:** manager, resource owner, or appropriate security team.

### Eligibility must not be keyed on email

Display names, usernames, and emails can change or be reused. Rules must bind to verified **identity ID and relationship ID**; when an employee rejoins, never auto-preserve old role eligibility simply because the email matches.

### Risk-based eligibility

The same person may be eligible to view logs yet ineligible to export the production database. Eligibility must bind to **action and resource scope**, not merely a boolean "can request admin" flag.

## 7. JIT request and activation workflow

Recommended workflow:

1. **Create request:** specify identity/workload, action, resource, scope, reason, ticket, and needed duration.
2. **Verify identity/relationship:** via trusted JML sources; reject Leaver or suspended states.
3. **Check eligibility:** matching business role, tenant, resource, and prerequisites.
4. **Evaluate risk:** permission sensitivity, prod environment, data, timing, device posture, anomalies.
5. **Perform step-up/MFA:** if required by action, use sufficient assurance; never trust client-asserted claims.
6. **Approve:** manager, resource owner, or independent party per SoD when required by policy.
7. **Issue grant:** with ID, scope, from/until, policy version; never default to unbounded duration.
8. **Provision at target:** broker activates role, group, session proxy, or short-lived credential.
9. **Reconcile before notifying:** verify valid permissions operate strictly within scope.
10. **Monitor while active:** audit actions, risk alerts, and JML changes.
11. **Expire/revoke early:** block new actions, revoke sessions/credentials as needed.
12. **Readback:** verify target permissions and close request only when no policy-violating residual access remains.

### Sequence diagram

~~~mermaid
sequenceDiagram
    participant U as User
    participant IDP as IdP
    participant BROKER as JIT Broker
    participant PDP as Policy / Approver
    participant TARGET as Target System
    participant AUDIT as Audit
    U->>IDP: Sign in / MFA as required
    U->>BROKER: Request action + resource + duration + ticket
    BROKER->>PDP: Check eligibility, JML, SoD, and risk
    PDP-->>BROKER: Approved / Denied + conditions
    BROKER->>TARGET: Activate scoped grant
    TARGET-->>BROKER: Ack / permission status
    BROKER->>TARGET: Read back active permissions
    BROKER-->>U: Notify activated once verified
    U->>TARGET: Execute allowed action
    TARGET->>AUDIT: Log subject-action-resource-outcome
    BROKER->>TARGET: Revoke at expiry or JML
    TARGET-->>BROKER: Post-revocation state
    BROKER->>AUDIT: Reconciliation and closure
~~~

**Approval does not mean active. Active does not mean action succeeded. Revocation request does not mean resource denied.** Each milestone has distinct state, evidence, and failure modes.

## 8. Structuring request/grant data

A **JIT request** record can take the form:

~~~json
{
  "requestId": "jit-20261123-018",
  "identityId": "person-2046",
  "relationshipId": "employment-2046-v1",
  "targetSystem": "production-operations",
  "tenantId": "org-vn",
  "resourceId": "service-payments",
  "action": "service.restart",
  "requestedDurationMinutes": 30,
  "purpose": "INC-2026-1427",
  "reason": "Recover service after confirmed failure",
  "requestedAt": "2026-11-23T09:00:00+07:00",
  "requestState": "PENDING_APPROVAL"
}
~~~

Once policy and approvals pass, a **grant** can be recorded separately:

~~~json
{
  "grantId": "grant-6f13",
  "requestId": "jit-20261123-018",
  "subjectId": "person-2046",
  "targetSystem": "production-operations",
  "resourceId": "service-payments",
  "allowedActions": ["service.restart"],
  "effectiveFrom": "2026-11-23T09:06:00+07:00",
  "effectiveUntil": "2026-11-23T09:36:00+07:00",
  "status": "ACTIVE",
  "approvedBy": "person-7812",
  "policyVersion": "jit-prod-v4",
  "activationMethod": "TARGET_ROLE_BINDING",
  "evidenceRef": "audit-20261123-992"
}
~~~

This is an **illustrative internal schema**, not a standard structure for SCIM, OIDC, or a specific PIM/PAM product.

### Separating critical IDs

- **`IdentityId`/`subjectId`:** requesting principal; durable and namespaced.
- **`RelationshipId`:** employment relationship justifying the grant; may differ from `personId`.
- **`RequestId`:** business request awaiting approval.
- **`GrantId`:** active privilege needing revocation/reconciliation.
- **`Target resource ID`:** actual resource, not just an ambiguous service name.
- **`Policy version`:** rules applied at decision time.
- **`EvidenceRef`:** link to audit records, not a secret or token.

**Never store passwords, access tokens, private keys, or approval secrets in general governance records.**

## 9. Strong authentication and approval are not the same thing

Before activating high-risk privileges, you may require:

- **MFA or phishing-resistant authentication** such as FIDO2/WebAuthn, meeting accepted assurance levels.
- **Step-up authentication** close to activation time if the current session is too old or weak.
- **Compliant device posture** backed by verifiable MDM/EDR signals.
- **Approval** from an authorized party, especially for production access, sensitive PII, or funds transfer.
- **SoD checks** and limit/object policies.
- **Valid ticket/incident/change** as justification when required by process.

**MFA does not replace approval. Approval does not replace MFA.** An employee authenticating with a hardware security key does not gain authority to modify production; a manager agreeing does not let a weak session skip authentication checks.

### Self-approval risk

Requesters must not approve their own requests when separation of duties applies. SoD checks must inspect the **actual approver**, delegated approvals, reporting lines, and whether the approver account may be compromised.

### Time-bounded approvals and actions

An approval may apply only to **one specific request and window**. Never treat "approved last month" as permanent license for unlimited future privilege activations.

## 10. Scope and Just-Enough-Administration (JEA)

JIT reduces **how long a privilege is held**; JEA reduces **which actions can be performed**. Combining both prevents "needed to restart one service, got global root."

| Need | Overly broad privilege | Privilege to consider |
|---|---|---|
| View an application's logs | Global cluster administrator | `logs.read` in approved namespace |
| Restart a service | Full production admin | `service.restart` on exact service |
| Controlled DB config change | Database superuser | Narrow mediated command set or role |
| Approve invoices | Finance super-admin | `invoice.approve` by unit and limit |
| Export data for investigation | Data admin across all tables | `report.export` on exact dataset, with masking and expiry |
| Deploy an application | Admin across all cloud projects | Deploy on permitted service and environment |

**Scope must be enforced at the target system or PEP**, not merely written in a ticket. If a request says `namespace=payments` while the connector grants **`cluster-admin`**, it is no longer least privilege.

### Admin permissions need not equal business permissions

IAM staff may need **`user.disable`** without needing **`payment.approve`**; infrastructure engineers may need **`deployment.rollback`** without reading payroll. JIT must respect **separation of duties** and never legitimize shared `global-admin`.

## 11. JIT activation decision policy

A JIT policy can evaluate:

\[
PermitActivation = Eligible \land ActiveIdentity \land ScopeAllowed
\land AssuranceSatisfied \land ApprovalSatisfied \land NoSoDConflict
\]

This is a conceptual model; real policies add risk, temporal, ticket-source, and target-system conditions.

### Illustrative pseudocode

~~~text
function evaluateJitActivation(request, authenticatedSession):
    subject = loadTrustedIdentity(request.identityId)
    relationship = loadCurrentRelationship(request.relationshipId)
    eligibility = loadApprovedEligibility(subject, request.action)
    resource = loadTrustedTargetResource(request.targetSystem,
                                         request.resourceId)

    if not authenticatedSession.belongsTo(subject):
        return DENY

    if not relationship.isActiveAt(serverTime):
        return DENY

    if subject.lifecycleState in [LEAVER, SUSPENDED, DISABLED]:
        return DENY

    if not eligibility.allows(request.action, resource):
        return DENY

    if request.duration > policy.maximumDuration(request.action, resource):
        return DENY

    if not verifiedSessionAssuranceMeetsPolicy(authenticatedSession,
                                               request.action):
        return REQUIRE_STEP_UP

    if conflictsWithSeparationOfDuties(subject, request, resource):
        return DENY

    if policy.requiresApproval(request):
        if not verifiedIndependentApprovalExists(request):
            return PENDING_APPROVAL

    if not trustedRiskAndContextMeetPolicy(subject, resource):
        return DENY

    return PERMIT_ACTIVATION
~~~

**Pseudocode alone does not grant privileges**; the broker must execute activation at the target, verify readback, and store the grant. **`request.action`, `duration`, and `resourceId`** must be validated against catalog and policy, never interpolated raw into unverified admin commands.

### Default deny

When eligibility is absent, policy evaluation errors, Leaver state is unreadable, or approver verification fails, **never auto-activate sensitive privileges**. Open an incident/support escalation or pre-defined break-glass path instead of skipping checks.

## 12. Duration, leases, usage limits, and renewal rules

JIT commonly relies on a **lease**: access is valid only between **`effectiveFrom`** and **`effectiveUntil`**.

### Time-boundary semantics

A clear definition:

\[
Valid(t) \iff effectiveFrom \leq t < effectiveUntil
\]

**`effectiveUntil`** is an **exclusive bound**: at or after that instant, the grant is no longer a valid Permit basis. Use **trusted server clocks**, consistent timezones, and skew handling.

### Useful bounds

| Limit | Meaning |
|---|---|
| **Maximum duration** | Prevents users from picking indefinite lifetimes |
| **Earliest activation** | Prevents activating before approval/relationship takes effect |
| **Maximum concurrent grants** | Limits simultaneous privileged sessions |
| **One request per purpose** | Prevents reusing approvals across unrelated tasks |
| **Idle timeout** | Closes inactive proxy sessions where appropriate |
| **Maximum action count** | Limits operation count if architecture supports |
| **No silent renewal** | Renewals re-check policy, relationship, and approval as needed |
| **Early termination** | Incident closure, risk spikes, Mover/Leaver terminate before expiry |

Never assume **grant TTL expiration** kills issued tokens/sessions unless the target checks expiration at runtime. TTL must be **enforced** at PEP/RS/PAM or via privilege revocation and bounded credential issuance.

### Renewals

An extension request must never silently promote into standing access. Re-check **current JML status, ongoing task justification, cumulative duration, approvals, and executed actions**. Organizations should enforce policies limiting endless chained activations.

## 13. Actual provisioning: groups, roles, session proxies, or short-lived credentials?

There are multiple activation models with differing revocation characteristics.

| Model | Provisioning mechanism | Specific risk |
|---|---|---|
| **Temporary group membership** | Adds user to a group mapped to permissions | Group sync/cache lag; old tokens keep claims |
| **Temporary role binding** | Assigns scoped role in cloud or app | Role bindings can linger past deadline without cleanup |
| **Session brokering** | PAM opens a controlled session to target | Must monitor and genuinely close sessions |
| **Short-lived credential** | Issues time-limited token/certificate | Credentials may live until `exp`, not always instantly revocable |
| **Per-command authorization** | Gateway checks action before each command | Must cover all command paths and stop bypasses |
| **Database temporary grants** | Activates DB role/rights for duration | Pooled connections/old sessions may retain rights |
| **SaaS entitlement API** | Grants role via SCIM or vendor API | Eventual consistency; sessions remain unrevoked |

### Do not equate "sent grant" with "access active"

If a connector times out after adding a role, the mutation may already have succeeded. **Read back** or query status before retrying blindly and causing duplicates or scope expansion. On failure, record **`FAILED`/`PARTIAL`** rather than faking Active status.

## 14. JIT revocation: must block actions, not just delete records

Revocation is where JIT systems most often expose gaps. At least these distinct steps apply:

1. **Stop issuing new grants:** eligibility or policy no longer permits.
2. **Mark grant inactive:** broker blocks reactivation from the old request.
3. **Remove target privileges:** role bindings, group memberships, direct grants.
4. **Revoke privileged sessions:** close PAM or app sessions.
5. **Handle OAuth access/refresh tokens:** block token usage per capabilities and token type.
6. **Invalidate machine credentials:** secrets, certificates, or API keys tied to the grant.
7. **Block actions at PEP/RS:** essential when targets cache data or tokens remain valid.
8. **Readback and audit:** verify no policy-violating execution path remains.

### JWTs and sessions are critical exceptions

A **JWT access token** issued while the grant was Active may remain valid by signature and `exp` after the JIT role expires. If the API checks only signature/`exp` and trusts old role claims, real access continues. Apply **suitable TTLs, live permission checks, introspection, denylists, or refresh mechanisms** per architecture.

**Adding a role to a SCIM group and later removing it** does not prove apps revoked sessions/tokens. Apps can keep local sessions and cached permissions. For sensitive privileges, the goal is **requests no longer accepted** from the policy cutoff—not just "membership removal succeeded."

### Verifying revocation

A practical checklist reconciles:

- Grant in broker has status **`EXPIRED`/`REVOKED`**.
- Target group/role no longer assigns that person.
- PEP denies the JIT action without an Active grant.
- Privileged sessions are closed or blocked.
- Related tokens/credentials handled within product limits.
- No direct grants or local privileges remain residual.
- Any exception carries an owner, deadline, and mitigation.

## 15. JIT in RBAC, ABAC, PBAC, and ReBAC

JIT does not replace existing authorization models.

### With RBAC

**Roles** group permissions. A user may be **eligible** for **`DB_OPERATOR`**, yet the role is **active** only during an approved window. Never grant **`GLOBAL_ADMIN`** when only one permission on one database is needed.

### With ABAC

**ABAC** checks dynamic conditions: tenant, project, time, data classification, session state, and device. An Active grant is one policy attribute/relationship, not the sole criterion.

### With PBAC

A **Policy-Based Access Control** engine can evaluate:

~~~text
permit request if
    identity.lifecycleState == ACTIVE
    and grant.status == ACTIVE
    and grant.subjectId == identity.id
    and grant.resourceId == request.resourceId
    and request.action in grant.allowedActions
    and grant.effectiveFrom <= trustedNow
    and trustedNow < grant.effectiveUntil
    and session.assuranceMeetsPolicy
    and resource.tenantId == identity.tenantId
    and noSeparationOfDutiesConflict
~~~

This is **pseudocode**, not a specific product's language. A Permit result only means policy allowed access under trusted data at evaluation time.

### With ReBAC

Grants can rely on relationships like **`onCallFor(service)`** or **`incidentResponderFor(incident)`**. Relationships need owners and expiration. Prevent users from self-asserting "I am on-call" to bypass policy.

**RBAC determines functional capabilities, ABAC/ReBAC determine scope and relationships, PBAC combines conditions, and JIT bounds activation timing and workflow.**

## 16. Integrating IdP, SSO, SCIM, and OAuth

### IdP/SSO

The IdP authenticates users, can enforce **phishing-resistant MFA**, and supplies session/federation assertions. The JIT broker consumes trusted auth evidence for activation, yet **SSO login never auto-grants admin rights**.

### SCIM and target applications

SCIM typically syncs users/groups and can **activate or remove a JIT group** if the service provider supports it. However, verify group handling, propagation delay, and SaaS role semantics.

**SCIM `active=true/false`** controls user account status; never toggle the whole account just to JIT a narrow privilege. **`SCIM User.groups` is usually read-only** in the core schema; update membership via **`Group.members`** or vendor APIs as appropriate.

### OAuth 2.0 / OIDC

OAuth access tokens can carry scopes or granted-role claims; **OIDC ID tokens are for client login**, not API authorization. JIT must address **scope/audience, token TTL, revocation, and stale claims**. Never treat "token minted while role was Active" as proof the role remains Active on later requests.

### Governing independent access paths

An account may hold **SSH keys, PATs, API keys, local admins, VPN sessions, or DB connections** bypassing IdP/SCIM. Include them in reviews and revocation, especially when JIT privileges or JML relationships end.

## 17. JIT for cloud, Kubernetes, databases, and SaaS

Platforms model permissions and expirations differently. Never assume one JIT tool can reuse the same API across all targets.

| Environment | Example JIT need | Key control |
|---|---|---|
| **Cloud IAM** | Activate ops role for a project/subscription | Resource scope, TTL, session/token handling |
| **Kubernetes** | Edit namespace resources during incident | `RoleBinding`/`ClusterRoleBinding`, audit, avoid `cluster-admin` |
| **Database** | Run approved data-fix query | DB role, proxy, allowed statements/objects, connection lifecycle |
| **SaaS** | Activate tenant admin role | API/group mapping, local sessions, readback |
| **CI/CD** | Deploy production per change | Pipeline identity, artifact integrity, approval, expiry |
| **Privileged SSH/RDP** | Enter host for incident recovery | PAM session brokering, policy-aligned recording, command limits |
| **Data platform** | Time-bound sensitive dataset export | Classification, masking, row/object authorization |

### Kubernetes: scope hazards

An engineer needs to fix a deployment in **namespace `payments`**. Granting **`cluster-admin`** for 15 minutes is still overly broad. Prefer namespaced `Role`/`RoleBinding`, command proxies, or specific action policies. Evaluate **escalation permissions** like creating privileged pods, editing RBAC, or reading secrets—not merely role names.

### Database: open-session privileges

Removing a DB role at expiry may not strip permissions from an existing connection across every DBMS. Understand target **session, transaction, pooling, and authorization-cache** behavior and design matching session teardown.

### Time-bound cloud credentials

Short-lived tokens/certificates may not support instant per-token revocation on every platform. For emergency cutoffs, enforce **controls at the enforcement point**, session policies, or resource access cuts—never promise revocation SLAs the platform cannot uphold.

## 18. JIT access in the Joiner lifecycle

Joiners do not automatically need special privileges right away. Separate:

- **Baseline access:** minimal rights for daily duties.
- **JIT eligibility:** ability to request privileges when business need arises and prerequisites are met.
- **JIT activation:** temporary rights turned on only upon valid request.

### Joiner workflow

1. HRIS verifies identity, relationship, position, and **`effectiveAt`**.
2. IAM/IGA prepares IdP account and baseline permissions via RBAC/ABAC.
3. New hire completes MFA/passkey enrollment and required checks.
4. Business owner defines **which JIT rights may be requested**, without activating them by default.
5. PAM/PIM/JIT broker syncs eligibility from authoritative sources.
6. Activate permissions per policy only when a real request has purpose.
7. Read back to verify baseline and JIT separation is intact.

### Before start date

Accounts/eligibility may be staged before start date, yet **never allow someone without an effective relationship to run privileged actions** unless explicitly allowed by policy. "Account provisioned" is not authorization to activate JIT ahead of `effectiveAt`.

## 19. JIT access in the Mover lifecycle

Mover alters role, department, project, tenant, data tier, or trust context. This creates **privilege accumulation** risk if new eligibility is added without stripping old eligibility.

Example: Lan transfers from **Sales Operations** to **Finance Analysis**.

| Permission type | Before Mover | Desired after Mover |
|---|---|---|
| Baseline role | Sales-Reader | Finance-Reader |
| JIT eligibility | CRM-Export-Operator | Finance-Data-Operator if approved |
| Active JIT grant | CRM export until 17:00 | **Revoke early** if old function is no longer valid |
| SoD | Cannot alter IAM permissions | Constraint preserved |
| MFA | Per Sales risk | May raise assurance for sensitive Finance data |

### Steps to take

- Consume the **latest Mover event** from an authoritative source.
- Recompute **desired eligibility** and active grants.
- Remove old-role eligibility and terminate unjustified **active grants** without waiting for `exp` if policy requires.
- Update target groups, roles, and permissions via connectors.
- Inspect tokens/sessions carrying old scopes and roles.
- Check SoD when granting new eligibility; never leave one user eligible for two conflicting roles without controls.
- Reconcile that old actions are denied and new scoped actions are allowed.

**Mover is not just renaming a role in IAM.** Open PAM sessions or pre-Mover cloud credentials can continue exercising access and must be included in revocation plans.

## 20. JIT access in the Leaver lifecycle

**Leaver** must terminate both **eligibility** and **active JIT grants**, and clean up issued privileged sessions/credentials.

### Layered runbook

| Layer | Action | Evidence to verify |
|---|---|---|
| **HRIS/IGA** | Verify person, `relationshipId`, `effectiveAt`, Leaver type | Authoritative event, version |
| **Eligibility** | Remove JIT activation eligibility across all systems | Cannot request/activate new grants |
| **Active grants** | Revoke all grants tied to the ended relationship | Grant state and target readback |
| **IdP/SSO** | Disable/block login and handle sessions | IdP status and critical RPs/SPs |
| **PAM/PIM** | Close privileged sessions, revoke temporary roles | Session state, role assignments |
| **SCIM/API** | Deprovision accounts/groups/entitlements | Observed state at application |
| **Tokens/credentials** | Handle access/refresh tokens, SSH keys, PATs, certs, secrets | Resource servers no longer accept |
| **Direct grants/local admin** | Remove out-of-catalog privileges | Inventory and readback |
| **Audit/reconciliation** | Verify no privileged actions remain | Finding/ticket, owner, deadline |

### Common mistake

An employee holds active `production-admin` until 18:00 yet departs urgently at 16:30. If the JIT broker relies only on `exp=18:00` without handling Leaver, they can still operate for 90 minutes. **Leaver events must invalidate grants ahead of expiry** per policy.

### One person with multiple relationships

If someone is simultaneously an employee and a contractor for an approved service, ending one relationship need not delete all accounts. IAM must track **which permissions and grants belong to which `relationshipId`**—revoking the right scope without letting another relationship inherit terminated rights.

### Do not rely solely on the broker

Even if the broker says `REVOKED`, if the target keeps the role or the API accepts old tokens, **Leaver is not verified complete**. Open an owned exception with compensating blocks if immediate revocation is impossible.

## 21. Rejoiner: do not automatically restore historical JIT rights

Someone who leaves and returns may link to their **original identity record** for history, yet:

- The new engagement must be verified with a new `effectiveAt` and new role.
- Prior eligibility must not auto-reopen.
- Old grants stay expired/revoked; approvals must not be reused.
- Authenticators, sessions, and credentials must be evaluated/enrolled per policy.
- Resource ownership and tenant bindings must be checked.
- SoD/JIT policies must evaluate the new duties rather than copying all prior permissions.
- Reconcile target accounts so local admins or special roles do not resurrect.

**Same person does not mean same authorization.** This is a vital boundary in Joiner–Mover–Leaver.

## 22. JIT for service accounts, bots, and workloads

Non-human identities can need short-lived permissions yet **lack a direct HRIS person lifecycle**. JIT must rely on **workload identity**, owners, and other authoritative sources.

### Example

A CI/CD pipeline runs a production deploy after change approval. The pipeline uses workload federation to obtain **short-lived credentials/tokens** strictly for the service and environment being deployed; it never stores a global `cloud-admin` key in CI secrets.

| Question | Solution |
|---|---|
| **Which workload?** | Based on verified workload ID/attestation/registry |
| **Who is accountable?** | Team owner, approver, and escalation contact |
| **Which action?** | `deploy`, `artifact.read`, `secret.read` within scope |
| **When?** | Only during valid workflow/change |
| **Which credential?** | Prefer managed identity/federation, short-lived tokens/certs |
| **Auto-revoke?** | Job completion, lease expiry, or policy block |
| **After owner Leaver?** | Transfer owner, review secrets/grants and workload approvals |
| **Reconciliation?** | By client ID, role, scope, session, and token |

**Never create a shared employee account for a bot to log in via SSO**, nor blindly delete a needed active workload when its human owner leaves. Transferring ownership and reviewing rights differ from decommissioning the workload itself.

### JIT for database maintenance jobs

A job may read selected tables or run an approved migration briefly. If its credential leaks while valid only for the right resource and finite window, risk shrinks. Still govern **credential issuance, secret logging, job execution context, and in-DB permissions**.

## 23. JIT for contractors, partners, and delegated privileges

Contractors may need access to one system during maintenance and should not hold standing admin rights.

### Recommended conditions

- **Sponsor/owner** of the contractor relationship and contract end date.
- **Identity proofing** and trusted account/federation per risk.
- **Eligibility** for maintenance actions/resources only, not all apps.
- **Approval and SoD** by someone other than the contractor.
- **MFA and device posture** per enterprise policy.
- **Session monitoring/recording** where appropriate and privacy-compliant.
- **Short duration**, closing automatically upon job completion or contract end.
- **Coordinated revocation** across IdP, broker, and target systems, handling remaining credentials and sessions.

### Do not rely only on contract end dates

Employee HRIS systems may lack complete contractor/partner records. IAM must ingest events from an appropriate **contract or sponsor registry**; otherwise contractor JIT eligibility can survive past termination undetected.

## 24. Break-glass and emergency privileges

**Break-glass** is controlled emergency access when standard workflows cannot meet urgent operational needs or are unavailable. It **must never be a permanent Permit-all backdoor**.

### How it differs from routine JIT

| Criterion | Routine JIT | Break-glass |
|---|---|---|
| **Condition** | Eligibility/approval/MFA per standard flow | Defined emergency criteria |
| **Approval** | May occur pre-activation | May use pre-approved alternative mechanism |
| **Scope** | Narrowly bound to task | Still minimal as feasible; occasionally broader |
| **Duration** | Clear time limit | Time-bound, ends when incident closes |
| **Monitoring** | Standard audit and risk alerts | Heightened audit/alerts and post-incident review |
| **Credential** | Issued on demand | Often pre-protected, retrieved via controlled procedure |
| **Review** | Periodic review | Reviewed after every use plus periodic drills |

If IdP/PIM goes down, a break-glass flow entirely dependent on that same IdP/PIM may **fail to work**. Test the actual recovery path and protect secrets in a vault or equivalent trusted store.

**Break-glass does not disable SoD or auditing unconditionally.** Any mandatory relaxation requires documented justification, heightened monitoring, and post-event accountability.

## 25. Common threats and pitfalls

| Mistake or risk | Consequence | Control |
|---|---|---|
| **Treating Eligible as Active** | Privileges usable without requesting | Enforce grant Active per specific request |
| **Standing global admin "for convenience"** | Massive exposure window and blast radius | Scoped JIT and JEA |
| **Arbitrary user-picked durations** | Access lasts indefinitely or far too long | Max TTL by action/risk |
| **Self-created approvals** | SoD bypass | Verify approver identity and separate duties |
| **Trusting client-supplied ticket ID** | Fake ticket unlocks production | Validate tickets in authoritative system |
| **Skipping MFA at activation** | Attacker with weak session self-elevates | Step-up and session assurance |
| **Removing role without closing session** | Operations continue in old session | Session revocation and target enforcement |
| **Residual JWT role claims** | Token keeps working past grant expiry | TTL/state checks/denylists per capability |
| **PDP using stale HRIS attributes** | Mover/Leaver still Permitted | Lifecycle events/versions, cache invalidation |
| **Retrying activation after timeout** | Duplicate grants or widened access | Readback, idempotency, correlation |
| **Activation/revocation race** | Stale job re-opens revoked rights | Versioning/fencing and source state checks |
| **Over-privileged connector** | Leaked secret enables mass admin grants | Least privilege, vaulting, rotation, audit |
| **Wrong-tenant role binding** | Cross-customer resource access | Verified tenant/resource IDs |
| **UI-only JIT without backend enforcement** | Direct API calls ignore expiry | PEP at every enforcement point |
| **No owner for failed revokes** | Lingering excess privilege | Escalation, compensation, SLA |
| **Ignoring local credentials** | Non-SSO access stays open | Multi-layer inventory and revocation |
| **Unbounded auto-renewals** | JIT morphs into standing access | Renewal policy and alerts |
| **Abusing break-glass** | Bypassing normal approvals | Distinguish use cases, alert, post-review |
| **Conflating workloads and users** | Bots hold human-level privileges | Separate workload identities and policies |

**Short duration does not mean absolute safety.** Five minutes of `global-admin` can still cause catastrophic damage unless actions are constrained and monitored.

## 26. Auditing, evidence, and JIT effectiveness metrics

### What should be logged?

One request can emit multiple events:

- **`EligibilityGranted`/`EligibilityRevoked`**: who qualified, approved by whom, from which source.
- **`ActivationRequested`**: subject, resource, action, purpose, `requestedDuration`.
- **`StepUpCompleted`**: assurance evidence verified by IdP/PEP.
- **`ActivationApproved`/`Denied`**: approver, policy version, reason.
- **`GrantActivated`**: target ID, scope, actual `effectiveFrom`/`Until`, readback.
- **`PrivilegedActionExecuted`**: action, resource, correlation ID, outcome.
- **`GrantExpired`/`Revoked`**: trigger, timestamp, actor.
- **`TargetRevocationObserved`**: evidence privilege was removed/blocked.
- **`ReconciliationFinding`**: drift, risk level, owner, deadline.
- **`Exception`/`BreakGlassUsed`**: justification, monitoring level, post-use review.

Illustrative audit record:

~~~json
{
  "eventId": "jit-audit-20261123-052",
  "grantId": "grant-6f13",
  "subjectId": "person-2046",
  "relationshipId": "employment-2046-v1",
  "targetId": "service-payments",
  "action": "service.restart",
  "policyVersion": "jit-prod-v4",
  "decision": "PERMIT",
  "grantState": "ACTIVE",
  "decisionAt": "2026-11-23T09:06:00+07:00",
  "expiresAt": "2026-11-23T09:36:00+07:00",
  "correlationId": "req-441d",
  "observedTargetState": "SCOPED_ROLE_ACTIVE",
  "purposeRef": "INC-2026-1427"
}
~~~

This is an **illustrative internal schema**, not a universal tool standard. Never log **passwords, bearer tokens, refresh tokens, private keys, recovery codes, or session contents containing sensitive data** in ordinary logs. Privileged session recordings, if used, must follow access-control, retention, and privacy policies.

### Useful JIT metrics

| Metric | Measures | Meaning |
|---|---|---|
| **Standing privileged accounts** | Accounts holding permanent admin rights | Continuous privilege risk |
| **Eligible vs. Active grants** | How many eligible vs. timely Active | Usage level and potential exposure |
| **Median activation duration** | Actual Active duration of grants | Spots overly long grants |
| **Unused activation rate** | Activated without executing the action | Eligibility/policy may be too broad |
| **Approval bypass rate** | Exceptions skipping standard approval | Separate break-glass from violations |
| **Time to activate** | Valid request to target readiness | Operational UX and efficiency |
| **Time to revoke** | End request to target blocked | Gauges residual access |
| **Expired-but-active findings** | Expired grants still present at targets | Critical risk |
| **Mover/Leaver revocation lag** | Delay blocking access after JML event | Automation improvement target |
| **Scope violations** | Target rights exceeding requested action/resource | Least privilege failure |
| **Orphan eligibility/grants** | Access missing owner, relationship, or purpose | Governance cleanup needed |
| **Emergency/break-glass usage** | Usage count and reasons | Diagnoses fallback dependency |
| **Audit coverage** | % of systems with complete evidence | Bounds compliance claims |
| **Failed revocation aging** | Age of unclosed findings | Remediation capacity |

Never measure success by **how many grants were issued**. The goal is right permission, right time, fewer standing privileges, and proving **permissions expire on schedule**.

## 27. Testing JIT: Permit and Deny cases

Test suites must cover **denial conditions** and asynchronous distributed failures, not just happy paths.

| Scenario | Condition | Expected result |
|---|---|---|
| Eligible, right task | Active employee, valid approval/MFA, narrow scope | Activated within approved TTL |
| Not eligible | User absent from eligible list | DENY |
| Insufficient MFA | Session lacks assurance | `REQUIRE_STEP_UP` or deny |
| Self-approval | Requester equals approver where forbidden | DENY |
| Wrong tenant | Action requested on another tenant's resource | DENY |
| Exceeds max duration | Requests 24h when policy caps at 1h | DENY or enforce adjustment via workflow |
| Request expired | Activation runs past request validity | Do not activate |
| Grant expired | Action requested at `effectiveUntil` | DENY |
| Mid-window Mover | Old role no longer valid | Revoke old grant/block action |
| Urgent Leaver | Employee departs before TTL ends | Revoke immediately per SLA and verify |
| Unexpired old token | JWT carries prior JIT role | RS must not keep Permitting against policy |
| Open PAM session | Role revoked while session remains open | Session closed or action blocked |
| Activation timeout | Target API granted yet response lost | Readback, no blind duplicate retry |
| Revocation timeout | Unclear if role was removed | Readback and escalation |
| Out-of-order events | Old activation job runs after Leaver | Blocked by version/fencing |
| Broker/PDP unavailable | Unable to verify conditions | Do not auto-grant sensitive rights |
| Break-glass | Standard flow down, valid emergency | Only controlled special path, audited |
| Bot owner Leaver | Workload valid, old owner departed | Transfer owner and review, never leave ownerless |
| Resource scope changed | Resource moved tenant/project | Old grant cannot bypass new scope |

### Testing layers

1. **Policy unit tests** for eligibility, approval, SoD, and TTL.
2. **Integration tests** across IdP/MFA, HRIS/JML, broker, SCIM/API, and targets.
3. **Conformance/negative tests** for expired/disabled users, cross-tenant, and direct API calls.
4. **Race tests** for activation racing revocation/Leaver.
5. **Session/token tests** for credentials outliving grant expiry.
6. **Failure injection** for timeouts, HTTP 429, 5xx, stale caches, and unavailable connectors.
7. **Audit tests** linking request–grant–action–revoke–readback.
8. **Disaster recovery tests** for break-glass and post-incident teardown.

**Creating a grant and waiting for TTL to pass without testing an actual call afterward does not prove revocation.**

## 28. Incident runbook when JIT fails to activate or revoke

### Branch A — Fails to activate

1. Check **`identityId`/`relationshipId`** and JML source status.
2. Verify user is **eligible** for the exact action/resource needed.
3. Inspect **IdP/MFA, session assurance, approval, SoD, and ticket**.
4. Check which decision the broker returned under which **policy version**.
5. If Permitted yet not Active, check connector, tenant, role mapping, and errors.
6. On timeout, read back target before retrying.
7. If Active at target yet returning HTTP 403, check action/resource scope, stale sessions/tokens, and local authorization.
8. Never fix the issue by assigning standing `global-admin`.

### Branch B — Fails to revoke on time

1. Prioritize **blocking risky actions** at enforcement points if possible.
2. Identify grant, target resource, related sessions/tokens, and **`effectiveUntil`/revoke trigger**.
3. Verify whether broker transitioned state and connector ran removal in the right tenant.
4. Read back roles/groups/direct grants at target.
5. Check PAM/app sessions and tokens carrying stale claims/rights.
6. Apply appropriate supplemental revocation; for self-contained tokens, account for real revocation limits.
7. Open a finding with **owner, risk, SLA, workaround, correlation ID, and evidence**.
8. Close only when no policy-violating action remains within verified scope.

### Branch C — Leaver can still use JIT privileges

This is a risk-prioritized incident. Immediately inspect **identity disablement, eligibility, Active grants, PAM sessions, app sessions, access tokens, local credentials, and SoD**. Never wait for a nightly cleanup batch when policy requires immediate revocation.

## 29. End-to-end scenario: JIT across Joiner–Mover–Leaver

Suppose **Lan** is hired into Operations, later transfers to Finance, and eventually leaves. The company uses an MFA-enabled IdP, IGA, a JIT broker, and a SaaS app provisioned via SCIM.

### Phase 1 — Joiner

HRIS emits Joiner with **`personId=person-2046`**, `relationshipId`, and start date. IAM creates the IdP account, completes security-key enrollment, and grants routine log-reading rights. Lan receives **eligibility** to request **`service.restart`** for Operations services, with **no standing `production-admin`**.

### Phase 2 — Incident activation

When `service-payments` fails, Lan files an incident and requests restart rights for 30 minutes. The broker verifies active account, eligibility, ticket, MFA, and approval. The grant activates strictly for that service. Lan restarts the service, and the API logs **subject, action, resource, grant, and outcome**.

When the incident closes after 12 minutes, the broker revokes the grant early. If target sessions stay open or the role lingers, the system continues remediation rather than marking fully revoked.

### Phase 3 — Mover

Lan moves to Finance. IAM removes Operations restart eligibility and cancels Active grants from the old role. Lan receives Finance baseline rights and becomes eligible for time-bound report export under the new policy. An old token carrying Ops claims cannot keep restarting services if the resource server properly enforces current state.

### Phase 4 — Urgent Leaver

HRIS emits immediate Leaver. IdP blocks login, and the JIT broker disables all eligibility and grants tied to the ended relationship. SCIM/API deprovisions accounts and groups. The IAM team also checks PAM sessions, tokens, keys, and directly assigned local admins. A SaaS target failing removal due to HTTP 429 enters **`PARTIAL`**, retries with backoff, and receives interim blocking controls.

### Phase 5 — Rejoiner

If Lan returns in another unit, IAM may reuse the old `identityId` for history, yet must verify the **new relationship and current policy**. Old Ops eligibility, incident approvals, and grants never return automatically. New JIT privileges must be granted strictly from current duties.

### Key takeaways

**JIT is not just "turning on admin for a few minutes."** It is a lifecycle of **request → evaluate → approve → activate → enforce → expire/revoke → verify**, governed by identity status, permission scope, sessions/tokens, and real target state.

## 30. Secure JIT implementation checklist

1. **Clear definitions:** distinguish JIT access, JIT provisioning, JEA, PAM/PIM, and break-glass?
2. **Identity:** do `subjectId`/`relationshipId` come from trusted sources rather than reusable emails?
3. **Baseline vs. eligible:** are minimal standing rights separated from JIT-requestable eligibility?
4. **Eligible vs. Active:** do APIs refuse to execute privileges merely because a user is eligible?
5. **Action catalog:** are permissions described by business actions and specific resources?
6. **Scope:** are tenant, project, namespace, environment, dataset, or commands constrained?
7. **Time:** are `effectiveFrom`/`effectiveUntil`, max TTL, expiry, and renewal rules defined?
8. **MFA:** do sensitive privileges enforce step-up or phishing-resistant authentication per policy?
9. **Approval:** are approver, SoD, ticket, purpose, and risk verified?
10. **Grant ID:** do requests/grants have unique IDs, correlation, and versioning against duplicate retries?
11. **Provisioning:** do connectors/PAM/SCIM/APIs provision exact target rights with readback?
12. **Enforcement:** do PEPs/backends check ACTIVE grants, scope, and time on actual operations?
13. **Sessions:** are privileged sessions handled upon grant expiry/revocation?
14. **Tokens:** do JWTs/opaque tokens, refresh tokens, and permission caches stop residual access?
15. **Joiner:** are privileges blocked before effective start date and conditions?
16. **Mover:** are old eligibility and unjustified Active grants removed?
17. **Leaver:** is new issuance halted and grants, sessions, tokens, and independent credentials revoked?
18. **Rejoiner:** are historical eligibility/approvals/grants prevented from auto-restoring?
19. **Non-human:** do workloads have dedicated owners, short-lived credentials, scopes, and lifecycles?
20. **Contractors:** are contract end dates and sponsors wired into policy?
21. **Break-glass:** is the emergency path controlled, alerted, and post-reviewed?
22. **SoD:** are requesters blocked from self-approving or holding conflicting rights against policy?
23. **Failure cases:** are timeouts, rate limits, retries, out-of-order events, and partial revokes handled?
24. **Testing:** are expired grants, stale tokens, Leaver, cross-tenant, and API bypasses tested?
25. **Audit:** can requests, approvals, grants, actions, revocations, and readbacks be linked?
26. **Metrics:** are standing privileges, time-to-activate, time-to-revoke, and expired-but-active tracked?
27. **Reconciliation:** is **effective access** verified blocked rather than trusting broker status alone?

### Key takeaway

**Just-in-time access means granting or activating the right permission, for the right resource, at the right time, and for a duration short enough for the task, rather than keeping standing privileges.** JIT designs must distinguish **eligible** from **active grants**, enforce **MFA/step-up, approvals, SoD, scope, and TTLs**, govern **sessions/tokens**, and reconcile state at enforcement points. In **Joiner–Mover–Leaver** management, JIT achieves true **Least Privilege** only when old permissions are revoked after Mover or Leaver, expired grants no longer permit actions, and access paths outside **IdP/SSO/SCIM** are inspected to prevent **residual access**.
