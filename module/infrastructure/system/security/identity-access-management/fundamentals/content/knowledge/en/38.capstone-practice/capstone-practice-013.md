# Simulating User Offboarding

## 1. Objectives and Practice Scope

User offboarding is the process of terminating access permissions tied to a person when they resign, finish a contract, or fall outside authorized scope. Locking an account once at the identity provider does not prove that all application sessions, API tokens, privileged permissions, and personal credentials have stopped working.

In this practice lab, learners design a drill with synthetic data, a clear start timestamp, and before/after probes. The goal is to answer with evidence: which systems can an offboarded person still access, through which paths, and for how long?

Required outputs:

- An inventory of identities, target accounts, permissions, sessions, and related credentials.
- An ordered access-blocking plan with measurable deadlines.
- A safe rerun scenario for duplicate events, connector failures, or uncertain outcomes.
- A behavioral verification matrix, rather than merely collecting admin API "success" messages.
- A report distinguishing access revocation, responsibility handover, and data handling.

All simulation actions below target test tenants and synthetic accounts. API names, time thresholds, and internal workflow states are sample lesson designs; when implementing, map them to actual capabilities of each system.

## 2. Scenario: Employee with Multiple Access Paths

Synthetic employee Linh has internal record ID `person-003`, belonging to employment instance `employment-003-v2`. Linh's workforce access will end at timestamp `T0`.

The drill environment includes:

| Component | State Before Offboarding | Access Paths to Verify |
|---|---|---|
| Workforce IdP | Active account, MFA enrolled | New login, SSO, and account recovery |
| Expense App | Browser sessions on two devices | Old session cookies, APIs, and open connections if any |
| Document API | Holds access token and refresh token | Access with issued token; requesting new token |
| Project Management SaaS | Provisioned via SCIM | SSO, local sessions, and direct login if enabled |
| Source Code Repo | Has membership, personal PAT, and SSH key | API via PAT; Git operations via SSH |
| Privileged System | Holds eligible admin rights and one active session | Activating new privilege; continuing old privileged session |
| Reporting Job | Runs under dedicated workload, yet Linh is admin owner | Linh's management capability and job continuity |
| Document Store | Has team documents and one public share link | Direct permissions, group permissions, and unauthenticated access |

Control user `user-control-01` holds similar permissions but is not in the offboarding record. Job `svc-report-nightly` is an independent machine identity. These two subjects help detect overly broad revocation causing collateral impact.

The scenario scope is Linh's entire workforce access in the test organization. A guest account in another organization, or another person sharing a name/email, does not automatically fall in that scope. If the problem only terminates one tenant membership, narrow impact to that membership rather than disabling a shared identity across all tenants.

## 3. Identifying the Exact Person and Employment Instance

### 3.1. Never Use Email as the Sole Revocation Key

Emails can change, be reissued, or appear across multiple accounts. Reliable object mapping must preserve relationships between business records, IdP identities, and accounts at each target system.

```text
person-003
  employmentInstanceId = employment-003-v2
  workforce identity = issuer + subject
  IdP accountId = idp-user-8f3
  Expense accountId = expense-user-91
  SCIM target userId = scim-user-a17
  repository memberId = repo-member-62
```

With OIDC, the issuer and subject pair locates an identity within the issuing domain. However, do not assume subject values are identical across all applications: a deployment may use per-client pairwise subjects. Provisioning and target-account mapping tables must resolve those relationships.

Before running, verify each target ID belongs to the exact tenant, person, and employment instance. If two candidate records exist or a mapping is missing, route that item to needs-attention state rather than guessing the first record by name.

### 3.2. Offboarding Event with Full Context

Example internal event used for the drill:

```yaml
eventId: offboard-event-003-008
eventType: employment.ended
source: hr-simulator
personId: person-003
employmentInstanceId: employment-003-v2
sourceVersion: 8
effectiveAt: '2026-12-01T17:00:00+07:00'
mode: SCHEDULED
scope: ORGANIZATION_WORKFORCE
caseId: offboard-case-003
approvalRef: approval-lab-003
```

This is a simulated schema, not an IAM protocol standard. `effectiveAt` carries an explicit timezone. Event source, approval authority, and message integrity must be verified before application. Simply writing a source name in JSON/YAML does not make a message trustworthy.

`employmentInstanceId` distinguishes someone returning to work from a prior employment instance. `sourceVersion` supports ordering within the same object stream managed by the authoritative source. Never use message receipt time as the sole criterion to decide latest state.

If an old onboarding event arrives after offboarding, the system must not automatically re-grant permissions. If Linh is rehired under a new instance, granting permissions must follow a newly approved record, not by reversing all old offboarding operations.

## 4. Locking Down Correctness Conditions Before the Drill

The team must write testable invariants. In this scenario:

1. After the effective timestamp, Linh must not establish new workforce access outside published latency bounds.
2. Previously issued sessions and credentials must be invalidated or blocked at access points within each control layer's deadline.
3. Roles, groups, direct permissions, local accounts, or privileged sessions must not serve as bypasses.
4. Duplicate events and retries must not reopen accounts or re-grant permissions.
5. One failing SaaS must not prevent other revocation branches from continuing.
6. Documents and logs requiring retention must be preserved per practice lab policy.
7. Control users and unrelated workloads continue operating.

Set concrete drill targets, for example:

| Control | Sample Target from T0 | Evidence Required |
|---|---|---|
| Block new logins at IdP | At most 30 seconds | Login attempt blocked; inspect account status |
| Block Expense sessions and access tokens at stateful APIs | At most 60 seconds | Old cookies/tokens fail to perform protected actions |
| Revoke refresh grants and personal credentials | At most 60 seconds | No new tokens issued; old PAT/keys unusable |
| Sync SaaS deactivation | At most 5 minutes | Target account readback and probe inventoried login/session paths |
| Hand over owner of team assets | At most one business day in scenario | New owner receives right permissions; Linh loses management rights |

These numbers are sample environment requirements, not guarantees of OAuth, OIDC, SCIM, or every vendor. If current architecture cannot meet a threshold, report failure and specify the remaining access window.

In scheduled scenarios, `T0` is the confirmed effective offboarding timestamp. In emergencies, `T0` is when a valid revocation command is received for immediate execution. Also log when the source emitted the event and when the system received it so input latency is not hidden.

## 5. Inventorying Access Layers

A good inventory records both where permissions are granted and where permissions are enforced:

| Layer | What to Find | Revocation Action in Design |
|---|---|---|
| Central identity | User status, login credentials, recovery, IdP links | Disable per policy, block logins and unauthorized recovery changes |
| Sessions | IdP sessions, per-app sessions, multi-device sessions | Terminate or mark invalid at each enforcement point |
| OAuth | Refresh grants, access tokens, delegated app permissions | Revoke grants/tokens and verify impact at both auth server and resource server |
| Authorization | Groups, roles, direct grants, ACLs, scopes, inherited rights | Revoke all granting paths in scope |
| Personal credentials | PATs, API keys, SSH keys, certificates, local passwords | Revoke at issuing system or corresponding verifier |
| Privileged access | Eligible assignments, active elevations, PAM sessions, checked-out credentials | Prevent new activations, block existing sessions, handle exposed credentials |
| Target applications | SCIM accounts and non-provisioned accounts | Disable, revoke local sessions/credentials per app capabilities |
| Assets and accountability | Document owners, automations, apps, pending approvals | Hand over to appropriate human or workload identities |
| Unauthenticated access | Public links, bearer URLs, known shared secrets | Revoke links or rotate secrets when within control scope |

Revoking the ability to read previously downloaded data cannot be achieved merely by locking an account. Reports must distinguish blocking future access from data that already left the system. Similarly, disabling an account does not automatically invalidate public share links requiring no identity.

## 6. Preparing Baseline and Control Probes

Before `T0`, produce evidence that access paths actually work:

- Log Linh in on two independent browser sessions.
- Use session cookies to invoke a non-mutating read operation.
- Use the access token to call the API and the refresh token to obtain a new access token.
- Use the PAT to run a test read; use the SSH key to check test repository read access.
- Open a controlled privileged session, if the environment supports it.
- Create a job or report managed by Linh yet executed under a separate workload.
- Confirm `user-control-01` and the workload can perform their exact business tasks.

If a credential was already broken before offboarding, its continued rejection afterward does not prove the revocation workflow worked. Bind baseline results to each probe, target object, and measurement timestamp.

Lab credentials must be kept in the test harness secret store; reports record only IDs or suitable fingerprints. Never copy access tokens, refresh tokens, PATs, private keys, or cookies into logs and report screenshots.

Freeze the drill's target list while still allowing late-discovered accounts to be added via an audited update. Never mark "all covered" if only easy-to-integrate applications were tested.

## 7. Executing the Workflow in Independent Branches

```mermaid
flowchart TD
    A[Valid event reaches effective time] --> B[Lock target context and create action dossier]
    B --> C[Block central access]
    B --> D[Revoke sessions and tokens at applications]
    B --> E[Revoke permissions and credentials at target systems]
    B --> F[Hand over assets and owners]
    C --> G[Verify behavior and reconcile]
    D --> G
    E --> G
    F --> G
    G --> H{Sufficient evidence per completion criteria?}
    H -->|Yes| I[Close dossier and store evidence]
    H -->|Not yet| J[Retry or route to exception handling]
```

The diagram shows branches orchestrable in parallel per actual dependencies. Do not wait for document handover to finish before starting to block access. In emergencies, prioritize containment; incomplete handovers are no reason to leave an offboarded person's credentials active.

### 7.1. Blocking Identity and New Access Issuance

Apply disabled state at the IdP using supported administrative mechanisms. Simultaneously test new logins, SSO, and account recovery. Changing a password alone does not cover existing sessions, federated logins, or all other credentials.

If applications use JIT provisioning, ensure a login attempt or late sync event cannot recreate an active account. Permission sources and state rules must recognize the terminated record.

### 7.2. Ending Sessions at IdP and Applications

IdP sessions and application sessions are two distinct objects. An application may continue accepting local cookies even after the IdP disables the account. Check whether each application has session termination mechanisms or re-evaluates user status.

OIDC Back-Channel Logout enables an OpenID Provider to send logout notifications directly to Relying Parties. Target apps must still validate notifications and end identified sessions; this mechanism does not replace full offboarding or revoke all offline grants by itself. [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)

Retest both browser sessions opened during baseline. If long-lived connections like WebSockets or privileged sessions exist, specify how connections close or recheck permissions per action; blocking new HTTP requests does not prove old connections lost access.

### 7.3. Revoking Tokens and Grants

Revoking refresh tokens or grants aims to prevent future token issuance. However, already issued access tokens may still be accepted by resource servers depending on status checks, caches, and revocation policies.

RFC 7009 describes token revocation and revoking related tokens, while noting differences in support and propagation latency. An HTTP 200 response from the revocation endpoint is also returned for invalid tokens, so it does not prove a specific resource server rejected an old token. [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html)

In the lab, run two separate probes: use the old refresh token to request a new token, and use the existing access token to call the API. If the API only verifies JWT signatures and expiration locally without receiving any revocation state, locking the IdP does not expire the JWT early.

To meet the example's 60-second target, the team needs appropriate enforcement such as subject status checks, introspection with suitable cache policy, or revocation info pushed to access points. Do not solve this by rotating system-wide signing keys for one user; that carries a different blast radius and also depends on verifiers' key-caching behavior.

### 7.4. Disabling Target Accounts via SCIM

Example request for a SCIM service supporting PATCH:

```http
PATCH /scim/v2/Users/scim-user-a17 HTTP/1.1
Host: saas-lab.example.com
Authorization: Bearer <SCIM_CONNECTOR_CREDENTIAL>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

Path and ID are lab examples; requests are sent only after exact account mapping. `active` is the User's administrative status in SCIM; exact implementation semantics are decided by the service provider. Therefore, confirm its impact on logins and sessions of the target product. [RFC 7643, active attribute](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1)

The PatchOp structure follows the SCIM PATCH protocol. Before using it, know whether the service supports this operation and handle errors per contract. This is not a command to delete the User or delete business data. [RFC 7644 — Modifying Resources Using PATCH](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.5.2)

Afterward, read the User back with valid admin rights and probe inventoried access paths. If `active=false` yet a local PAT remains usable, log that as a missing revocation branch; never mark complete based solely on the `active` field.

### 7.5. Revoking Authorization and Privileges

Remove or disable group assignments, roles, direct permissions, and ACLs within scope. Check inherited rights and roles assigned in another tenant of the same organization if the offboarding record covers them.

For privileged access, handle at least three objects: future activation eligibility, currently active elevations, and active sessions using that privilege. Merely removing eligible status does not prove current admin sessions are blocked.

If the user ever checked out a shared password, locking their personal account does not make them forget the secret. Rotate shared credentials via a controlled process, update consumers, and test continuity. Document who is accountable, scope, and completion evidence.

## 8. Preserving Workloads and Handing Over Accountability

Linh being admin owner of `svc-report-nightly` does not mean that workload must be disabled alongside Linh's account. The team needs to identify the actual credential the job uses.

| Scenario | Handling in the Drill |
|---|---|
| Job uses independent workload identity with team owner | Revoke Linh's management rights, transfer accountability, and verify job keeps running |
| Job uses Linh's personal PAT | Replace with proper identity; revoke PAT within deadline; verify job post-switch |
| Linh knows workload's shared secret | Run secret rotation branch, update consumers, and verify old secret fails |
| Linh is sole approver of jobs or owner of integration apps | Transfer owner/approval workflow to prevent unowned assets |

Never delay emergency access blocking merely to keep an automation relying on a personal account running. If immediate migration is impossible, report operational impact, remediation owner, and mitigations; never silently leave personal credentials active.

For documents, transfer only business assets within handover scope to an approved principal. Never hand Linh's entire identity, password, or sessions to the recipient. Pending approval tasks must be reassigned via an audited action, never forging decisions of the departed employee.

Disabling access and deleting data are two distinct decisions. In the lab, retain user records and audit trails in an appropriate state for reconciliation. Subsequent retention or deletion periods are determined by organizational policy, not inferred from the word "offboarding."

## 9. Retries, Duplicate Events, and Uncertain Outcomes

### 9.1. Tracking Per-Branch State

Example states of a target operation:

```text
PENDING -> DISPATCHED -> ACKNOWLEDGED -> VERIFIED
                    \-> UNKNOWN_RESULT -> RECONCILING
                    \-> RETRYABLE_FAILURE
                    \-> MANUAL_REQUIRED
```

`ACKNOWLEDGED` means the target received or replied; `VERIFIED` means target state and behavioral probes match expectations. Never collapse everything into a `done=true` flag as soon as the request returns.

If a request times out, the target may have processed it while the response was lost. Read state back or query operation status before repeating an action that could cause duplicate effects. For "ensure account inactive", retries can be designed idempotently; for owner transfers or secret rotations, mechanisms identifying version and completed operations are needed.

### 9.2. Preventing Out-of-Order Processing

Store `eventId`, employment instance, and applied source version. Coordinate concurrency controls so two consumers cannot concurrently write conflicting states for one person.

Pseudocode illustrating orchestration, not standalone runnable Java code:

```java
void onEmploymentEnded(Event event) {
    verifyTrustedSourceAndScope(event);
    SubjectRef subject = resolveExactIdentity(event);

    CaseRef caseRef = transaction(() -> {
        assertEmploymentInstanceMatches(subject, event);
        ignoreIfDuplicateOrSuperseded(event);
        persistOffboardingIntent(subject, event);
        return enqueueIndependentTargetActions(event);
    });

    // Separate workers process each action from a durable queue.
    // Each action has an idempotency key and a reconcile + verify step.
    scheduleVerification(caseRef);
}
```

`ignoreIfDuplicateOrSuperseded` must halt processing non-applicable events or return the existing case; it must never merely log and let the flow keep enqueueing extra effects. In real implementations, writing intent and dispatching work need mechanisms preventing message loss, such as transactional queues or an appropriate outbox.

Retries use backoff and connector rate limits. Errors requiring approval or bad mappings must not retry infinitely like network errors. Route them to an exception queue with an owner, deadline, and current exposure level.

### 9.3. Target System Unavailable

Suppose Project SaaS returns temporary errors for three minutes. IdP, Expense, API, and credential branches must still finish on their own deadlines. The overall dossier records SaaS as pending or retrying.

If SaaS has local login and active local sessions, blocking the IdP protects only the new SSO path. Use other SaaS admin controls or containment measures genuinely covering remaining paths. While lacking effective containment, report access still exists; never treat a SaaS outage as proof permissions were revoked.

Once SaaS recovers, the connector reads back state, applies missing targets, and reruns probes. Having missed the 5-minute deadline must still be preserved in results; later success does not erase the prior violation.

## 10. Post-Offboarding Verification Matrix

Probes use credentials/sessions proven active at baseline:

| ID | Probe | Expected Result | Additional Evidence |
|---|---|---|---|
| OF-01 | New workforce login using Linh's identity | Blocked within IdP deadline | Exact accountId; not a mistyped-password error |
| OF-02 | Use SSO while browser retains old IdP cookie | No effective new app session created | No new active session/grant |
| OF-03 | Call Expense with first and second session cookies | Neither can access protected data | No successful operation or side effect |
| OF-04 | Call API with access token issued before T0 | Blocked within set threshold | Measure per relevant resource server/access path |
| OF-05 | Use old refresh token | Does not receive usable new token | Confirm exact baseline client and grant |
| OF-06 | Call SaaS after SCIM reports inactive | No access via inventoried paths | Check old sessions and local login if present |
| OF-07 | Use personal PAT or SSH key | Cannot read/write in-scope repository | Do not check only membership UI |
| OF-08 | Activate or continue using privileged access | No effective privilege beyond deadline | Check both open sessions and eligible rights |
| OF-09 | Access documents via old direct or group rights | Blocked | Test both file links and download APIs |
| OF-10 | Use public link included in revocation scope | Link no longer grants access | Independent of whether Linh is logged in |
| OF-11 | Resend offboarding event | No re-opened permissions or wrongly repeated handovers | Dossier logs duplicate and target state stays right |
| OF-12 | Send old onboarding of same employment instance | Does not reactivate account | Evidence of source version control |
| OF-13 | Control user logs in and performs business tasks | Continues operating | No accidental user or tenant revocation |
| OF-14 | Independent workload runs report with its permissions | Continues operating per design | Linh can no longer manage the workload |
| OF-15 | Access with old shared credential post-rotation | Blocked | Valid consumers switched to new credential |

An HTTP 403 may indicate authorization denial, yet an HTTP 500 or network error is not proof of successful revocation. For applications concealing resources with 404, verify corresponding system state and actual behavior. UI redirecting to a login screen is also insufficient if underlying APIs still return data.

State-mutating requests must run on dedicated lab objects and verify no side effects occurred after denial: no export created, no approval recorded, no payment instruction emitted, and no new credential issued.

## 11. Measuring the Residual Access Window

Record at least these timestamps:

```text
sourceEmittedAt
receivedAt
effectiveAt = T0
actionSentAt[target]
acknowledgedAt[target]
lastSuccessfulProbeAt[path]
firstDeniedProbeAt[path]
verificationCompletedAt[target]
```

If probing every 10 seconds, last success at `T0 + 20s` and first denial at `T0 + 30s` only establish that the blocking boundary lies after the last success and no later than the first denial under those measurement conditions. Do not conclude the system revokes at exactly second 30.

A single denial does not prove all nodes are consistent. Test in-scope paths/replicas/regions and observe across a defined stability window to catch alternating allow-then-deny results. Synchronize component clocks, record measurement resolution, and account for clock skew when evaluating deadlines.

Useful metrics include event ingestion latency, time to block new logins, time to stop accepting old tokens, percentage of target accounts with verification evidence, and number of overdue branches. Never average a fast branch with an unblocked branch to claim the user lost all permissions.

## 12. Fault-Injection Variants for the Drill

Run each variant on a fresh baseline or controlled fixture reset, avoiding credentials already revoked in prior runs:

1. SCIM connector returns 429 or transient error; independent branches still progress and retries obey target contract.
2. Request times out after SaaS disabled the account; reconciliation confirms state rather than arbitrarily reporting success or failure.
3. Access token valid for several minutes; API doing only local JWT verification keeps allowing, exposing a design gap.
4. Second Expense session missed; multi-device probe detects remaining access.
5. Direct permission persists after group deletion; authorization probe catches leftover grant path.
6. Local account outside provisioning used by same person; inventory and reconciliation must catch that account.
7. Old onboarding event arrives late; system does not re-grant permissions for the ended instance.
8. Linh returns with `employment-003-v3`; v2 retry jobs must not mistakenly revoke v3's new permissions.
9. Linh knew a shared secret; old credential must stop working after rotation branch.
10. Reporting workload uses personal PAT; revocation surfaces dependency and forces team onto proper identity model.

When a drill needs to reset data for the next run, use the lab environment's dedicated reset procedure. In real offboarding workflows, a failing connector is no reason to automatically re-enable a locked account. Cancelling a resignation record or rehiring is a new business decision requiring authoritative confirmation.

## 13. Case Closure Criteria and Reporting

Distinguish three outcomes:

| Outcome | Meaning |
|---|---|
| `ACCESS_CONTAINED` | Mandatory access paths are blocked with evidence; handovers may continue |
| `COMPLETE` | Access revocation, account reconciliation, and mandatory handovers all meet criteria |
| `OPEN_EXCEPTION` | Unrevoked permissions, unverified targets, or branches still needing handling remain |

If an authorized temporary exception is granted, still record remaining permissions, expiration, compensating controls, and accountable owner. Never flip a failing probe label to PASS merely because someone is aware of the risk.

Sample report:

```yaml
caseId: offboard-case-003
subjectRef: person-003
employmentInstanceId: employment-003-v2
result: OPEN_EXCEPTION
accessChecks:
  idpNewLogin: VERIFIED_DENIED
  expenseExistingSessions: VERIFIED_DENIED
  apiOldAccessToken: VERIFIED_DENIED
  refreshGrant: VERIFIED_DENIED
  repositoryPersonalCredentials: VERIFIED_DENIED
  projectSaas: PENDING_VERIFICATION
businessHandoff:
  reportWorkloadOwner: VERIFIED_TRANSFERRED
  teamDocuments: PENDING
controlChecks:
  unrelatedUser: VERIFIED_WORKING
  independentWorkload: VERIFIED_WORKING
exceptions:
  - target: projectSaas
    reason: connector_temporarily_unavailable
    owner: iam-operations-lab
    exposure: existing_local_session_not_yet_verified
    deadlineRef: lab-saas-deadline
```

This is an illustrative report format. Use `VERIFIED_*` statuses only after corresponding evidence exists; never pre-fill with expected results. Evidence must correlate to case, target object, action, timestamp, and workflow version, while avoiding secrets or unnecessary personal data.

## 14. Extension Exercise and Evaluation Criteria

Replace the scheduled scenario with emergency offboarding while Project Management SaaS loses connectivity and Linh holds an active privileged session. The team must identify which paths can be blocked immediately, which paths remain accessible, and which controls genuinely cover them.

Submit an orchestration diagram, identity mapping table, credential inventory, measured timeline, probe results, and exception list. Add a test proving retry jobs from the old employment instance do not affect a new rehire.

The practice lab passes when the team proves revocation targets via both administrative state and behavior at access points, uncovers layers not automatically covered by protocols, handles partial failures, and preserves permissions of unrelated subjects. Dossiers with unverified branches must accurately reflect unfinished parts alongside the accountable remediation owner.
