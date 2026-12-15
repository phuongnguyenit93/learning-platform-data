# Deprovisioning account

## 1. Deprovisioning is an access-revocation outcome, not merely a status flag

**Account deprovisioning** is the process of terminating or narrowing the access granted to an identity within a defined scope. It may be triggered when a user leaves the organization, ends a contract, loses membership, changes duties, or upon an information security decision.

A system cannot conclude that deprovisioning succeeded merely because an accounts table has `active = false`. The user may still retain valid application sessions, access tokens, API keys, certificates, permissions in other systems, or active data download links.

In the **Identity management** chapter, requirements must turn the goal "people whose eligibility has ended can no longer access" into verifiable criteria:

- Which identity and which slice of permissions must terminate.
- Which event is authoritative and when the revocation obligation begins.
- Where permissions are issued or used and therefore must be processed.
- Deadlines for closing each access path.
- Verification evidence, failure behavior, and accountable owners.
- How data is retained, handed over, or processed after access is closed.

The following terms are related but not synonymous:

| Operation | Purpose | What is not guaranteed |
|---|---|---|
| Disable account | Disallow account usage at status-checking gates | Existing sessions, tokens, or local permissions may stay alive |
| Suspend | Pause within a scope, potentially pending investigation or decision | Does not necessarily terminate eligibility or process data |
| Revoke | Invalidate a specific credential, session, grant, or permission | Other access paths may remain |
| Deprovision | Bring access in scope to the requested state and verify the result | Does not automatically mean data has been deleted |
| Delete | Remove a record or data per approved rules | Does not automatically revoke all previously issued secrets or tokens |
| Offboarding | Organization departure workflow covering people, devices, data, and access | Deprovisioning is only one part of a broader process |

This lesson focuses on specifying security requirements for deprovisioning. The deadlines and models in examples are illustrative decisions for learning how to write requirements, not default rules for every organization.

## 2. Starting from assets and the threat model

Consider a multi-tenant learning platform with learner, instructor, support staff, and service accounts. The same person may simultaneously be an employee of one tenant and a learner in another program.

The eligibility source emits change events; the identity service coordinates revocation across the identity system, applications, sessions, local permissions, and additionally issued credentials.

| Risk ID | Scenario | Impact | Required control group |
|---|---|---|---|
| R-DP-01 | Eligibility ended yet logins still succeed | New access created | Session and credential issuance gates check effective state |
| R-DP-02 | Account locked yet old sessions/tokens remain usable | Continued data reading or modification | Revoke where permissions are enforced |
| R-DP-03 | Local permissions or credentials exist outside the IdP | Bypassing central identity system | Inventory and handle entire access surface |
| R-DP-04 | Wrong person or tenant scope targeted | Locking legitimate user or missing permissions to revoke | Stable identifiers and explicit scope |
| R-DP-05 | Stale event arrives late or sync recreates account | Closed access restored | Event versioning, effective ordering, and blocking unintended recreation |
| R-DP-06 | Connector fails yet workflow reports completion | Lost evidence and open access path | Result verification, retries, and unknown state |
| R-DP-07 | Departed user knows shared secrets | Continued access using another identity | Assess exposure, rotate secrets, or block usage paths |
| R-DP-08 | Account deletion breaks ownership and audit | Data loss or broken accountability trail | Data handover and preserving identity references |
| R-DP-09 | Jobs, streams, or links keep running | Access continues past deadline | Checkpoints for ongoing activities |

Deprovisioning cannot retrieve data someone validly downloaded earlier. Requirements must distinguish preventing new access, stopping live activities, and handling data copies still under system control. Do not promise to revoke copies outside technical control.

## 3. Identifying the right identity and scope to revoke

### 3.1. Use stable identifiers instead of names or emails

A revocation request must bind to a stable subject ID within the right identity realm, i.e., managed identity space. Email, username, display name, and employee ID may change or be reassigned; fuzzy matching must never be used to pick an account to lock.

A minimal mapping profile should specify:

| Data element | Meaning |
|---|---|
| Subject ID and realm | Internal identity to process |
| Source identity reference | Record in the authoritative source |
| Membership or assignment ID | Specific membership or duty being terminated |
| Tenant and resource scope | Affected organizational unit and permission set |
| Account references | Corresponding accounts in each target system |
| Lifecycle generation | Lifecycle generation to distinguish valid re-grants |
| Security holds | Active blocks from information security processes |

If mapping is ambiguous, the workflow must raise an investigation error or apply a risk-approved protective measure; never pick an account with a similar email and report success.

### 3.2. Terminating one membership does not inherently delete the whole identity

For example, an instructor's contract ends in tenant A while they remain a learner in tenant B. A requirement may state:

> Revoke roles, assignments, staff-scoped sessions, and credentials issued for the membership in tenant A. Preserve learner access in tenant B if that membership remains valid and no global hold exists.

Execution must account for multi-scoped tokens or sessions. Old sessions may need revocation followed by re-authentication with remaining valid permissions; never let a multi-scoped token retain A's permissions just because the user still holds B's.

If a decision requires suspending the entire identity due to an incident, its scope differs from ending a single membership. Events must express this distinction. An HR source must not automatically delete an independent learner entitlement merely because both memberships belong to one person.

### 3.3. Relationship to service accounts

The creator, owner, and credential holder of a service account may be three different parties. Do not automatically disable every service account a departed user once created, as that may disrupt systems outside the termination scope.

Instead, identify a valid remaining owner, who knows the secrets, and which permissions need handover. Changing the owner's name does not invalidate old secrets. If someone whose access ended knows a usable secret, assess and close that path via secret rotation, usage restriction, or an equivalently effective measure.

Personal credentials such as user-created API keys still fall under personal revocation scope unless a separate decision converts them into a service identity with separately approved permissions and ownership.

## 4. Specifying trigger events and authority

An illustrative event:

~~~json
{
  "eventId": "event-demo-1042",
  "source": "membership-registry-demo",
  "sourceRevision": 18,
  "subjectRef": "subject-demo-01",
  "realmRef": "realm-demo",
  "membershipRef": "membership-demo-a",
  "scope": {
    "tenantRef": "tenant-demo-a",
    "membershipOnly": true
  },
  "requestedState": "DISABLED",
  "effectiveAt": "2030-06-01T08:00:00Z",
  "occurredAt": "2030-05-31T09:00:00Z",
  "reasonCode": "MEMBERSHIP_ENDED"
}
~~~

Dates and identifiers are mock data. No authentication secrets appear in the event. The contract must define which source may alter which membership types, source authentication, schema validation, scope, and message integrity.

Key fields include effective timestamp, source revision, reason, scope, and approval evidence if required by workflow. A free-form email or a request submitted by the subject account itself does not substitute for an authoritative event.

For scheduled changes, the system must durably persist the plan and trigger on time even across process restarts. If a valid schedule cancellation occurs before the deadline, record a new revision and check independent holds; do not merely delete a queued message.

### 4.1. Defining the measurement start point

In the sample scenario, `t0` is when the membership must lose effect according to the authoritative source. For immediate emergency decisions, `t0` is when the decision commits at that source.

Additional milestones:

~~~text
t0        = time the revocation obligation takes effect
tReceive  = time the orchestrator receives the event
tGate     = time the new-grant issuance gate is blocked
tClosed_i = time access path i is confirmed closed
tClosed   = time all paths in scope reach the required state
~~~

Late-arriving events must not reset `t0` to `tReceive` to make metrics look better. Event ingestion latency is part of the end-to-end chain to monitor. If a source sends a retroactive change, explicitly report the delay and SLA breach; never hide the window during which access remained open.

Clocks and timestamps must follow UTC conventions and appropriate synchronization quality. Revisions order changes from a single source; display timestamps alone do not resolve conflicts across multiple sources.

## 5. Turning objectives into deadlines and completion criteria

Illustrative platform deadline profile:

| Scope | Target from t0 | What must be proven |
|---|---|---|
| Issuing new sessions or credentials based on ended membership | No more than 60 seconds | Logins, refreshes, and credential issuance do not create new access for that membership |
| Existing standard access | No more than 5 minutes | Sessions, tokens, and local permissions no longer allow actions in the revoked scope |
| Privileged access or emergency decisions | No more than 60 seconds | All privileged paths in scope lose effect within the deadline |
| Progress visibility | Whenever each step changes state | Per-system results exist, not just a single global success label |
| Data handover | Per separately approved business deadline | Never use pending handover as a reason to keep a departed user's access open |

These are design targets needing validation, not measured outcomes. If a target system cannot meet them, change the architecture, add enforcement points, or document the gap; never falsely declare completion.

Paths using shared secrets also fall under corresponding access closure deadlines. If secret rotation takes longer without blocking the ineligible person from using it, the revocation goal is not met. A future key-rotation plan is not evidence that an access path is closed.

Two types of evidence must be distinguished:

- **Command sent or accepted:** connector received the request, queue holds the job, or API returned an accepted status.
- **Effective state verified:** target system enforces the block and provides appropriate evidence at the policy decision or enforcement point.

The final closure timestamp is not when the last command was sent. Measuring only succeeded steps misses the exact dangerous paths that are failing; unknown states must still appear in reports.

For a 5-minute maximum target, an average or p95 under 5 minutes does not prove every case passed. Report the count of overdue cases, their durations, and cases with an undetermined closure time.

## 6. Inventorying the access surface to deprovision

| Surface | Actions to consider | Common pitfalls |
|---|---|---|
| Central identity system | Close membership, prevent issuing new assertions or sessions in scope | Locking only the IdP and assuming all apps logged out |
| Application local accounts | Disable login paths and internal permissions | Forgetting fallback login routes |
| Browser and mobile sessions | Invalidate sessions or permission versions where used | Deleting cookies on only one device |
| Refresh tokens and grants | Block token exchange, revoke granted scopes | Blocking refresh while leaving issued access tokens active |
| Access tokens | Stop acceptance before expiry via appropriate mechanism | Checking only signature and ignoring revocation state |
| API keys, personal tokens | Invalidate at verifier and all related replicas/caches | Deleting management row while caches still accept the key |
| SSH keys or certificates | Revoke or block usage in corresponding targets | Assuming deleting a public key on one host suffices |
| Cloud or admin console access | Revoke active sessions and delegated grants | Removing only one group at the source |
| MFA and recovery factors | Prevent use for reactivation or obtaining new credentials | Letting password reset become a recovery path for closed membership |
| Sharing and delegation rights | Cancel grants, links, or act-on-behalf capabilities in scope | Revoking only direct roles |
| Jobs, streams, long-lived connections | Cancel or re-evaluate at defined checkpoints | Blocking only new requests |
| System-controlled files and download paths | Block subsequent downloads per contract | Unchecked signed links remain usable |
| User-known secrets | Rotate, narrow, or block usage per assessment | Transferring owner while keeping the same secret |

Not every system has every surface in the table. The requirement is an owner-backed inventory proving which paths exist and which are out of scope. "Not visible in the admin UI" is not proof of non-existence.

For self-contained tokens like JWTs, valid signatures and unexpired timestamps may let recipients accept them after the account is locked. To meet revocation deadlines, use mechanisms such as status/permission-version checks, revocation lists, or token lifetimes short enough under actual verification conditions.

Do not assume logout equals revoking all credentials. Device logout, IdP logout, and application session invalidation are distinct effects that must be specified separately.

## 7. Orchestration architecture and observable states

An illustrative architecture:

~~~mermaid
flowchart LR
    S["Membership source / security decision"] --> O["Orchestrator: validate scope and revision"]
    O --> J["Durable plan and tasks"]
    J --> I["IdP and grant gates"]
    J --> A["Apps and local permissions"]
    J --> T["Sessions, tokens, keys, and grants"]
    J --> D["Data, jobs, and owners"]
    I --> V["Per-target result verification"]
    A --> V
    T --> V
    D --> V
    V --> R["Progress, alerts, and audit"]
~~~

No specific orchestration product is mandated. Whether using a workflow engine or application code, state must be durable and sufficient for crash recovery.

### 7.1. Separating account state from workflow state

Account state at the grant gate answers whether that membership may be used. Workflow state answers what has been executed and verified so far. Never allow a "data handover in progress" workflow state to keep an account active once the revocation deadline arrives.

A sample state flow:

~~~text
RECEIVED -> VALIDATED -> SCHEDULED or REVOKING
REVOKING -> VERIFYING -> ACCESS_CLOSED
ACCESS_CLOSED -> DATA_PENDING -> COMPLETED
~~~

Failures or missing evidence may yield `ESCALATED` or `ACCESS_PARTIAL` alongside the steps blocking completion. Those are not alternate phrasings of success.

Each target system has its own state such as `PENDING`, `RUNNING`, `RETRYABLE_ERROR`, `UNKNOWN`, `VERIFIED`. Request acceptance codes do not suffice to transition immediately to `VERIFIED`.

`ACCESS_CLOSED` is used only when every access path in scope meets closure criteria. `COMPLETED` additionally requires data and handover obligations within the workflow to finish. If a project tracks only access, its naming and completion criteria must clearly reflect that scope.

### 7.2. Do not tie permission restoration to cleanup errors

If data transfer or notification fails, do not automatically re-enable permissions to "roll back the whole workflow." Revocation steps that have taken effect must remain. Restoring permissions is a separate security decision, not a default compensation for a later step's failure.

Tasks must have bounded retries, backoff, and pre-deadline alerts. Error queues need handling owners and traceability; moving a task there does not erase the revocation obligation.

## 8. Duplicate events, late arrivals, and account recreation

### 8.1. Idempotency must bind to effect

Messages may be redelivered after timeouts. The system must track event IDs and task state so one decision does not cause multiple unintended effects. Re-sending a disable command that already reached the desired state may succeed after confirming the right account and lifecycle generation.

However, idempotency is not simply ignoring every previously seen event ID. If an earlier task did not finish, reprocessing must resume or verify the outcome rather than marking success just because the event was "already received."

A task key may include the decision, target system, account reference, and lifecycle generation. Never let retries from an earlier departure mistakenly affect an account re-provisioned under a new decision.

### 8.2. Per-source revisions and cross-source precedence

For example, a source sends revision 18 to close a membership, then an older queued revision 17 arrives later with state `ACTIVE`. The stale revision must not restore permissions.

Revisions are comparable only within the contract of the same source and object. Number 20 from a learner roster does not inherently outrank number 19 from an information security process. Sources need explicit authority scopes and combination rules.

An active global hold must not be cleared simply because HR sends a newer profile update. Only a decision with proper authority may terminate that hold.

### 8.3. Preventing recreation from stale syncs

After an account is deleted or closed, a sync job might see an old source record and recreate it. The system must retain desired state or disablement traces sufficient to block that. A minimal trace can be a tombstone: a record indicating the identity, generation, and terminated decision.

Never reuse an identifier in a way that points an old person's credentials or links to a new person. When someone is validly re-onboarded, the workflow must explicitly determine whether the old identity is reused and how a new permission generation is created.

Valid re-provisioning must not revive old credentials. Tokens, keys, and recovery factors belonging to a terminated generation must stay invalid.

## 9. Closing race windows in sessions, tokens, and in-flight work

### 9.1. Race between login and disable

A scenario to test:

~~~text
A: reads account still ACTIVE
B: commits disable decision and increments state version
A: completes authentication and attempts to issue session
~~~

If A relies solely on the initial read, the system might issue a session after closed state was written. Session issuance gates must verify state and version at grant commit time using transactions, version compare-and-swap, or suitably consistent coordination.

One model uses `authEpoch`, the effective version of authentication state. Upon deprovisioning, increment the epoch and record the ungrantable state. Sessions or tokens bound to older epochs are no longer accepted per policy.

An epoch model works only when all relevant parties check it properly. A service checking only token signatures without knowing the new epoch will still accept old access. Epoch caches and refresh paths must stay within the committed revocation window.

For revoking a single membership, scoped versions or re-issuing sessions with remaining valid permissions may be needed. Incrementing a global epoch has broad impact and must be chosen deliberately rather than accidentally locking out all memberships.

### 9.2. Revoking refresh does not equal revoking access

Blocking refresh prevents obtaining new tokens via that grant, but existing access tokens remain usable until recipients stop accepting them. The revocation deadline must cover both.

Token handling mechanisms must specify:

- Token consumers and their corresponding permission scopes.
- Token lifetimes and allowed clock skew.
- Where revocation status or versions are checked.
- Cache lifetimes and behavior when the status source fails.
- Evidence that old tokens cease having effect before the committed cutoff.

If relying on natural expiration, the maximum lifetime plus validation skew must actually fall inside the revocation target. Do not use average token lifetime as evidence.

### 9.3. In-flight requests, long-lived connections, and started jobs

A data-writing request must link to the permission model at commit time. Simply flipping an account flag cannot guarantee stopping all running computations immediately; requirements must define checkpoints, cancellation behavior, and completed effects.

Streams or long-lived connections must recheck status or enforce deadline-based termination. Blocking only new connection handshakes leaves an active access path open.

User-initiated background jobs must be cancelled, scoped down, or transferred to a service identity with approved scope and accountability. Never let a job retain an indefinite snapshot of an ineligible user's permissions.

Handover decisions must not be used as a trick to bypass revocation. Prove who remains entitled to receive outputs and which permissions are truly necessary for the job to continue.

## 10. Dependency failures and verifying effectiveness

A distributed system may send a command successfully yet not know the outcome due to connection loss. `UNKNOWN` is a state needing resolution, neither success nor necessarily no-effect.

| Scenario | Behavior to specify | Required evidence |
|---|---|---|
| Target API times out after revocation command | Query state or safely retry by task key | Determine actual effectiveness, not just the call's error code |
| Target system is down | Keep obligation open, alert, and retry | Alternate blocking path if declaring access closed |
| Revocation state store unreachable | Permission consumers apply approved behavior, never skip checks | No deadline overrun via a bypass branch |
| Replica or cache holds stale state | Update or expire within budget | Measure across all consumption points, not just the source |
| Orchestrator process crashes | Recover durable plan and resume tasks | No lost steps, no reverting to `ACTIVE` state |
| Connector admin credential fails | Alert with owner and resolve before deadline | Do not hide failure behind a command-sent label |
| Data cleanup job fails after `ACCESS_CLOSED` | Keep access locked, handle data obligations separately | Never restore permissions to fix cleanup errors |

For privileged flows in the sample scenario, when effective state cannot be confirmed within trust boundaries, consumers must not continue granting access from stale state. Availability costs of this choice must be accounted for in design and dependency capacity.

Another system may use an approved degraded mode, provided it has explicit bounds and proves no conflict with revocation goals. Saying "fail open to avoid disruption" fails to disclose what risk was accepted and for how long.

### 10.1. Verifying to the required assurance level

Evidence may include authoritative state at target systems, revocation versions, confirmation that credentials are rejected by verifiers, and controlled checks with test accounts.

Do not store real passwords or harvest departed users' production tokens to test logins. Verification mechanisms must not create a new secret store. End-to-end tests use synthetic identities and credentials in controlled environments.

If a target system lacks reliable status feedback, another control point such as access-path isolation may be needed. To use that as closure evidence, all relevant bypass paths must be covered. A temporarily offline host does not prove credentials are revoked and will not work once the host reboots.

## 11. Data, ownership, and error recovery

### 11.1. Separating access revocation from data processing

Data may need retention, handover, restricted access, or deletion per the data owner's approved policy. Do not treat deprovisioning as a command to delete all content an account ever created.

Obligations should specify:

| Object | Questions to decide |
|---|---|
| Learning records or outcomes | Who continues managing them and who may view them? |
| Documents, reports, dashboards | To whom is ownership transferred, within which tenant? |
| Scheduled jobs and integration configs | Stop or move to a managed service identity? |
| Account-known secrets and keys | How are they invalidated or rotated? |
| Audit and author references | Which identifier is retained so actions remain explainable? |
| Backups | Upon restore, are revoked states preserved and newer decisions reapplied? |

Deleting an identity record must not destroy the ability to identify who performed audited actions. Minimal references or disablement records may be retained per data policy with matching read permissions and retention windows.

Restoring backups can reintroduce old `ACTIVE` states, old groups, or revoked keys. Recovery procedures must reapply current decisions and generations before opening service. Deprovisioning tests should include this scenario.

### 11.2. Recovering mistakenly processed accounts

A restoration request requires authority, scope, reason, and evidence independent of revoked credentials. Blocked accounts must never unlock themselves via a standard password reset flow.

Restoration should not mean replaying all historical roles, groups, API keys, and tokens. Evaluate currently valid permissions, independent holds, issue new credentials when needed, and keep prior-generation secrets invalid.

Removing a membership closure decision does not automatically lift a global information security hold. Workflows must clearly track which decisions are lifted and which remain active.

## 12. Audit and orchestration metrics

An illustrative progress event:

~~~json
{
  "eventType": "DEPROVISION_TARGET_VERIFIED",
  "decisionRef": "decision-demo-01",
  "subjectRef": "subject-demo-01",
  "scopeRef": "membership-demo-a",
  "targetRef": "learning-api-demo",
  "lifecycleGeneration": 4,
  "requiredState": "ACCESS_DISABLED",
  "verificationType": "AUTHORITATIVE_STATE_AND_VERSION",
  "policyVersion": "deprovision-demo-v1",
  "result": "VERIFIED"
}
~~~

Production implementations also need timestamps, task IDs, event sources, and evidence references. Do not log passwords, tokens, API keys, recovery codes, or raw sensitive response bodies in audits.

Audit and evidence read permissions must be scoped. Audits should connect decisions to each effect and operator without harvesting personal profiles beyond purpose.

Metrics should cover:

- Event ingestion lag relative to `t0`, including late-arriving events.
- Time to block new grants and time to close each access path.
- Counts of unverified targets, retry errors, `UNKNOWN` states, and SLA breaches.
- Percentage of accounts with complete mappings and target system owners.
- Sync attempts trying to recreate or restore closed permissions.
- Approved restoration cases where old credentials remain denied.
- Drift between desired state and observed state during reconciliation.

Periodic reconciliation is a supplementary detection layer for events, finding lost tasks or out-of-band local grants. Reconciliation cadence does not substitute for deadlines if it exceeds the revocation window.

Exceptions require a risk owner, justification, compensating controls, expiration date, and closure plan. Accepting an exception does not turn a live access path into a revoked one; reports must retain actual status and impact on targets.

## 13. Requirements specification and architecture traceability

Complete requirement example for issued access:

| Field | Sample content |
|---|---|
| ID | SR-DEPROV-04 |
| Objective | Block use of permissions belonging to a terminated membership |
| Risks | R-DP-02, R-DP-03, R-DP-09 |
| Scope | Active sessions, tokens, keys, grants, and live connections of the membership at inventoried targets |
| Obligation | All standard paths lose effect within 5 minutes from `t0`; privileged or emergency paths within 60 seconds |
| Enforcement points | Access consumption gates at apps, APIs, and targets, not solely the IdP |
| Dependencies | Identity state, account mapping, version/epoch, caches, connectors |
| Failure behavior | Do not mark closed when lacking evidence; never skip status checks outside trust contract |
| Owners | Identity team orchestrates; target system owners enforce; operations handles failures; infosec approves assurance level |
| Acceptance criteria | Old test credentials and sessions denied across all targets within deadline, including errors and hot caches |
| Limitations | Does not revoke data previously downloaded outside controlled boundaries |
| Exceptions | Explicitly record remaining live access; never relabel as `VERIFIED` |

Condensed traceability matrix:

| ID | Primary obligation | Risks and evidence |
|---|---|---|
| SR-DEPROV-01 | Map exact subject, realm, membership, and generation | R-DP-04; colliding names, changed emails, multiple memberships |
| SR-DEPROV-02 | Accept only decisions with proper authority, scope, and revision | R-DP-04, R-DP-05; spoofed, stale, duplicate, and conflicting-source events |
| SR-DEPROV-03 | Prevent new grants within 60 seconds from `t0` | R-DP-01; login, refresh, reset, and session-issuance race conditions |
| SR-DEPROV-04 | Revoke live permissions within deadlines | R-DP-02, R-DP-09; old tokens, multi-device sessions, streams, and jobs |
| SR-DEPROV-05 | Inventory local permissions, credentials, and fallback paths | R-DP-03; checking targets outside IdP and personal credentials |
| SR-DEPROV-06 | Handle shared secrets and owned service identities | R-DP-07; old secrets no longer grant out-of-scope access |
| SR-DEPROV-07 | Durable orchestration, safe retries, and per-target verification | R-DP-06; timeouts, crashes, `UNKNOWN` states |
| SR-DEPROV-08 | Prevent recreation or resurrection of prior-generation access | R-DP-05; stale syncs, re-onboarding, and backup restores |
| SR-DEPROV-09 | Separate data, handover, and access revocation | R-DP-08; manageable data, no re-enabling access due to cleanup errors |
| SR-DEPROV-10 | Audits and metrics retain source start time, never filter failures | R-DP-06; breaches, evidence, and coverage |
| SR-DEPROV-11 | Error recovery has separate decision and current permissions | R-DP-05; no resurrecting tokens, groups, or ungrounded holds |
| SR-DEPROV-12 | Every new system has a deprovision contract before receiving accounts | R-DP-03; mappings, owners, deadlines, and E2E test cases |

Each ID must tie to configurations, enforcement points, and evidence of a specific system. A connector supporting account deletion does not prove all revocation requirements are satisfied.

## 14. Acceptance plan across lifecycle and failure scenarios

The cases below are the example's test plan, not executed test results.

| Case | Action | Expected outcome |
|---|---|---|
| AT-DP-01 | Scheduled membership termination, restart orchestrator before deadline | Plan still triggers on time, preserving original `t0` |
| AT-DP-02 | Emergency decision on privileged account | No privileged paths remain within the sample profile's 60 seconds |
| AT-DP-03 | Person retains learner status while losing employee status | Revokes only targeted scope; multi-scoped tokens do not retain old access |
| AT-DP-04 | Colliding usernames or recycled email | Wrong person unaffected; uses exact ID and generation |
| AT-DP-05 | Replay same event multiple times | No erroneous side effects; unfinished steps resume verification |
| AT-DP-06 | Stale `ACTIVE` event arrives after newer `DISABLED` | Does not restore permissions |
| AT-DP-07 | Profile source sends newer update during global security hold | Does not lift hold without authority |
| AT-DP-08 | Login starts before, session issuance finishes after disable commit | Does not issue session using stale state/version |
| AT-DP-09 | Use old refresh token, access token, and session cookie | Each path blocked within its corresponding deadline |
| AT-DP-10 | Use personal key, local login, and fallback path | Cannot bypass IdP lock |
| AT-DP-11 | Hot cache and lagging replica at token consumer | Does not extend permissions past commitment |
| AT-DP-12 | Connector times out after target accepted command | Verifies or safely retries; does not assume timeout means no effect |
| AT-DP-13 | One target is unreachable | Keeps unverified status, alerts, and does not falsely report completion |
| AT-DP-14 | Orchestrator crashes between two targets | Recovers plan, preserves revoked steps, does not re-enable account |
| AT-DP-15 | Streams, long-lived connections, and jobs started before `t0` | Stopped or rescoped per checkpoints and deadlines |
| AT-DP-16 | Use live download link or delegation grant | Does not keep receiving data in revoked scope past commitment |
| AT-DP-17 | Password reset, recovery, or old MFA after deprovision | Does not reactivate membership or grant new access |
| AT-DP-18 | Departed user knows service account secret | Secret cannot keep creating out-of-scope access; owner change alone insufficient |
| AT-DP-19 | Data handover step fails after `ACCESS_CLOSED` | Access stays closed, only data obligation remains pending |
| AT-DP-20 | Sync attempts to recreate closed account | Blocked by desired state/tombstone and revision |
| AT-DP-21 | Valid re-onboarding of same person | Current permissions explicitly granted; prior-generation credentials stay invalid |
| AT-DP-22 | Backup restore containing old `ACTIVE` account | Reapplies current decisions before opening service |
| AT-DP-23 | Event arrives later than deadline | Reports breach from `t0`, never resets clock at receipt |
| AT-DP-24 | One target remains `UNKNOWN` while others succeed | Does not move overall workflow to `ACCESS_CLOSED` |
| AT-DP-25 | Mistake restoration while independent hold remains active | Lifts only authorized decision; no out-of-scope restoration |
| AT-DP-26 | Inspect logs, error queues, and evidence with synthetic credentials | Zero secret leakage in operational data |

The test suite needs both full-revocation and partial-membership-revocation cases. If every account gets globally locked, many denial cases will "pass" while scoping requirements remain broken.

Measure deadlines at the actual permission issuance or consumption points, not just the orchestrator's status table. For race conditions, control step ordering to prove the risk window is closed; for distributed systems, measure at relevant targets and cache layers.

No single test proves every permission is inventoried. Evidence must combine target catalogs, identity mappings, revocation configs, end-to-end tests, and actual permission reconciliation.

## 15. Maintaining requirements across the development lifecycle

During analysis, identify eligibility sources, permission scopes, and impact of residual access. During architecture, specify new-grant gates, consumer-side revocation mechanisms, and durable orchestration states.

When integrating a new application, its onboarding contract must include deprovisioning: account mapping, connector owner, issuable credentials, deadlines, failure behavior, and verification evidence. An application without a revocation path is a design gap that must be visible before granting broad access.

Changing token lifetimes, adding fallback logins, opening regions, adding caches, swapping HR sources, or adding service accounts can all break existing commitments. Such changes must reconnect to requirements and acceptance plans.

In operations, reconcile desired against actual state, resolve unverified targets, and monitor source lag. Periodically test emergency scenarios and backup restores to prevent old permissions from returning via rarely used paths.

Deprovisioning meets requirements when the scope is exact, access paths truly lose effect within deadlines, and outcomes have evidence. Retaining data, handing over responsibilities, or correcting a mistaken decision must remain managed without accidentally reviving revoked permissions.
