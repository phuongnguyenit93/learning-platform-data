# Automated Rotation Enabled

## 1. Purpose of the Checklist Item

In a Privileged Access Management (PAM) system, checking **"Automated rotation enabled"** means proving an end-to-end credential change cycle operates within the declared production scope. The system does not merely generate new passwords or enable a schedule: credentials must change on the target, be properly managed in the vault, be adopted by consumers, and old credentials must lose the ability to establish new access per policy.

This is an operational condition within the **Production Checklist** chapter. It ties together admin and service account inventories, least privilege, vaulting, credential rotation, session monitoring, and evidence retention. The goal is to shrink the window during which a leaked credential remains useful while preventing security controls from causing service outages.

A green scheduler status is insufficient to conclude readiness. Evidence must answer:

- Which credentials are in scope and who is accountable for each group?
- Which events trigger rotation, and when did the most recent actual rotation occur?
- Does the target accept the new credential on a fresh authentication attempt?
- How did consumers switch over to the new version?
- Can the old credential still open new access? If an overlap window exists, what are its bounds?
- When the workflow fails midway, does the system know the true state and who will resolve it?
- Is evidence stored without exposing secrets?

For example, changing a service account password on a database without updating application replicas is an incomplete rotation. Conversely, updating a secret in the vault without changing the password on the database can cause all new connections to fail.

## 2. Understanding Credentials and Rotation Scope

### 2.1. Different Credential Types Have Different Lifecycles

Do not apply a single "change password" mechanism to all authentication materials.

| Type | Lifecycle Action to Prove | Common Blind Spots |
|---|---|---|
| Admin account password | Change at target, store new version, verify auth, handle old version | Existing open sessions may persist after password change |
| Service account password | Change at target and coordinate consumers onto new version | Caches, connection pools, scheduled jobs, or quiet instances left un-updated |
| Multi-key API key | Create new key, cut over consumers, disable or delete old key | Old key retained indefinitely out of fear of breakage |
| SSH key | Issue new keypair, distribute new public key, cut over users/workloads, remove old public key access | Deleting a private key on one host fails to revoke access on targets |
| Short-lived credential | Issue fresh, cap TTL, renew when allowed, handle expiration and revocation per platform capability | Infinitely renewing unneeded access or assuming TTL expiry closes all sessions |
| Authentication certificate | Reissue, swap usage points, verify trust, and handle old certs | New cert installed while endpoints or clients still present the old one |

For short-lived credentials, express checklist compliance through evidence of issuance, renewal, expiration, and revocation; do not force non-existent operations like "changing a token's password."

Merely renaming a secret or changing a version label does not change the credential. Issuing a new credential while leaving the old one valid indefinitely also fails the risk-reduction goal.

### 2.2. Explicitly Declare Accepted Scope

The management unit should be a **credential bound to an identity on a target and its consumers**. One account can serve many apps; one app can depend on many credentials.

A rotation inventory should minimally include:

| Field | Meaning |
|---|---|
| Identity and target system | Which account rotates on which system |
| Credential type | Password, key, certificate, or short-lived credential |
| Business and technical owners | Who decides access need, who operates changes |
| Vault reference | Secret or object identifier, containing no secret value |
| Consumers | Apps, replicas, jobs, agents, admin tasks using it |
| Cutover mechanism | Fetch on connect, reload, controlled restart, or other tested method |
| Trigger conditions | Scheduled, post-use, post-incident, personnel change, or other events |
| Max age limit | How long a credential may remain unchanged under normal conditions |
| Overlap constraints | Whether two credentials may be valid concurrently, and for how long |
| Verification method | Evidence on target, consumers, and old credential |
| Recovery plan | Reconcile, roll forward to another version, isolate, or use emergency access |
| Exceptions | Rationale, compensating controls, risk acceptor, and expiration date |

Never report "100% rotated" when the denominator includes only vaulted accounts while un-onboarded accounts are left out of the report. State the denominator, exclusions, and discovery scope performed.

## 3. Completion Criteria

A credential group is marked passed only when all of these conditions hold simultaneously:

1. An approved rotation policy exists matching the identity type and sensitivity level.
2. Automated triggers exist with evidence that triggers reliably drive successful rotations.
3. Permissions of the rotation component suffice for the job and are scoped to need.
4. New credentials apply at the target and are stored and distributed to consumers in a tested sequence.
5. Every consumer group has evidence of using the new version; checks cover fresh connections and infrequent jobs.
6. Old credentials can no longer establish new access past allowed limits.
7. Status observability, alerts, bounded retries, and escalation recipients are active.
8. Critical failure scenarios have been tested and access recovery procedures exist.
9. Complete, traceable evidence exists without exposing secrets.
10. Remaining exceptions are disclosed; "automation unsupported" is never merged into "passed."

Durations used in this lesson—such as daily cadences, ten-minute overlap windows, or fifteen-minute recovery targets—are design examples only. Real values must derive from risk, target capability, app SLAs, and test outcomes; no fixed cadence fits every account.

If automation is turned on without completing an evidenced cycle, the proper state is **insufficient acceptance evidence**. If it ran fine yet one mandatory consumer has not cut over, status remains **incomplete**.

## 4. Designing Policy Before Enabling Schedules

### 4.1. Trigger Conditions

Scheduled rotation caps credential age during normal operations, yet does not replace event-driven triggers.

Common events to evaluate include:

- End of a privileged account checkout session.
- End of a third-party access session.
- Suspected credential exposure or unauthorized copying.
- Someone who knew the credential is no longer authorized.
- Completion of an emergency workflow using fallback credentials.
- Config changes or detected drift desynchronizing vault and target.

Not every event follows the same workflow. Upon suspected exposure, issuing new credentials, cutting over consumers, revoking old credentials, and handling active sessions must coordinate inside incident response. Never wait for the normal schedule.

### 4.2. Limits That Must Be Separated

Policy should define at least four bounds:

- **Maximum age:** allowed credential lifetime since the last successful rotation.
- **Post-trigger lag:** maximum duration from a mandatory event until rotation finishes.
- **Overlap duration:** cap on concurrent validity of two credentials where targets allow it.
- **Recovery time:** target to restore reachable access and controlled credential state after failure.

An hourly schedule does not prove credentials are always under one hour old. If jobs fail repeatedly, credential age keeps climbing. Measure the last *successful* change timestamp, not the last time the scheduler triggered a job.

Likewise, when a new secret appears in the vault is not rotation completion if consumers have not switched or old keys remain unrevoked.

### 4.3. Operational Constraints and Load Limits

Rotating thousands of accounts simultaneously can overload vaults, directories, target APIs, and monitoring systems. Bound concurrency, batch by target, and stagger schedules.

Deferrals to shed load must be bounded. When a credential nears max age, the system must alert and prioritize rather than deferring indefinitely.

Avoid having rotation jobs share one broad admin credential across all targets where separation by admin domain is possible. Compromising one component should not enable rotating credentials across the entire infrastructure.

## 5. End-to-End Rotation Lifecycle

Each technology has its own protocol, yet a common state model clarifies what actually happened.

~~~text
Eligible and scope verified
                |
                v
Acquire processing lock for one credential
                |
                v
Prepare new version and recovery plan
                |
                v
Apply change at target
                |
                v
Verify new credential at target
                |
                v
Cut consumers over to new version
                |
                v
Verify consumers and handle old credential
                |
                v
Close job, write evidence, release lock
~~~

Exact sequencing between vault and target depends on product, protocol, and target capabilities. Do not treat this diagram as an atomic transaction applicable verbatim everywhere.

### 5.1. Preventing Two Jobs from Changing One Credential Simultaneously

Before making changes, ensure only one valid job handles that credential. Locks, leases, version checks, or equivalent coordination can be used.

An expired lease does not guarantee the old process stopped. If a stale worker can still send commands after a new worker claims the lease, mechanisms are needed to reject commands from stale owners—such as fencing where supported or generation checks at execution points.

Acceptance tests the operational invariant: two actors never write conflicting credentials while both report success. Every product does not need to implement the exact same locking algorithm.

### 5.2. Preparing and Protecting the New Version

New credentials must be generated per target-compatible policy using the platform's secure generator. They must reside only in necessary locations for necessary durations.

Never place credential values in:

- Command lines captured in shell history or visible in process lists.
- Debug logs, traces, metric labels, or alert payloads.
- Tickets, screenshots, evidence docs, or emails.
- Temp config files lacking access controls and lifetimes.
- Diff reports comparing old and new versions.

Version identifiers such as vault-issued IDs allow reconciliation without exposing values. Do not assume hashing a password makes it safe to broadcast: for weak secrets, hashes aid offline guessing.

### 5.3. Target Change and Verification

The change action must verify the right account and target over a protected channel with proper target identity verification. An "API accepted request" response may mean only that the job was queued.

Once the target confirms the change, test a fresh authentication using the new credential or an equivalent proven confirmation mechanism for that target type. Re-reading the secret from the vault proves only that the vault returns data.

Test checks should limit impact. For example, authenticating a service account and running a harmless read query within scope suits better than writing business data just to test. Test permissions must never become an excuse to grant consumers extra admin rights.

### 5.4. Distributing to Consumers

Consumers need a reliable way to fetch new versions. Know clearly for every app:

- Does it read secrets at startup or before each new connection?
- Does it cache, and when do caches expire?
- Can it reload without restarting, or is a rolling restart needed?
- Do child processes or background jobs hold old versions?
- Do broken endpoints or fallback paths silently use static credentials?

If secrets mount via files or projections, a file update does not guarantee the process reloaded it. If secrets pass via environment variables at process boot, prove processes adopt new versions via the real deployment flow.

### 5.5. Closing Out the Old Version and Job

Where multiple credentials are supported, a job is unfinished if it creates and cuts over to a new key without handling the old key. Revocation timing must tie to consumer cutover and overlap bounds.

Where only one password is supported, a successful change usually blocks new logins with the old password, yet exact target behavior still needs checking. Caches, replicas, or alternate auth mechanisms can alter outcomes.

Changing a password does not terminate all authenticated sessions, revoke all issued tokens, or close all pooled connections. Make explicit decisions for those sessions, especially when rotation stems from suspected exposure.

## 6. Two Models to Distinguish

### 6.1. Targets Allowing Two Concurrent Credentials

An illustrative example is a service allowing an identity to hold two API keys.

~~~text
Initial:       K1 active
New issued:    K1 and K2 active
Cutover:       consumers use K2, monitor remaining K1 usage
Revocation:    K1 invalidated, K2 active
Acceptance:    new connections with K2 succeed; K1 denied
~~~

Overlap windows ease cutover yet extend the window where both credentials can be abused. Set explicit time bounds rather than waiting vaguely "until no errors occur."

Telemetry should distinguish credential IDs or versions to spot stragglers using the old version. If the target cannot differentiate them, use suitable substitute evidence, such as reload confirmations per consumer combined with fresh connection tests and monitored old-key revocation. Never claim direct observability when actually inferring.

### 6.2. Targets Allowing Only One Credential

This is harder because changing the target immediately invalidates what consumers currently hold.

Plan for:

- Protecting new candidates pre-change and recovering on connection drops.
- Update ordering across target, vault, and consumers per integration capability.
- Maximum allowed consumer refresh lag.
- Re-establishing fresh connections post-change.
- Rolling reloads or maintenance windows.
- Independent recovery paths if the account loses login access.

Never assume "change target" and "update vault" always succeed together. This is typically a distributed sequence that can stall halfway.

Once the new credential is confirmed active at the target, prioritize restoring consistency per tested plans. Automatically rolling back to an old, potentially exposed credential can reopen risk. "Rollback" must define which config, which credential, and why it remains acceptable; in many situations, rolling forward by issuing another fresh credential to reach a safe state is the better choice.

## 7. Proving Consumers Actually Use the New Version

An app remaining healthy post-rotation may just be reusing open pooled connections. When the pool opens fresh connections hours later, failures surface.

Evidence should cover both sides:

| Check | What It Proves | What It Cannot Prove Alone |
|---|---|---|
| Vault returns new version | Consumer can fetch new data via tested path | Target accepts that data |
| Consumer reports reload success | Reload ran and received expected version | All child processes or replicas use the new version |
| Fresh connection & minimal action succeed | One new flow works with the new credential | All other consumers have switched |
| Scheduled job runs post-rotation | Tested job path works | Other jobs or rare paths were tested |
| Old credential denied in controlled test | Tested auth path rejects old version | Old sessions were destroyed |
| No spike in login errors | No errors above threshold seen in window | Old credential is definitely invalid |

Pick test representatives by secret-consumption mechanism, not just app names. Two apps sharing a framework where one reads secrets at boot and the other reads dynamically need two different verification methods.

With multiple replicas, collect version confirmation or equivalent proof across in-scope replicas. Stopped replicas must be guaranteed to fetch current versions upon startup rather than reverting to pre-packaged secrets.

Month-end jobs must not be skipped just because post-rotation monitoring lasts a few minutes. Run safe representative test paths or verify runtime secret-fetching logic; document evidence bounds explicitly.

## 8. Error Handling and Uncertain States

### 8.1. Classify Errors Before Retrying

Not every error is safe to resolve by retrying.

| Scenario | Primary Risk | Handling Approach |
|---|---|---|
| Target untouched, error occurred pre-change | Credential still old, job can rerun | Bounded retry after checking preconditions |
| Request timeout after sending change command | Unknown if target changed | Move to uncertain state and reconcile; do not immediately send another candidate |
| Target changed, vault failed saving releasable version | Vault and target out of sync | Use designed recovery flow to identify active version and sync |
| Vault holds new version, target rejects it | Consumers may receive bad secret | Block release or halt cutover, check target state |
| Consumer did not reload | Failures may strike only on new connections | Identify lagging consumers, run approved reload/restart and verify |
| Old key revocation failed | Two keys remain active past deadline | Alert at right severity, restrict access, remediate revocation |
| Rotation account locked or lacks rights | Retries worsen errors or lockouts | Stop unhelpful retries, escalate to accountable owner |
| New credential check failed due to target outage | Misdiagnosing credential as bad | Separate availability errors from auth errors, check change state before proceeding |

Retries need backoff, attempt caps, and time caps. Upon hitting limits, transition the job to an owned intervention state. Never let endless retry loops hide an aging credential.

### 8.2. Reconciliation Differs from Normal Rotation

**Reconciliation** restores consistency between management records and true target state. It may require an account permitted to reset credentials without knowing the current password.

Reconciliation accounts typically hold strong privileges. Restrict targets, manage their credentials separately, audit every use, and restrict who invokes them. Do not place recovery credentials inside the very dependency chain that could be broken.

If trying candidates to pinpoint which version is active, cap attempts, account for lockout policies, and avoid bulk probing. Never turn state discovery into brute-forcing or locking out production accounts.

### 8.3. Do Not Conflate Error States with Safe States

These states carry distinct meanings:

~~~text
FAILED_BEFORE_CHANGE   No target change confirmed
STATE_UNKNOWN          May have changed; verify before next action
TARGET_UPDATED         Target changed, cycle has unfinished steps
CONSUMER_PENDING       Consumers remain un-cut-over
OLD_CREDENTIAL_ACTIVE  Old version remains valid past desired bounds
COMPLETED              All job closure criteria met
~~~

State names are illustrative examples, not mandatory product schemas. The key is that states tell operators what risk remains and what to do; a generic "FAILED" label is insufficient for recovery.

## 9. Observability and Alerting

### 9.1. Signals to Track

Useful signals include:

- Last successful rotation time for every in-scope credential.
- Current age and time remaining before policy caps.
- Latency from trigger to completion.
- Success rates by target type and integration mechanism.
- Count of jobs in unknown states or awaiting recovery.
- Count of consumers not yet on the new version.
- Count of old credentials valid past deadlines.
- Auth errors, lockouts, reconnects, and app SLA impacts post-rotation.
- Health of schedulers, queues, connectors, and alert channels.

Never put secrets or high-cardinality unbounded data in metric labels. Per-credential details belong in event stores with proper read access; aggregate metrics should keep only operationally necessary labels.

### 9.2. Alerts Must Drive Action

A good alert includes at least identity reference, target, run ID, current status, last change time, impact level, owner, and runbook. Alert payloads contain no credentials.

Test the alerting path too: emitting an event nobody receives, or whose recipient lacks access to the runbook, remains an operational failure.

A successful rotation following a string of failures does not erase the need to investigate the period the credential sat overdue. History must retain failures, backlog durations, and corrective actions.

## 10. Secret-Free Acceptance Evidence

An evidence record may use the following structure. All IDs and timestamps below are illustrative data.

~~~yaml
rotationEvidence:
  identityRef: svc-order-reader
  targetRef: db-order-prod
  policyRef: rotation-policy-service-account-v3
  runId: rot-example-0042
  trigger: SCHEDULED
  startedAt: "2026-01-15T02:00:00Z"
  completedAt: "2026-01-15T02:04:20Z"
  previousVersionRef: version-17
  currentVersionRef: version-18
  targetChange: CONFIRMED
  newAuthentication: PASS
  consumers:
    expected: 3
    verified: 3
    method: NEW_CONNECTION_AFTER_RELOAD
  oldCredential:
    newAuthentication: DENIED
    activeSessionsDisposition: DOCUMENTED_SEPARATELY
  recoveryTestRef: recovery-test-example-12
  result: COMPLETED
~~~

Such a record is useful only when results trace back to actual evidence: vault events, target change confirmations, consumer checks, and old-version handling. Never auto-fill **PASS** from scheduler success.

Where negative testing with old credentials is infeasible or inadvisable, document the alternative verification method and its limits; never mark **DENIED** without observing denial.

Read access to evidence also requires control. Though secret-free, records can still reveal privileged accounts, target names, and system dependency maps. Retention, integrity, and deletion rights must align with organizational policy.

Never store copies of old credentials solely for audit convenience. Audits need proof of process and results, not a historical secret store outside the vault.

## 11. Sample Acceptance Scenario

Assume account **svc-order-reader** holds only required data-read permissions. Three replicas of an application use this account. The target supports only one active password; the app supports secret reload and opening fresh connections without full service downtime.

### 11.1. Preparation

Operations confirms:

- Account and app owners agreed on policy and rollout windows.
- All three replicas are in the consumer list, with no overlooked cron jobs or scripts.
- Rotation component holds only needed permissions on the target.
- Candidate storage and recovery from partial updates have been tested.
- Test connections can run without writing business data.
- Alerts and recovery access paths work independently of the rotating account.

Before production rollout, the team rehearsed critical failures in an appropriate environment. Injecting failures in production runs only within approved bounds with clear blast limits.

### 11.2. Execution and Observation

The job locks the credential, prepares the new version, changes the password at the target, and verifies fresh auth. Once management state is consistent and ready for consumers, the system prompts replicas to reload.

Each replica must supply evidence of reloading the right version and opening a fresh connection post-reload. Checking open connection counts or HTTP health checks that don't touch the database is insufficient.

The team tests old password behavior via a controlled method while separately recording decisions on open sessions. During routine rotation, the organization may let some valid sessions finish naturally per policy; during suspected compromise, sessions may require active revocation or termination.

### 11.3. One Replica Lags

Suppose two replicas switched while the third has not reloaded. The job must show **CONSUMER_PENDING**, alert the owner, and remain incomplete.

Because the target holds only one password, never assume the third replica is safe just because it still serves via old connections. It can fail on its next reconnect. The team follows approved runbooks—e.g., drain the replica from load balancing, reload or reinitialize, verify fresh connections, then return it to the pool.

Only after the final consumer passes verification with no lingering conditions does the job close. Evidence retains the slow-cutover phase to inform reliability reviews.

## 12. Minimum Test Matrix

Tests must be chosen by risk and target capability. Not every failure needs live injection in production to prove the workflow.

| Scenario | Observable Outcome | Failure Indicators |
|---|---|---|
| Normal scheduled rotation | Trigger, target change, consumer cutover, and job closure with evidence | Seeing only schedule run or new secret |
| Emergency event rotation | Latency fits policy, old credentials and sessions handled per plan | Waiting for normal schedule or ignoring sessions |
| Target unreachable pre-change | Unverified version not released, bounded retries | Consumers get secret the target doesn't use |
| Lost response post-change command | Unknown state detected, safe reconciliation | Blindly sending another candidate |
| Vault or connector error mid-cycle | Recovery evidence exists, candidate unexposed | Unknown which version is active |
| Consumer fails to reload | Exact consumer identified, alerts and remediation exist | Job still reports complete |
| Duplicate job or orchestrator failover | No conflicting write cycles on same credential | Two workers write concurrently and vault drifts from target |
| Old credential revocation fails | Overdue overlap detected and assigned | Old version forgotten after issuing new |
| Rotation account lacks rights or locked | Unhelpful retries stop, alerts cite true cause | Retries worsen lockouts or broaden impact |
| Rare job or freshly booted replica | Fetches current version and authenticates cleanly | Uses stale packaged secret |
| Alert channel outage | System detects or fallback monitoring triggers | Silent ongoing failure with no owner |
| Access recovery | Restored via controlled path with audit trail | Using secrets scattered outside vault to rescue systems |

For negative tests with old credentials, avoid causing lockouts or probing unauthorized endpoints. Testing against one node in a distributed auth system does not represent all access paths; understand sync mechanics and pick verification accordingly.

## 13. Runbook for Rotation Failures

Runbooks should be concise, usable under pressure, and require no state guessing by responders.

### Step 1 — Identify Impact and Scope

Gather run ID, identity reference, target, and consumer list. Distinguish availability loss, credential mismatch, and suspected exposure. Never turn on secret-leaking debug logs for quick troubleshooting.

### Step 2 — Prevent Conflicting Changes

Halt or block competing jobs on the same credential via orchestration locks. Do not disable rotation across the entire module if only one target group is affected and can be isolated safely.

If pausing schedules, record scope, owner, deadline, and resume criteria. Credentials keep aging during pauses.

### Step 3 — Pinpoint Last Confirmed Step

Reconcile management events against target and consumer states. Separate "request sent," "target changed," "vault released," and "consumer adopted."

If unsure whether the target changed, run the tested reconciliation procedure. Do not fire repeated change commands hoping to land on a working state.

### Step 4 — Restore Consistency

Execute the target-appropriate path: finish storing and releasing the verified version, issue a fresh version, recover consumers, or use emergency access.

If using reconciliation or break-glass rights, log subject, reason, and actions. Credentials exposed to responders or used in emergency flows must be rotated per policy once stable.

### Step 5 — Re-Verify and Resume Orchestration

Verify fresh consumer connections, old credentials, and related sessions. Resume paused schedulers or queues, then confirm no stale jobs remain able to send late changes.

### Step 6 — Close Incident and Retain Evidence

Document root cause, overdue credential duration if any, impact, actions taken, and fixes needed before the next cycle. Close the rotation item only after completion criteria are re-proven.

## 14. Exceptions and Compensating Controls

Some targets lack automated integration support, enforce incompatible password rules, or require manual steps. These require transparent exception management.

Exceptions need at minimum scope, rationale, owner, expiration, risk acceptor, remediation plan, and compensating controls. Options include reducing permissions, restricting access paths, increasing monitoring, scheduling verified manual changes, or eliminating static credential needs.

Such controls reduce risk without turning an unautomated account into a passing one. Reports should separate fully passing counts, active exceptions, and failing counts.

Never automate credential changes on critical devices or apps without knowing consumers and having a recovery path. The right move is building operational capability and time-bound exceptions, not masking gaps with a scheduler job.

## 15. Production Handover Checklist

Use this table in handover sign-offs. The evidence column must reference existing records or test outcomes, never secrets.

| Group | Acceptance Question | Expected Evidence |
|---|---|---|
| Scope | Are in-scope credentials, targets, and consumers inventoried? | Inventory with owners, exclusions, and discovery scope |
| Policy | Are cadences, triggers, lag, and overlap bounds clear? | Policy per credential type and sensitivity |
| Permissions | Do rotation and reconciliation components hold scoped rights? | Permission configs and operational path tests |
| Automation | Has a real trigger produced at least one full successful cycle? | Run ID from trigger to final outcome |
| Target | Has the new credential authenticated on the exact target? | Change confirmation and fresh auth test |
| Consumers | Are consumer types and infrequent jobs covered? | Reload/version and new connection or equivalent proof |
| Old version | Are old credential validity and sessions handled separately? | Revocation/denial verification, session disposition |
| Orchestration | Are duplicate jobs, timeouts, and failovers handled safely? | Drill outcomes and recovery state |
| Alerting | Do errors, overdue states, and backlogs reach the right people? | Test event, receipt confirmation, and runbook |
| Recovery | Has recovering access and consistency been rehearsed? | Recovery record with timestamps and outcomes |
| Evidence | Are logs and reports complete without containing secrets? | Audited records, access controls, and retention bounds |
| Exceptions | Are unsupported items separated from passing status? | Exception list with expirations and owners |

## 16. Pre-Confirmation Self-Check

**Scheduler ran fine, yet the target password didn't change—does that pass?**

No. Evidence of the target change and fresh auth with the new version is required; job trigger results are just one step.

**Is an app returning HTTP 200 post-rotation enough?**

Not enough. The app might not be touching the target or may still use open pooled connections. Fresh connection flows and in-scope consumers must be verified.

**Does issuing a new key while leaving the old key active to avoid breakage count as complete?**

Only if overlap sits within permitted bounds and conditions, and the cycle tracks revocation. While the old version stays valid past deadline, the checklist item fails.

**Should you immediately rerun after a password-change command timeout?**

Do not rerun blindly. The target may have changed despite a lost response. Verify state or reconcile before sending another change.

**Does changing a password finish handling a credential leak?**

Not automatically. Tokens, sessions, connections, other permissions, usage trails, and related credentials must also be assessed per incident response.

**What separates "configured" from "automated rotation enabled"?**

"Configured" describes intent and setup. "Automated rotation enabled" in the production checklist demands operational proof: changing the right target, consumers adopting new versions, handling old versions, detecting errors, and recovering within agreed bounds.
