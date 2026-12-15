# Failure to Revoke on Departure: An Anti-Pattern in IAM Identity Lifecycle Management

## 1. Nature of the Anti-Pattern

In Identity and Access Management (**IAM**), the **Leaver** stage is when an individual's employment, contract, or authorized relationship ends. The system must prevent that person from continuing to use access paths tied to the terminated relationship. **"Failure to revoke on departure"** is the anti-pattern where accounts, sessions, permissions, or credentials remain usable after the time access should have ended.

For example, HR records an employee's termination and the IdP locks the primary identity, yet the person can still sign in to an application with a local account, use a previously issued API key, or keep operating through an active SSO/application session. Offboarding has been checked off on paper, yet the **security objective is unmet**: the former user still has a working access path.

Risk is not limited to intentional post-departure access. Unreturned devices, leaked tokens, shared-account passwords, secondary privileged accounts, and residual permissions can also be exploited by others. This lesson in the **IAM Anti-Patterns** chapter focuses on detecting and eliminating these access paths, connecting to **Joiner–Mover–Leaver (JML), IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing**.

After this lesson, you will be able to:

- Distinguish **disabling an account** from **revoking all access capabilities**.
- List the types of accounts, permissions, sessions, tokens, and secrets that must be checked at Leaver.
- Design event-driven offboarding workflows from HR to the IdP and target applications.
- Handle cases where SCIM, SSO, or connectors report success while actual permissions persist.
- Verify revocation evidence, govern exceptions, and reduce post-departure access lifetimes.

## 2. What Survives Beyond the Departure Date?

One individual may hold multiple identities and multiple authentication methods accumulated during **Joiner** (initial grants), **Mover** (added, changed, or retained rights across role transfers), and temporary grants.

| Access path | Post-Leaver residual example | Key verification point |
|---|---|---|
| **Primary IdP identity** | Account still enabled; privileged groups not removed | Account status, memberships, authentication policy |
| **SSO and application sessions** | Browser/session cookie accepted even after IdP disable | Session revocation capability, timeouts, application logout |
| **Local accounts** | Application admin with a standalone password outside SSO | Inventory and disable per application |
| **RBAC/ABAC permissions** | Former user retains a role or attribute permitting resource entry | Effective target permissions, nested groups, policy caches |
| **Personal tokens and keys** | Personal access tokens, API keys, SSH keys, cloud access keys | Credential inventory, revoke/rotate, last-use audit |
| **Secondary privileged accounts** | `-admin` account separate from regular user | Link all secondary principals to the same person |
| **Secrets vault / PAM** | Former user retains secret checkout rights or knows shared passwords | Vault permissions, PAM sessions, previously known secrets |
| **SaaS and partner accounts** | Apps without SCIM or previously disconnected from SSO | API/manual disable, check local fallback |
| **VPN, servers, databases** | VPN profile, bastion session, database credentials | Connection status, keys, certificates, local permissions |
| **Devices, certificates, MFA** | Trusted device or standalone usable certificate | Revoke certificates/devices appropriately and MFA methods |
| **Account sharing** | Departing person still knows shared account passwords | Rotate/revoke credentials, control all sessions/tokens |
| **Workload identities** | Self-managed tokens or service accounts left ownerless | Owner handover, dependency inventory, and secret rotation |

**Deleting a row in HR, locking email, or disabling the IdP account does not equal ending all access.** Every access path must be checked according to how that system actually authenticates and authorizes.

## 3. Real-World Scenario: An Incomplete Leaver

Suppose an operations engineer named Nam holds the following access:

1. Corporate account `nam.nguyen` in the IdP, authenticating with SSO/MFA.
2. Membership in group `prod-operators`, synced to a subset of applications via SCIM.
3. A `nam-admin` account to administer a legacy system, not linked to SSO.
4. A personal access token for the code repository; an SSH key on the bastion; a cloud access key created for testing.
5. Read access to a service account's secret and an application session lasting up to 24 hours.

On June 15, HR confirms Nam's departure. The system receives the event and disables `nam.nguyen` in the IdP. However, no provisioning connector exists for the legacy application, the code repository token is not revoked, and the SSH public key remains on the host.

On June 16, Nam can no longer initiate new SSO logins, yet **the repository token or local admin account still works**. A report saying "IdP disabled: success" therefore proves only **part** of the Leaver workflow.

Desired state versus actual results can be expressed as:

```text
HR employment status: TERMINATED
IdP user: DISABLED                       -> PASS at IdP layer
SSO sessions: revocation unknown         -> UNVERIFIED
Legacy admin: ACTIVE                     -> FAIL
Code repository personal token: ACTIVE   -> FAIL
Bastion authorized_keys: contains old key -> FAIL
SCIM applications: 9/10 confirmed        -> 1 PENDING ITEM
```

A sound process must report **which resources succeeded, which did not, who is accountable, and when they must be resolved**. Never collapse everything into "offboarding succeeded" simply because an HR webhook or initial API call returned HTTP 200.

## 4. Why Does This Anti-Pattern Form?

### 4.1. Disconnected Lifecycles Across HR, IdP, and Applications

HR knows when employment ends, yet IAM does not receive events promptly; HR data lacks linking IDs; nightly batch jobs introduce long delays; SaaS apps lack connectors; or application identities are not mapped accurately to IdP principals. One person may have multiple emails/usernames, so matching by email alone misses accounts.

### 4.2. Provisioning Built Without Deprovisioning

User creation at Joiner is prioritized so staff can start working immediately. At Leaver, workflows may disable only the IdP account, while removing roles, deleting groups, revoking credentials, and checking target apps lack owners or automation.

### 4.3. False Reliance on SSO

SSO typically blocks new logins when the IdP disables a user, yet an application may:

- Continue accepting **previously issued sessions**.
- Have **local login** or administrative accounts outside SSO.
- Use application-specific tokens that do not query the IdP on every request.
- Cache permissions or group memberships for extended periods.

Without target logout or invalidation mechanisms, locking the IdP does not guarantee immediate cessation of access.

### 4.4. Permissions Accumulated Across Mover Transitions

Employees change roles while old permissions remain unremoved. By Leaver, official entitlement lists may reflect only the latest role, while the person still holds direct grants in older systems, secondary accounts, API keys, or out-of-policy shared access.

### 4.5. Unclear Owners and No Final Verification

Applications lack owners to receive requests, managers depart, vendors do not respond, or IAM does not know who may revoke an active secret. Leaver tickets close on "request sent" rather than evidence that access disappeared.

### 4.6. Shared Credentials

Multiple people know one password or secret. When one person leaves, disabling their personal identity does not erase the credential from their memory. If a shared account remains unavoidable, govern it through vault/PAM, rotation, and traceable sessions; long term, migrate users to individual principals.

## 5. Technical and Business Risks

| Risk | Explanation | Consequence |
|---|---|---|
| **Unauthorized post-departure access** | Employment ended while permissions remain active | Unauthorized viewing, modification, deletion, or export of data |
| **Residual privileges** | High roles, secondary admins, or cloud rights unremoved | Errors or compromises have a large blast radius |
| **Token-based data leakage** | Credentials decoupled from active SSO sessions | API access continues even with IdP locked |
| **Loss of accountability** | Shared accounts where logs cannot distinguish individuals | Investigations and audits cannot identify the actor |
| **SoD violations** | Old roles combined with other remaining rights | One identity can execute conflicting operations |
| **Misleading compliance reporting** | System counts `DISABLE_REQUESTED` as completed | Real risk masked by vanity success metrics |
| **Service outages from hasty cleanup** | Accidentally deleting a production service account or key | Jobs break and availability suffers |

The control objective is **revoking the right permissions, for the right person, at the right time, and verifying at the target**, while avoiding accidental deletion of active workload identities.

## 6. Authoritative Sources and Lifecycle States

The Leaver process needs an **authoritative source** for personnel status, such as an HRIS or partner/contract management system. Data should include a stable person ID, effective timestamp, relationship type, organizational unit, and manager/sponsor.

Do not rely solely on email or display name, as they can change or collide. Maintain a **stable linking identifier** from HR to the IdP and applications. For **rehires**, enforce clear rules on reactivation versus re-provisioning to avoid accidentally restoring unverified historical rights.

A simple state model:

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> LeaverScheduled: Departure date confirmed
    LeaverScheduled --> Active: Authorized cancellation / modification
    LeaverScheduled --> RevocationStarted: Effective timestamp reached
    Active --> RevocationStarted: Urgent / immediate termination
    RevocationStarted --> VerificationPending: Commands dispatched to targets
    VerificationPending --> Completed: All access paths verified
    VerificationPending --> ExceptionOpen: Target error / unknown / dependency
    ExceptionOpen --> VerificationPending: Remediate and re-verify
    Completed --> [*]
```

**Do not equate "scheduled Leaver" with "permitted to lock immediately."** For planned departures, HR policy may require accounts to remain active until the effective timestamp. For urgent terminations, immediate disabling may be required. Processing times must come from authorized sources with explicit time zones and appropriate security rules.

Long-term leave, temporary suspension, contract changes, and Mover are distinct from Leaver. They may require temporary locking or access reduction, but should not destroy employee assets/data as if employment had permanently ended.

## 7. Deprovisioning Flow from HR to Each Target System

```mermaid
flowchart TD
    HR[HR / contract system: Leaver effective] --> ORCH[IAM / IGA orchestrator]
    ORCH --> IDP[Disable identity in IdP]
    IDP --> SSO[Block new logins; revoke SSO sessions if supported]
    ORCH --> PROV[SCIM / API / connectors]
    PROV --> SAAS[SaaS apps and target systems]
    ORCH --> LOCAL[Local accounts / secondary privileged accounts]
    ORCH --> KEYS[PATs, API keys, SSH keys, certificates]
    ORCH --> PAM[PAM / vault / related credential access]
    ORCH --> DEVICE[Devices, VPN, certificates, MFA methods]
    SAAS --> REC[Reconcile actual state]
    LOCAL --> REC
    KEYS --> REC
    PAM --> REC
    DEVICE --> REC
    SSO --> REC
    REC -->|Unverified| FIX[Controlled retry + owner + escalation]
    FIX --> REC
    REC -->|All passed| AUDIT[Close Leaver, store evidence]
```

This workflow uses parallel independent branches because systems vary in latency and revocation mechanisms. Never let a failure in a low-impact SaaS app block disabling the primary identity, yet never mark the entire case complete while that SaaS app still grants access.

### Role of Each Component

- **HR or contract system:** emits events with exact identity and effective timestamp.
- **IGA/IAM orchestrator:** discovers all linked accounts, assigns tasks, coordinates retries, and retains evidence.
- **IdP:** disables identity, stops new authentication, and manages IdP-controlled groups and login methods.
- **SSO:** blocks new sign-ins; invokes supported logout/session revocation alongside application session handling.
- **SCIM/connectors:** propagate deactivation or entitlement removal to integrated targets.
- **PAM/secrets manager:** closes secret checkout access and privileged sessions; handles previously known shared secrets.
- **Target applications:** disable local users, tokens, and standalone permissions; return state for reconciliation.
- **Resource/business owner:** confirms objects, secondary accounts, and business exceptions; coordinates legacy handling.
- **Security/SOC:** monitors anomalous usage and triggers incident response upon detecting unauthorized access.

## 8. SCIM, SSO, and IdP: Understanding Real Limits

### 8.1. SCIM Is Not a "Global Kill Switch"

In SCIM 2.0, a common way to disable a user is setting `active` to `false`. Supporting a SCIM endpoint does not guarantee full coverage of groups, entitlements, tokens, or sessions; each application's behavior must be tested.

**Illustrative** SCIM PATCH payload:

```http
PATCH /scim/v2/Users/281
Content-Type: application/scim+json
Authorization: Bearer <service-token>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
```

In production implementations, tokens/endpoints must be securely managed. Success responses must be verified by reading back user state in the app; systems requiring extra steps to strip roles or revoke sessions need separate actions. Some applications retain inactive accounts to preserve audit history and data integrity, which can be valid behavior.

### 8.2. Stopping New Authentication Does Not Immediately Kill Old Sessions

When the IdP disables a user, new SSO logins are normally blocked. However:

1. An application may keep its own **session cookie** without re-querying the IdP.
2. Self-contained JWT access tokens may be accepted by services until expiration unless revocation/subject-status checks exist.
3. Refresh tokens must be revoked through the issuer/application mechanism; otherwise they keep minting access tokens.
4. Legacy apps may allow local login or independently stored passwords.
5. Token claims or caches may not yet reflect group removals.

Remediation depends on the platform: session revocation, app-side logout, token introspection/denylists or short token TTLs, access-time permission checks, and disabling accounts directly in the app. **Never assume issued JWTs can be "remotely deleted"** if verifiers lack revocation checks.

### 8.3. RBAC/ABAC Also Depend on Data and Enforcement Points

Removing a user from an RBAC group in the IdP is necessary, yet apps may retain local roles or permissions inherited from other groups. With ABAC, attributes like `employmentStatus` or `contractEndAt` block access only if the policy engine receives fresh data and evaluates at the target. For critical resources, evaluate **effective permissions**, not just desired group lists.

## 9. Phased Standard Leaver Workflow

### Step 1 — Receive and Verify the Event

Ingest the Leaver event from an authoritative source. Verify employee/contractor ID, principal ID, termination type, effective timestamp, urgency level, and associated metadata. Duplicate events must be handled **idempotently** so state is not corrupted; cancellations or date changes require explicit approval rules.

Never allow self-reported emails, untrusted feeds, or unvalidated inputs to automatically disable critical identities.

### Step 2 — Map All Identities and Entitlements

Correlate a person to:

- Primary IdP user, secondary identities, admin accounts, local accounts, and identities across other tenants/environments.
- Groups, roles, and direct grants across SaaS, cloud, databases, repositories, VPNs, bastions, and legacy systems.
- Active sessions, MFA methods, managed devices, and certificates capable of standalone connections.
- Individually issued PATs, API keys, SSH keys, client certificates, and user-controlled bot tokens.
- Systems the person owns, service accounts they administer, secrets they may know, and external partners they sponsor.

This inventory must stay updated throughout the lifecycle; **waiting until departure day to discover all accounts** routinely misses paths.

### Step 3 — Disable Identity and Block Priority Entry Paths

At the effective timestamp, disable the primary principal, block new authentications, revoke network/device access appropriately, and handle IdP sessions. For high-risk departures, prioritize sensitive data stores and production privileges; execute actions concurrently where technically feasible.

The system should record event receipt time, command dispatch time, and target confirmation time to separate **orchestration latency** from **execution latency**.

### Step 4 — Revoke in Applications, Privileges, and Credentials

Execute SCIM or API calls per connector; remove local roles, users/groups in unintegrated apps; revoke secondary admin accounts, tokens, SSH keys, API keys, and secret checkout access. If a shared secret was known by the departing person, evaluate rotation and invalidate sessions using the old secret, coordinating with owners to avoid service outages.

### Step 5 — Handle Ownership and Service Dependencies

A departing user may own roles, applications, workloads, credentials, partner guests, or break-glass accounts. **Hand over ownership** to an authorized successor, update alert recipients and approvers, and revoke the former owner's personal access.

Never delete a service account solely because its previous owner left: the account may still power business operations. Identify the workload and new owner, reduce privileges if needed, rotate secrets known to the former owner, and revoke their administrative paths.

### Step 6 — Verify Outcomes and Manage Exceptions

For each target, distinguish:

| Status | Meaning |
|---|---|
| `PENDING` | Effective time not reached or operation not yet started |
| `REVOKE_REQUESTED` | Request dispatched, **no target evidence yet** |
| `REVOKED_UNVERIFIED` | API reported success, but effective access not yet confirmed |
| `VERIFIED_REVOKED` | Confirmed related permissions/credentials/sessions no longer work per criteria |
| `EXCEPTION_OPEN` | Target failed, unsupported, dependency exists, or manual handling needed |
| `NOT_APPLICABLE` | Proven the subject had no account/access on this target |

Mark a Leaver **technically complete** only when all inventoried access paths are verified, or covered by policy-approved, governed exceptions; if open exceptions remain, clearly show the case as **partially incomplete**. `NOT_APPLICABLE` must never be used to mask missing inventory data.

## 10. Data Design and Idempotent Revocation Commands

A tracking ledger can store the following structure. This is an **illustrative learning schema**, not a standard API of SCIM or any IAM vendor:

```yaml
leaverCase:
  caseId: "OFF-2026-0615-0081"
  personId: "person:0081"
  source: "HRIS"
  eventType: "EMPLOYMENT_TERMINATED"
  effectiveAt: "2026-06-15T17:00:00+07:00"
  severity: "NORMAL"
  orchestrationState: "EXCEPTION_OPEN"
  targets:
    - target: "corporate-idp"
      principal: "nam.nguyen"
      requiredActions:
        - "DISABLE_USER"
        - "REVOKE_SESSIONS"
      status: "VERIFIED_REVOKED"
      verifiedAt: "2026-06-15T10:01:05Z"
    - target: "legacy-admin"
      principal: "nam-admin"
      requiredActions:
        - "DISABLE_LOCAL_LOGIN"
      status: "EXCEPTION_OPEN"
      owner: "team:legacy-operations"
      reason: "API does not support disable; controlled manual handling required"
    - target: "code-hosting"
      principal: "nam.nguyen"
      requiredActions:
        - "REVOKE_PERSONAL_TOKENS"
      status: "REVOKED_UNVERIFIED"
  evidence:
    requestId: "SEC-1724"
    sourceEventId: "HR-TERM-0081-3"
```

In the example, `effectiveAt` expresses the effective timestamp in Vietnam time, while audit timestamps use UTC. Timestamps must be compared as absolute instants with offsets to avoid time-zone bugs or premature/late execution.

Pseudocode orchestration algorithm:

```text
function handleLeaver(event):
    assertTrustedSource(event)
    person = resolveStablePersonId(event)
    case = upsertLeaverCase(person, event.id, event.effectiveAt)

    if now() < case.effectiveAt and not case.isImmediateTermination:
        scheduleAt(case.effectiveAt)
        return SCHEDULED

    targets = discoverLinkedAccountsAndCredentials(person)
    for target in targets:
        revokeResult = revokeIdempotently(target, case.id)
        saveAttemptAndCorrelationId(target, revokeResult)

    for target in targets:
        verification = verifyEffectiveAccessRevoked(target)
        if verification.proven:
            markTargetVerified(target)
        else:
            markExceptionAndRouteToOwner(target, verification.reason)

    return summarizeActualCoverageAndOpenExceptions(case)
```

Never conclude solely from an API success code. Re-verification logic must also tolerate **duplicate events, out-of-order events, connector timeouts, and transient network errors**. Idempotency does not mean skipping verification when a command is retried.

## 11. Revocation Evidence at Target Systems

A sound Leaver control must link the chain:

```text
HR / contract confirms relationship termination
  -> person ID and effective timestamp
  -> set of related accounts + entitlements + credentials
  -> disable / revoke / secret rotation request
  -> target system response
  -> state readback / effective permission check
  -> case closure or owned exception with deadline
```

**Evidence should include** `caseId`, `sourceEventId`, principal ID, target, action, request/correlation ID, timestamps, outcome, owner, and policy version. Protect logs from unauthorized modification/deletion; never write plaintext secrets, full tokens, or unnecessary sensitive data into logs.

Example:

```text
2026-06-15T10:00:00Z event=LEAVER_EFFECTIVE person=person:0081
2026-06-15T10:00:02Z target=idp action=DISABLE requested case=OFF-0081
2026-06-15T10:00:03Z target=idp action=DISABLE api_result=SUCCESS
2026-06-15T10:01:05Z target=idp verification=DISABLED_AND_SESSION_REVOKED
2026-06-15T10:01:09Z target=legacy-admin verification=ACTIVE exception=OPEN
2026-06-15T10:01:12Z case=OFF-0081 state=EXCEPTION_OPEN
```

Avoid testing access using a departed employee's real credentials if doing so exposes data or violates policy. Depending on the system, check current roles, token inventories, session inventories, or run approved negative tests with test identities. Checks must state clear confidence levels and limitations.

## 12. Detecting Residual Access Through Data Reconciliation

Assume tables `people`, `account_links`, `target_accounts`, and `access_grants`. The SQL queries below illustrate the reasoning using PostgreSQL-like syntax.

### 12.1. Departed Person With Active Target Account

```sql
SELECT p.person_id,
       p.terminated_at,
       a.target_system,
       a.target_principal,
       a.account_status
FROM people p
JOIN account_links l ON l.person_id = p.person_id
JOIN target_accounts a ON a.account_id = l.account_id
WHERE p.employment_status = 'TERMINATED'
  AND p.terminated_at <= CURRENT_TIMESTAMP
  AND a.account_status = 'ACTIVE';
```

This produces an **actionable remediation list**. Note that partner or short-term contractor identities may reside outside employee HR tables and require corresponding sources. Disabled accounts with standalone credentials will not necessarily surface in this query.

### 12.2. Entitlements Still Active Past Termination Time

```sql
SELECT p.person_id,
       g.target_system,
       g.entitlement_id,
       g.grant_status,
       g.last_verified_at
FROM people p
JOIN access_grants g ON g.person_id = p.person_id
WHERE p.employment_status = 'TERMINATED'
  AND p.terminated_at <= CURRENT_TIMESTAMP
  AND g.grant_status = 'ACTIVE';
```

When using `access_grants` from IAM, distinguish **desired state** from **actual state** reconciled at targets. Where apps grant rights via nested groups or inherited policies, evaluate effective permissions rather than scanning direct grants alone.

### 12.3. Disabled Account With Valid Tokens

```sql
SELECT c.person_id, c.target_system, c.credential_type,
       c.credential_id, c.expires_at
FROM credentials c
JOIN people p ON p.person_id = c.person_id
WHERE p.employment_status = 'TERMINATED'
  AND p.terminated_at <= CURRENT_TIMESTAMP
  AND c.revoked_at IS NULL
  AND (c.expires_at IS NULL OR c.expires_at > CURRENT_TIMESTAMP);
```

This returns tokens/credentials *potentially still valid* per metadata. It does not prove the target accepts them; conversely, absence from inventory does not guarantee revocation. Check issuers, target apps, and active sessions where supported.

### 12.4. Detecting Post-Leaver Usage

A stronger alert looks at logs of **accepted usage events** after termination, filtering out legitimate machine activity and avoiding ID mismatches:

```sql
SELECT e.person_id, e.target_system,
       e.event_time, e.action, e.session_id
FROM access_events e
JOIN people p ON p.person_id = e.person_id
WHERE p.employment_status = 'TERMINATED'
  AND e.event_time >= p.terminated_at
  AND e.outcome = 'ALLOWED';
```

If an allowed action appears after revocation time, verify the log source, clock skew, application context, and actor–person link; when credible, open an investigation and trigger incident response if warranted.

## 13. Exceptions: Legacy Systems, Partners, and Contract Ends

### 13.1. Applications Without SCIM or Revocation APIs

Create manual tasks with an assigned owner, least-privilege operator access, SLA deadline, screenshot/API evidence, and state re-verification. Apply technical compensating controls such as blocking VPN/bastion or disabling upstream login paths where appropriate; never treat those alone as proof that the local account is disabled.

For critical apps unable to disable users promptly, prioritize integration, migration, or controlled access restriction plans. Exceptions require an expiration date, authorized risk acceptor, and remediation plan.

### 13.2. Contractors, Vendors, and External Users

Not all Leavers originate in full-time HR systems. Contractors and partners require an internal sponsor, contract/project-based access duration, and termination events from an authoritative source. When contracts expire or sponsors leave, re-verify access, reassign the sponsor, or revoke per policy. Never let external accounts persist indefinitely merely because HR sends no notification.

### 13.3. Departing Employee Owns a Service Account

Service accounts belong to **workloads**, not necessarily to the departing individual. Leaver must remove the former employee's personal access to vaults, cloud, pipelines, and admin tools; transfer business/technical ownership to an authorized successor; check which credentials the departing person knew and rotate as needed. Deleting a production service account without dependency analysis can cause service outages.

### 13.4. Data Preservation and Forensics

**Revoking access does not mean immediately deleting data or account history.** Depending on business, legal, and retention policies, apps may keep an inactive user and logs for auditing, investigation, or data handover, while ensuring the user cannot be used for unauthorized access. Mailbox/file contents must be transferred or retained under authorized procedures.

## 14. Incident Control When a Leaver Retains Working Access

When a departing person's credential or session is still accepted, respond according to risk and evidence fidelity:

1. **Contain:** identify the person, account, target, credential, termination timestamp, and allowed actions.
2. **Cut remaining access immediately:** disable target accounts, revoke tokens/sessions/keys, and restrict connections under authorized procedures; prioritize high privileges or sensitive data.
3. **Preserve evidence:** retain logs, event IDs, timestamps, policies, and investigation records; never log verbatim secret tokens.
4. **Determine scope:** find other accounts, devices, groups, and secrets linked to the person; check for unexpected access activity.
5. **Fix root cause:** repair HR–IdP–target mappings, connectors, token revocation, session TTLs, policies, or owner workflows.
6. **Verify and report:** check effective permissions on each target, update incident/Leaver status, and feed recurring root causes into preventive controls.

An `ALLOWED` event after departure does not by itself prove theft or malicious use, yet it is a mandatory signal to investigate. Never dismiss it merely because logs show the IdP account was disabled.

## 15. End-to-End Testing and Acceptance Criteria

Testing a single `disableUser` API call is insufficient. Run **full-chain simulations** with a test identity holding multi-system rights and pre-created sessions/tokens:

| Test | Initial condition | Result to prove |
|---|---|---|
| **New SSO login** | Test user has an IdP session | Denied after the Leaver effective timestamp |
| **Active application session** | Signed in before Leaver | Invalidated per design and acceptable latency |
| **Access/refresh tokens** | Valid unexpired tokens | Revoked/timed out or denied at target within policy limits |
| **SCIM deactivation** | SaaS provisioned user | User inactive in SaaS; related local rights checked |
| **Secondary admin account** | `user-admin` principal linked to same person | Disabled even though outside primary IdP user |
| **SSH/API keys** | Individually issued credentials | No longer accepted; removed across relevant targets |
| **Nested RBAC/groups** | User holds indirect permissions | Effective permissions gone on protected resources |
| **Connector error or timeout** | One target temporarily unreachable | Opens owned exception, retries, does not falsely close case |
| **Duplicate / out-of-order events** | Send Leaver repeatedly or adjust valid dates | Handled idempotently, does not re-grant access unapproved |
| **Leaver owns a workload** | Service account still serves production | Owner handed over; individual credentials/rights revoked |

In systems with high-risk access, measure elapsed time from the effective event until **permissions are truly unusable at the target**. Separate provisioning errors from missing inventory data; neither should ever be reported as complete.

### Useful Metrics

- **Effective revocation latency:** from `effectiveAt` to target-confirmed removal, segmented by application criticality.
- **On-time Leaver completion rate:** counted only when all required targets are verified.
- **Count of active accounts/credentials belonging to Leavers:** broken down by privileged, cloud, SaaS, legacy.
- **Count of post-Leaver allowed sessions/events:** tracked by severity, investigated to exclude false positives.
- **Percentage of connectors with end-to-end deprovisioning tests** and **count of overdue owned exceptions**.
- **Percentage of accounts unmapped to people** or with inactive owners, as they heighten omission risk.

Time targets (SLAs/SLOs) must be set by the organization according to risk and system capabilities. Never apply one uniform threshold across every resource and declare victory, since tokens, sessions, APIs, and legacy apps enforce differently.

## 16. Design Checklist to Prevent Recurrence

- [ ] Authoritative HR/contract source with stable person IDs emitting Leaver events.
- [ ] Explicit effective timestamps supporting both planned and emergency terminations.
- [ ] Inventory covering primary users, secondary users, local accounts, SaaS, cloud, keys, and partner accounts.
- [ ] Business and technical owners assigned for every application/connector/exception.
- [ ] IdP disables user and blocks new logins; handles SSO sessions per platform capability.
- [ ] SCIM or connectors revoke at each target; read back state after execution.
- [ ] Inspect tokens, refresh tokens, PATs, API/SSH keys, certificates, and PAM/vault access.
- [ ] Inspect role permissions, nested groups, direct grants, and effective ABAC policies.
- [ ] Evidence-backed manual workflow for unintegrated applications.
- [ ] Ownership handover for roles, apps, workloads, secrets, and sponsorships of departing users.
- [ ] Idempotent retries, alerting, escalation, and explicit incomplete-exception states.
- [ ] Reporting and tests confirming permissions are **genuinely revoked** at target systems.

## 17. Self-Assessment Scenario Questions

**Scenario A.** HR terminates a contract at 17:00. The IdP disables the user at 17:01, yet an application session keeps accessing data until 22:00. Can Leaver be declared complete at 17:01?

**Answer:** No. That proves only IdP disabling. Application sessions, invalidation capabilities, allowed lifetimes, and actual revocation measures must be assessed.

**Scenario B.** A SaaS app supports SCIM and returns HTTP 200 on deactivation. Is further checking needed?

**Answer:** Yes. Verify the user is inactive in the SaaS app, along with local roles/credentials and sessions per app capability. SCIM does not guarantee revoking every standalone token or session.

**Scenario C.** A departing employee previously created a service account running backups. IAM sees the creator is a Leaver and moves to delete the service account immediately. What is wrong with that decision?

**Answer:** The service account belongs to a workload that may serve production. Hand over ownership, inventory credentials and dependencies, revoke the former employee's personal access, and migrate safely.

**Scenario D.** A contractor has no HRIS record yet still has a SaaS user after their contract ends. How can this omission be prevented?

**Answer:** Use partner/contract lifecycle sources and internal sponsors, link stable identity IDs to SaaS accounts, attach permission end dates, and verify deprovisioning when contracts expire.

**Scenario E.** Security sees an `ALLOWED` API event from a departed user despite the IdP being disabled. What is the first step?

**Answer:** Verify identity–event mapping, timestamps, and log sources; swiftly restrict the remaining valid path per risk, preserve evidence, open an investigation, and inspect other credentials/targets.

**Scenario F.** A connector repeatedly times out. The Leaver workflow records `SUCCESS` because it enqueued the request. Where is the flaw?

**Answer:** Enqueuing a command does not prove revocation. Status must reflect `REVOKE_REQUESTED` or an exception, run controlled retries, and mark complete only after target reconciliation.

## Conclusion

**"Failure to revoke on departure" is a severe anti-pattern because a terminated relationship still leaves usable access paths behind.** A proper Leaver workflow starts from trustworthy identity data, identifies every principal and entitlement tied to the person, disables the IdP account, blocks new SSO sign-ins, handles SCIM and local accounts, revokes sessions/tokens/keys, inspects effective RBAC/ABAC permissions, and hands over workload ownership. Final proof must be **actual state at each target system**, supported by exception governance and auditability. Only when Joiner–Mover–Leaver is linked to verified revocation can an organization genuinely reduce residual access and sustain accountability in IAM.
