# Using Admin for Everything: An Anti-Pattern in IAM Identity Lifecycle Management

## 1. When an Administrative Account Becomes a Daily Work Account

In **Identity and Access Management (IAM)**, an administrative (*privileged/admin*) account is an identity capable of high-impact actions: creating/deleting users, modifying policies, assigning roles, reading secrets, deploying applications, changing production configurations, or accessing sensitive data. Such privileges must be granted and used within controlled boundaries.

**"Using admin for everything"** is the anti-pattern where a user routinely uses a highly privileged principal for tasks that do not require those privileges: reading email, browsing the web, writing documents, messaging, coding, viewing dashboards, handling tickets, or routine operations. A related variant occurs when automated services run as `root`, `Administrator`, database superuser, or a service principal holding environment-wide rights despite needing only a few operations.

The crux is not whether the username contains `admin`: one must evaluate **actual effective permissions**, how long they stay active, and usage context. An ordinarily named account assigned the `OrganizationOwner` role carries equivalent risk.

This anti-pattern violates or weakens:

- **Least privilege**: granting only the exact permissions needed for a specific task.
- **Separation of duties (SoD)**: preventing one principal from easily requesting, self-approving, and executing every major change.
- **Privilege separation**: keeping routine work isolated from privileged sessions capable of altering systems.
- **Accountability and auditing**: tying each sensitive action to a human actor, reason, session, and authorization decision.
- **Joiner–Mover–Leaver (JML) lifecycle management**: ensuring privileges are granted, reviewed, and revoked by role rather than persisting across staff changes.

This lesson aims to identify "admin everywhere" symptoms, analyze risks, design standard and privileged account models, organize Just-in-Time access, verify implementations across IdP/SSO/SCIM/RBAC/ABAC/PAM, and establish migration and audit methods.

## 2. A Typical Scenario

Huy handles platform operations. To "avoid switching accounts," Huy stays logged into his workstation and browser all day as `huy-admin`, an account holding production cloud admin, user management, and secret-reading rights. One morning, Huy clicks a link in an email and signs into a phishing site. If credentials or sessions are stolen, an attacker can act within the **same privileged context** to compromise critical resources.

Suppose subsequent events are detected:

```text
09:05 actor=huy-admin app=webmail action=OPEN_LINK
09:11 actor=huy-admin app=cloud-console action=CHANGE_IAM_POLICY
09:13 actor=huy-admin app=secret-vault action=READ_SECRET
09:15 actor=huy-admin app=production action=STOP_SERVICE
```

The log shows only the principal and actions, not yet proving whether Huy or someone else acted. Yet it exposes the flaw: **routine work and infrastructure-altering power shared the same identity**.

A better design:

1. Huy uses `huy` for daily work; this principal cannot modify IAM policies or read production secrets.
2. When a change ticket arises, Huy requests activation of the appropriate admin role for one session or bounded window via PAM/PIM/JIT.
3. The system enforces strong authentication, policy checks, device posture, justification, and risk-based approval.
4. Once the window or task ends, privileges and related sessions are revoked; logs record the actor, resource, action, and request ID.

Key point: **merely splitting two usernames while both hold standing admin rights is insufficient**. The goal is reducing effective privileges in daily work and tightly controlling when elevation activates.

## 3. Distinguishing Common Forms

| Form | Symptom | Where to fix? |
|---|---|---|
| Using `root` or `Administrator` as a personal account | Browsing, running editors, reading email with supreme OS privileges | Use a standard account; elevate under control for specific tasks |
| Using a cloud admin account all day | Organization/Subscription Admin role stays active across dashboards and general apps | Narrow-scope RBAC, eligible roles/JIT, separate admin sessions |
| Using database superuser for applications | Backend connects to DB with schema drop/create and full-table read rights | Separate runtime roles, migration roles, and DBA emergency roles |
| Running CI/CD with a human admin user | Pipeline uses a personal access token with org-wide rights | Use workload identities and environment-scoped deployment roles |
| Sharing one admin account | Multiple people know the same password; logs show only `admin` | Issue individual identities, PAM with attribution, plan to retire shared accounts |
| "Temporary" privileges without expiration | High role granted during an incident and kept forever | Enforce expiry/JIT and revoke on ticket closure |
| Cross-environment admin | One account holds admin in production, dev, test, and other tenants | Split roles by environment, resource, and responsibility |

An **admin account** may be a dedicated individual account, a temporarily activated role, an on-demand elevated right, or a break-glass account. Implementation depends on the platform, yet every option must prevent high privileges from sitting exposed during routine daily activity.

## 4. Why Do Organizations Fall Into This Anti-Pattern?

### 4.1. Short-Term Convenience

Administrators dislike switching sessions or requesting approvals for every configuration tweak. Slow access workflows, poorly scoped roles, or complex admin UIs make "highest privilege" feel like the fastest workaround.

### 4.2. Only One Default Role Exists

Legacy apps sometimes offer only `admin` and `viewer`. Operators end up using admin even when merely viewing logs or running a support command. This is an application design limitation requiring compensating controls until improved.

### 4.3. "Grant Broadly to Get Unblocked"

When developers hit a permission error, responders often attach a higher role instead of identifying the exact action/resource needed. Over repeated incidents, accounts accumulate far broader permissions than required, persisting across Movers and other projects.

### 4.4. Missing Owners or Review Mechanisms

A privileged role is created by one person without an owner defining its purpose or anyone accountable for revocation. IAM knows who has an account, not whether they still need admin rights.

### 4.5. Using Human Admin Accounts for Machines

Apps and pipelines are configured with an individual admin's token "for convenience." When that person leaves, revoking the token breaks production; keeping it leaves a former employee's privileges indirectly alive.

### 4.6. Treating MFA as Sufficient

MFA reduces password-only takeover risk, yet does not fix an over-privileged principal. An authenticated session can still be hijacked; users can still make catastrophic mistakes; malware running in a privileged context gains full impact.

## 5. Specific Risks

| Risk | Mechanism | Consequence |
|---|---|---|
| **Large blast radius** | One session, token, or credential can alter many resources | Minor incidents cascade into critical data and infrastructure |
| **Lateral movement** | Principal holds cross-environment/cross-tenant privileges | Attackers expand privileges and reach |
| **Severe operational mistakes** | Read/observation tasks executed with delete/modify rights | Accidental data deletion, broken configs, downtime |
| **Secret and identity abuse** | Admin can read vaults or grant extra roles | Persistence creation and privilege escalation |
| **Broken Separation of Duties** | One principal can create, approve, and apply changes | No independent oversight layer |
| **Degraded log signal** | Admin used for everything mixes routine and critical events | Hard to spot anomalous sensitive actions |
| **Residual access on Mover/Leaver** | Secondary admin accounts, PATs, or high roles left uninventoried | Former staff retain access paths |
| **Operational coupling to personal accounts** | Jobs rely on an admin's personal token | Disabling the account halts pipelines or services |

Actual impact depends on effective permissions and targets. For example, `root` inside a container does not always grant host root, yet capabilities, volume mounts, namespaces, and resource paths must still be evaluated to assess real blast radius.

## 6. Design Principles: Right Person, Right Permission, Right Time, Right Context

A solid IAM design controls multiple dimensions simultaneously:

| Control dimension | Question | Mechanism |
|---|---|---|
| **Identity** | Who is actually operating? | Dedicated personal accounts, IdP/SSO, MFA, session binding |
| **Permission** | Which actions on which resources? | RBAC, ABAC, narrow-scoped permissions |
| **Time** | How long is the access needed? | JIT, expiry, session limits, event-driven revocation |
| **Context** | From which device/location/session? | Conditional access, trusted admin devices, session policies |
| **Approval** | Who has authority to permit? | Owner, SoD, workflows, and tickets |
| **Traceability** | Can we prove who did what? | Audits, correlation IDs, PAM logs, target logs |
| **Lifecycle** | Is it revoked on role change or departure? | JML, provisioning/deprovisioning, reconciliation |

Least privilege does not mean operators must seek approval for every routine task. Design **baseline access** sufficient for frequent tasks and reserve JIT for high-risk operations.

## 7. Separating Standard and Privileged Accounts

A practical model uses **two identity contexts** for staff with administrative duties:

| Criterion | Standard account | Privileged context/account |
|---|---|---|
| Purpose | Email, office tools, tickets, docs, web browsing, routine tasks | Administering IAM, OS, cloud, DB, critical applications |
| Default permissions | Basic job permissions only | Not active by default; eligible or narrowly scoped |
| Device/session | Corporate workstation per policy | Trusted admin device or isolated session |
| Authentication | Risk-based SSO/MFA | Strong MFA, re-authentication on activation per policy |
| Duration | Follows role lifecycle | Short session/ticket/window; revoked on completion |
| Logging | Business access and activity | Detailed command/change logs, justification, approval, session |
| Leaver | Disable and revoke access paths | Revoke secondary principals, eligible roles, tokens, and PAM sessions |

Privileged accounts must **map to a real human**, avoiding standing shared credentials. If a platform lets roles activate on the same principal after step-up auth/approval, ensure privileges activate only within appropriate scope and duration. If separate admin accounts are required, link them to the employee's person ID for unified JML handling.

Never read email or browse general websites from an admin session. If documentation is needed during an admin session, use controlled channels or display necessary info without bringing general web-browsing context into the privileged session.

### 7.1. Privileged Access Workstations (PAW) or Isolated Admin Sessions

For critical infrastructure, use dedicated admin workstations or managed jump hosts/bastions. This reduces the risk of everyday tools, browser extensions, and untrusted documents interacting directly with privileged sessions.

A PAW still requires patching, appropriate EDR, application allowlisting, sign-in policies, credential protection, logging, and recovery mechanisms. Merely naming a laptop "admin workstation" creates no control by itself.

## 8. How JIT, PAM, and PIM Replace Standing Admin Rights

**Just-in-Time (JIT)** means special privileges activate only when needed and end on explicit time/condition bounds. **PAM** focuses on controlling privileged accounts and sessions; **PIM** typically governs eligibility and activation of privileged roles. Product names vary, yet common controls include:

1. Identity holds **eligible** status for the appropriate role rather than **active** status 24/7.
2. User submits a request with reason, ticket, resource, scope, and duration.
3. System checks MFA, device posture, SoD rules, session limits, and risk-based approvers.
4. Privileges activate in the IdP, cloud, or app within permitted scope.
5. Operations are logged and attributed to the activating person.
6. Upon expiration, ticket closure, Mover, or Leaver, privileges are revoked and verified at the target.

```mermaid
sequenceDiagram
    participant U as Engineer
    participant I as IdP / PIM
    participant A as Approver
    participant T as Resource
    participant R as Revoker and Reconciler
    U->>I: Sign in with standard account
    U->>I: Request admin role, ticket, scope, duration
    I->>I: MFA + check policy / SoD / context
    I->>A: Route approval if required by policy
    A-->>I: Approve with scope and TTL
    I->>T: Activate privilege
    T-->>I: Confirm active permissions
    U->>T: Administer within allowed session
    T-->>I: Audit actions
    Note over I,R: Expiration, ticket closed, Mover, or Leaver
    R->>T: Revoke role, session, or credential
    T-->>R: Applied state
    R->>R: Verify effective access and record evidence
```

**Performative JIT** occurs when users can auto-renew admin rights hourly without verifying need, or when target permissions stay active after TTL expires. Reviews must inspect both **eligible privileges** and **active privileges**, as overly broad eligibility still poses significant risk.

## 9. RBAC and ABAC: Narrow Scope Before Granting Access

To break the habit of "giving admin because no narrower role exists," design function-specific roles:

| Task | Appropriate grant | Overly broad grant |
|---|---|---|
| View production dashboard | Read-only role on the exact system | Cloud organization admin |
| Restart a service | Restart permission on allowed service, audited | Full admin across all services |
| Inspect incident logs | Log-read role scoped to relevant data | Database owner or root |
| Deploy app release | Deploy role per repo/env; workload credential | Personal PAT with org-wide access |
| Create app users | App user-administrator role with workflow | Global IAM administrator |
| Modify IAM policies | JIT privileged role with independent approval | Standing tenant-wide admin |

**RBAC** defines permissions by business/technical role. **ABAC** adds conditions like project team, environment, data classification, resource tags, working hours, or device posture. ABAC works only if attributes stay accurate and targets evaluate policies at access time.

Illustrative policy example (not cloud-vendor syntax):

```yaml
accessPolicy:
  subjectType: "HUMAN"
  role: "service-operator"
  resourcePattern: "prod/services/payments/*"
  allowedActions:
    - "service.read"
    - "service.restart"
  denyActions:
    - "iam.policy.write"
    - "secrets.export"
    - "database.drop"
  conditions:
    projectMembershipRequired: "payments-operations"
    trustedDeviceRequired: true
    ticketRequiredForRestart: true
  privilegedActivation:
    type: "JIT"
    maxDurationMinutes: 60
```

**This is a conceptual model**, not a policy to copy directly into AWS/Azure/GCP or an IdP. Production deployments must test exact semantics, allow/deny precedence, nested groups, inherited permissions, and per-system behavior.

## 10. Integration with Joiner–Mover–Leaver

Separating standard and privileged contexts must tie into workforce identity and role sources:

| Stage | Standard account | Privileged rights/accounts |
|---|---|---|
| **Joiner** | HR verifies; IdP creates identity; assigns role groups; enforces SSO/MFA | Grant eligible roles or admin principals only if job strictly requires, with owner/approval |
| **Mover** | Update groups/attributes and business access for new role | Review and remove old admin roles; check secondary accounts, JIT eligibility, tokens, and sessions |
| **Leaver** | Disable IdP, block new logins; handle sessions/tokens/apps | Revoke secondary admin accounts, active/eligible roles, PAM sessions, SSH/API keys, vault rights |
| **Periodic access review** | Certify business access via owners | Inspect active/eligible privileges, usage frequency, SoD, exceptions, and actual target permissions |

### 10.1. Joiner

Joining an engineering team **does not automatically** mean needing production admin access. HR supplies identity data; managers and resource owners confirm responsibilities. IAM grants standard roles and allows privilege activation only when eligible.

### 10.2. Mover

When an engineer moves from production ops to data analytics, retaining `production-admin` merely because they previously held it is wrong. Mover events must trigger **revocation of unjustified entitlements**; grant new rights only after checking SoD, dependencies, and current need.

Secondary admin accounts are easily missed unless linked to a stable person ID. IdP, IGA, and account inventories must maintain this mapping:

```text
person:employee-1042
  ├─ user: huy.nguyen             (standard)
  ├─ user: huy.nguyen-admin       (privileged secondary)
  ├─ eligible-role: prod-operator (JIT)
  └─ credentials: ssh-key-7, pat-2
```

This illustrative diagram does not imply all secrets live in one place; the goal is complete inventorying of all linked access paths.

### 10.3. Leaver

When staff leave, **disabling the standard IdP account is insufficient** if any of these remain:

- Local admin accounts or privileged principals in cloud/DB/vault.
- Active PAM sessions, cloud console sessions, access tokens, and refresh tokens.
- Eligible roles still activatable through a path outside the primary IdP.
- Shared root passwords or secrets previously known by the departing person.
- Individually tied PATs, API keys, SSH keys, certificates, or pipeline credentials.

Leaver workflows must reconcile every target, revoke sessions and credentials per platform capability, transfer workload ownership, and confirm actual access is gone. A successful SCIM deactivation call does not automatically destroy application-local tokens or sessions.

## 11. Role of IdP, SSO, and SCIM in Admin Governance

**IdP** manages principals, groups, and authentication policies. **SSO** centralizes login with traceable identities. **SCIM or connectors** sync users and supported statuses/groups/roles to target apps.

They help, yet have clear limits:

1. **SSO does not enforce least privilege.** A user can authenticate securely and still receive global admin rights.
2. **SCIM does not shrink roles by itself.** If the source grants wrong admin groups, provisioning faithfully syncs the mistake.
3. **Disabling the IdP does not kill all app sessions.** Session cookies, tokens, and local logins can persist.
4. **Target roles can exceed source roles.** An app config may map a group to `SuperAdmin`, so reviews must check effective permissions.
5. **Secondary accounts must link to the same human.** If `huy-admin` is unlinked from `huy`, Mover/Leaver easily skips it.

A complete control model combines **IdP/SSO for authentication**, **RBAC/ABAC for permission scope**, **PAM/PIM for privilege activation**, **SCIM/connectors for execution**, and **IGA/audits for effective-permission and lifecycle reconciliation**.

```mermaid
flowchart TD
    HR[HR: identity and role] --> JML[Joiner / Mover / Leaver]
    JML --> IDP[IdP: standard account and linked principals]
    IDP --> SSO[SSO / MFA]
    JML --> IGA[IGA: entitlements, owners, reviews, SoD]
    SSO --> DAILY[Daily work applications]
    IGA --> ELIGIBLE[Eligible privileged roles]
    ELIGIBLE --> PAM[PAM / PIM: JIT and approvals]
    PAM --> ADMIN[Scoped, time-bound admin session]
    ADMIN --> TARGET[Cloud / OS / DB / SaaS]
    IDP --> SCIM[SCIM / provisioning]
    SCIM --> TARGET
    TARGET --> AUDIT[Audit / effective permissions]
    PAM --> AUDIT
    AUDIT --> IGA
    JML --> REVOKE[Revocation / reconciliation]
    REVOKE --> PAM
    REVOKE --> TARGET
```

## 12. Service Identities Must Not Inherit Human Admin Rights

A related anti-pattern is **using personal admin accounts to run programs or pipelines**, or giving every workload one overly broad service principal.

For example, a web app needing to read one table connects as database `root`. If exploited, the connection's full DB rights are exposed. If a CI/CD deploy token holds org-wide cloud admin, a pipeline flaw can impact resources far outside release scope.

Alternative design:

- Create **dedicated workload identities per app/integration** with clear business and technical owners.
- Grant only necessary actions/resources; separate development, staging, and production environments.
- Separate **runtime credentials** from **schema migration/deployment credentials**; prevent runtime from altering DB schemas unnecessarily.
- Prefer managed identities, workload identity federation, or short-lived tokens/certificates; minimize static secrets.
- Store required secrets in a vault/secrets manager, restrict retrieval sources, and track rotation.
- Prohibit or alert on interactive logins using service identities unless explicitly designed.
- When a human owner hits Mover/Leaver, **hand over workload ownership** and revoke personal rights; never arbitrarily delete production identities.

Database role-splitting example:

| Role | Reasonable permissions | Permissions to avoid |
|---|---|---|
| `app-read` | SELECT on required tables/views | DDL, DROP, CREATE USER |
| `app-write` | SELECT/INSERT/UPDATE on specific business tables | SUPERUSER, rights on other databases |
| `migration-job` | Required DDL for schema versions during deploy windows | Persistent interactive login, cross-environment rights |
| `dba-emergency` | High privileges via JIT and emergency procedures | Use in application connection pools |

Exact permissions depend on DB engine, schema ownership, and authorization model. Verify actual behavior rather than applying role names mechanically.

## 13. When Are High Privileges Truly Necessary?

Some tasks cannot be completed with standard permissions:

- Bootstrapping or recovering systems after severe outages.
- Modifying IAM policies, assigning sensitive roles, rotating platform keys.
- Performing OS/DB upgrades or production infrastructure changes.
- Administering legacy systems offering only one admin tier.

This **does not justify "admin for everything."** Instead, govern high privileges by task:

1. Identify task, scope, owner, and risk tier.
2. Find the smallest role able to accomplish the task.
3. Use JIT/step-up authentication and isolated admin sessions when required.
4. Record justification and audit; apply SoD/independent approval for sensitive operations.
5. Revoke upon task or window completion; verify target-system permissions.

### 13.1. Break-Glass Is Not a Daily Work Account

Emergency accounts may be needed to recover when IdP/SSO or JIT flows fail. They must be **restricted to emergencies**, credential-protected, alerted on use, user-attributed, periodically readiness-tested, and post-incident reviewed. Afterward, revoke sessions and rotate secrets where appropriate.

Never use break-glass because "requesting access is annoying." Conversely, never delete recovery mechanisms before designing an equivalent recovery path.

### 13.2. Legacy Systems Supporting Only Admin

When an app offers only one admin account, apply compensating controls:

| Measure | Benefit | Limitation |
|---|---|---|
| Individual PAM/vault checkout | Identifies who took access, why, and when | Target logs may still show only `admin` |
| Bastion/jump host, source restrictions | Narrows login paths and centralizes logs | Must block direct bypass routes |
| Session recording, alerts, approvals | Improves investigation and oversight | Does not replace target least privilege |
| Secret rotation, session revocation | Limits reuse of known credentials | Depends on app invalidation support |
| RBAC upgrade plan | Eliminates root cause | Needs owner, priority, budget, and milestones |

Every exception requires an owner, scope, authorized users, controls, review deadline, and risk-reduction plan.

## 14. Sessions, Tokens, and Audit Evidence

In IAM, **granted privileges**, **authenticated sessions**, and **issued tokens** are related yet distinct objects.

A system may remove `prod-admin` in the IdP while an old token carrying admin claims remains accepted until expiration. A PAM session may stay alive after a JIT request closes if session revocation is not enforced. Therefore, revocation must check:

- Roles/groups and direct grants in target systems.
- Eligible roles versus active roles in PIM.
- Console sessions, SSO sessions, and application sessions.
- Access tokens, refresh tokens, PATs, SSH/API keys, and admin credentials.
- Policy caches and how applications check permissions at action time.

Logs should link **actor → privilege activation session → approval/ticket → actual role → action on resource → outcome**.

Illustrative log example:

```text
2026-08-21T09:00:00Z actor=huy.nguyen event=PRIVILEGE_ACTIVATION_REQUEST
  role=prod-service-operator resource=payments reason=INC-842 duration=45m
2026-08-21T09:01:00Z actor=huy.nguyen event=JIT_ACTIVATED session=pam-719
  approved_by=oncall-owner expires_at=2026-08-21T09:46:00Z
2026-08-21T09:05:22Z actor=huy.nguyen event=SERVICE_RESTART
  resource=prod/payments/api session=pam-719 result=ALLOWED
2026-08-21T09:46:01Z actor=huy.nguyen event=JIT_EXPIRED
2026-08-21T09:46:03Z actor=huy.nguyen event=ACCESS_VERIFIED_REVOKED
  resource=prod/payments/api session=pam-719
```

Production deployments require synchronized timestamps, request/correlation IDs, trustworthy actor IDs, tamper-resistant logs, and retention policies. An API "revoke success" message **does not by itself prove** privileges in existing sessions were invalidated at the target.

## 15. Detecting "Admin for Everything" via Inventory and Logs

Good detection combines **effective permissions**, **task category**, and **session context**. Filtering only for usernames containing `admin` misses real risks and triggers false positives.

Assume illustrative tables `principal_roles`, `authentication_events`, `actions`, and `workload_accounts` using PostgreSQL-like syntax. These are learning examples, not a real product schema.

### 15.1. Accounts With High Roles Used on Everyday Apps

```sql
SELECT a.principal_id,
       COUNT(DISTINCT a.application_id) AS general_apps,
       COUNT(*) AS general_logins
FROM authentication_events a
JOIN principal_roles r ON r.principal_id = a.principal_id
WHERE a.event_time >= CURRENT_TIMESTAMP - INTERVAL '30 days'
  AND a.result = 'SUCCESS'
  AND a.application_category IN ('EMAIL', 'WEB', 'COLLABORATION')
  AND r.privilege_level = 'HIGH'
  AND r.status = 'ACTIVE'
GROUP BY a.principal_id
HAVING COUNT(*) > 0;
```

Results are only **candidates for inspection**. A principal with a high-risk role might not have had it active in every session; inspect activation timing, activation mode, and actual target permissions.

### 15.2. Principals With Standing High Privileges

```sql
SELECT principal_id, resource_id, role_id, granted_at
FROM principal_roles
WHERE status = 'ACTIVE'
  AND privilege_level = 'HIGH'
  AND activation_mode = 'PERMANENT';
```

Review these rows with owners, justifications, and valid break-glass/workload cases. Not every standing role is a violation, yet high privileges require justification and JIT evaluation.

### 15.3. Service Accounts Used for Interactive Logins

```sql
SELECT a.principal_id,
       a.event_time,
       a.application_id,
       a.source_device
FROM authentication_events a
JOIN workload_accounts w ON w.principal_id = a.principal_id
WHERE a.event_time >= CURRENT_TIMESTAMP - INTERVAL '30 days'
  AND a.result = 'SUCCESS'
  AND a.authentication_type = 'INTERACTIVE'
  AND w.expected_interactive_login = FALSE;
```

Cross-check against each application's technical behavior; some platforms tag specific machine-to-machine flows as interactive. Alerts should rely on evidence and valid baselines.

### 15.4. Additional Indicators

- A user routinely using an admin account to read email, browse social media, or use collaboration tools.
- Admin accounts with long-lived sessions, logins from unmanaged devices, or everyday browsers.
- CI/CD, apps, or scripts embedding an administrator's token; service roles holding unusually broad org rights.
- Privileged roles lacking owners, reviews, time bounds, or persisting after Mover.
- Multiple people using the same admin principal or credentials; missing person–session–action mappings.
- Audit logs showing critical admin actions outside tickets, JIT sessions, or approved devices.

Never treat "multiple devices" or "multiple sessions" alone as abuse: administrators may operate across multiple approved machines.

## 16. Migration Process from Standing Admin Use

### Step 1 — Inventory Effective Privileges

Collect principals and roles from IdP, cloud, OS, databases, SaaS, PAM, repositories, CI/CD, and vaults. Attach person/workload IDs, business/technical owners, effective permissions, environments, login paths, tokens, sessions, last usage, and dependencies.

### Step 2 — Classify Needs

Separate **daily work**, **narrow operational tasks**, **JIT privileged changes**, **emergency recovery**, and **automated workload tasks**. Do not grant global JIT admin for tasks solvable by a single-service restart role.

### Step 3 — Design Appropriate Roles

Define exact actions/resources, role owners, environment scope, SoD, and activation policies. Keep standard accounts free of admin rights; create privileged identities or eligible roles linked to person IDs with strong authentication.

### Step 4 — Migrate Workflows

Move email, docs, tickets, and browsing to the standard context. Move admin work to PAW/bastions or JIT sessions. For apps/pipelines, replace personal credentials with owned, scoped workload identities, testing execution and rotation.

### Step 5 — Cut Off Legacy Privileges

Once new flows are verified, revoke standing admin roles, obsolete secondary accounts, PAT/API/SSH keys, and residual sessions. Perform controlled rollbacks for business dependencies, ensuring rollbacks never quietly re-enable permanent rights.

### Step 6 — Review and Monitor

Establish risk-based access reviews, monitor interactive logins on privileged accounts, verify JIT expirations, alert on interactive use of non-human accounts, and detect out-of-band grants. Every finding requires an owner and target-verified remediation.

## 17. Post-Migration Verification Tests

Migration succeeds only when verifying **users can still do required work without holding out-of-scope privileges**:

| Test | Expected result |
|---|---|
| Standard account accesses email/tickets | Works with business permissions, no admin needed |
| Standard account calls IAM policy change API | Denied |
| JIT request with valid MFA/ticket | Role activates with right scope/duration |
| Out-of-scope or missing-condition request | Denied or routed for approval per policy |
| TTL expires or ticket closes | Privileges end; related sessions/tokens verified |
| Mover leaves production team | Old eligible/active admin roles revoked |
| Leaver holds secondary admin account | IdP, local accounts, tokens, PAM, SSH keys all reconciled |
| Pipeline without personal admin PAT | Still deploys using environment-scoped workload identity |
| Break-glass activated in drill | Works properly, logs/alerts fire, session closed afterward |
| SoD check on self-approving high privileges | Blocked or requires independent reviewer |

In particular, policies denying `iam.policy.write` must be tested at the target system. Inspecting group tables or policy simulators alone may miss indirect permissions, resource policies, or session caches.

## 18. Governance Metrics

To track whether the anti-pattern is shrinking, monitor:

| Metric | Meaning |
|---|---|
| **% of human principals with standing high-risk privileges** | Remaining standing privilege exposure |
| **% of admin work executed via JIT/PAM** | Adoption of controlled admin paths |
| **Count of interactive logins by workload identities** | Signal of using service accounts instead of personal accounts |
| **% of admin sessions without tickets/justifications** | Traceability and workflow compliance |
| **Privileged role activation duration** | Whether privileges stay active longer than actual need |
| **Time from TTL/JML to target privilege revocation** | Real revocation effectiveness |
| **Count of ownerless or review-overdue privileged roles** | Residual privilege risk |
| **Count of personal admin tokens used in automation** | Workload dependency on individuals |
| **Count of SoD conflicts** | Potential for one principal to control end-to-end changes |

Interpret KPIs by inventory scope and system type. For instance, expanding log coverage may increase observed workload interactive logins without an actual rise in violations; analyze telemetry sources and exclude valid flows.

## 19. Self-Check Scenarios

**Scenario A.** An engineer holds `cloud-admin` and uses it both to check dashboards and file support requests. Since the account has MFA, is it safe?

**Answer:** No. MFA handles authentication, yet admin privileges sit exposed in everyday work. Separate contexts, grant narrow read rights, and use JIT for admin tasks.

**Scenario B.** A company creates a separate `huy-admin` account, yet it holds `GlobalAdministrator` 24/7 and is used only for operations. Is the anti-pattern fully fixed?

**Answer:** Not completely. Identity separation reduces some risks, yet high standing privilege remains. Address scope, JIT, MFA, admin devices, reviews, and revocation.

**Scenario C.** A pipeline uses an admin's PAT to deploy. The admin leaves, the token is revoked, and the pipeline breaks. What is the right fix?

**Answer:** Migrate to a dedicated workload identity with owners and environment-scoped deploy permissions; handle secrets/credentials and dependencies before retiring personal PATs.

**Scenario D.** A `service-restart` role allows restarting only one production service and requires a ticket. Must org-wide cloud admin be granted instead?

**Answer:** No. Action/resource-scoped roles meet the business need. If the action is high-impact, add approval, JIT, or session auditing per policy.

**Scenario E.** A user submits an admin role request and has authority to approve their own request. What is the core risk?

**Answer:** Separation of Duties conflict. Require an independent authorized reviewer or approval mechanism for sensitive permissions.

**Scenario F.** PIM shows a role expired, yet an existing application session still modifies policies until day's end. Can the issue be closed?

**Answer:** No. Target permission enforcement, sessions/caches/tokens, and effective revocation must be fixed; PIM expiration alone is insufficient while old sessions keep privileges.

**Scenario G.** A break-glass account holds high privileges to restore the IdP during disasters. It is rarely used and tightly protected/monitored. Should all recovery rights be deleted for "zero standing privilege"?

**Answer:** Not automatically. Preserve designed and tested recovery capability while restricting daily use, enforcing ownership, monitoring, and post-incident review.

## Conclusion

**Using admin for everything is an IAM anti-pattern because everyday actions carry deep authority to alter systems, data, and policies.** Proper IAM design uses standard accounts for daily work, narrow RBAC/ABAC permissions, isolated admin contexts, JIT/PAM/PIM for sensitive privileges, MFA and trusted devices, and logs tying every action to a human and reason. Joiner–Mover–Leaver must provision, review, and revoke secondary principals, eligible roles, sessions, tokens, and credentials; service accounts require separate identities and owners. When high privileges exist only when needed, within tight scope, and verified at targets, organizations curb blast radius, residual access, and operational risk while preserving necessary administration.
