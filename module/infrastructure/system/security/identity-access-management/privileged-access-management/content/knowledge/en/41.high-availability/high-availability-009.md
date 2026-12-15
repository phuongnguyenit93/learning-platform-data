# Degraded Mode in High-Availability PAM Systems

## 1. What Is Degraded Mode?

Degraded mode is an intentional operating state of reduced capability: when certain components or dependent services fail, a Privileged Access Management (PAM) system continues only the operations that still satisfy defined safety conditions. Functional scope, session count, access duration, or served resources may be scaled down.

A PAM portal still returning a login page does not prove the system can authorize safely. Login may work while the approval service is disconnected, the vault lost quorum, or the session recording store is out of space. Conversely, the authorization service may stop while some running sessions remain fully controlled and recorded.

Therefore, degraded mode must be described by **concrete capabilities**, not merely a blanket "up" status for the whole system:

- Can the requester's identity still be verified?
- Can permissions and approval state still be evaluated for the right resource?
- Can credentials still be issued and revoked?
- Can mandatory evidence still be durably recorded?
- Can existing access sessions still be controlled?

In the PAM module, the goal of this mode is preserving necessary administrative operations while upholding least privilege, JIT/JEA bounds, credential protection, and traceability. The system must never turn an infrastructure outage into an excuse to expand privileges.

### Opening Example

An organization uses PAM to manage payment servers. When the central log-ingestion system goes down, gateways still have a durable local audit spool with free space and session-recording capability. Under approved policy, gateways may continue a bounded set of sessions for a short duration.

If the spool later nears full, the gateway throttles new admitted sessions. When it can no longer guarantee saving evidence for the next session, it rejects granting that session. The target system remaining healthy does not waive the audit requirement.

This is controlled degraded mode: deciding to continue or stop depends on which guarantees remain intact, alongside a defined budget and expiration.

## 2. Distinguishing Degraded Mode from Related Mechanisms

| Concept | Primary Role | Example in PAM |
|---|---|---|
| High availability | Reduce interruption when a component fails | Another gateway accepts new sessions when one gateway stops |
| Failover | Transfer role or traffic to a replacement component | Route requests to a valid serving vault node |
| Degraded mode | Narrow functionality according to surviving guarantees | Continue existing sessions with valid leases; pause new grants |
| Disaster recovery | Restore service after a major outage | Restore PAM service at a standby site |
| Break-glass | Provide emergency access path via separate procedure | Authorized responders use controlled emergency credentials |

Failover can occur without users noticing significant degradation. Degraded mode may still exist after failover if the new component cannot yet reach the identity service, audit store, or target systems.

Break-glass also does not mean "when PAM fails, allow direct logins." It must be a separately designed, approved, and monitored flow with clear identity, scope, lifetime, and accountability. If the emergency path depends completely on the failed component, the organization may be unable to use it when needed.

## 3. Starting with Dependency Maps and Safety Invariants

A PAM deployment typically has many dependencies: identity providers, MFA, policy evaluators, approval workflows, vault, lease mechanisms, session brokers, recording stores, time sources, and event receivers.

Do not ask only "which component is red?" Also ask: "which guarantee of each operation did this incident break?"

For instance, losing connectivity to an audit search index may only slow queries if raw evidence is still persisted safely. Losing the audit write path at the gateway directly affects admitting new sessions. Both cases involve audit, yet consequences differ.

### Invariants to Protect

A degraded mode design should explicitly specify conditions never to bypass arbitrarily:

1. **Accountable identity.** Privileged requests must tie to a subject verified by an accepted mechanism for that flow.
2. **Privileges never exceed approval.** User, resource, actions, and duration must stay within permitted bounds.
3. **Credentials remain valid per their management model.** Do not reissue expired, revoked, or uncertain-state credentials in situations where policy requires verification.
4. **Mandatory evidence has durable storage.** Not yet shipped centrally differs from not yet recorded.
5. **No two actors perform conflicting write operations.** Issuance, rotation, and secret updates must obey system coordination mechanisms.
6. **Degraded mode self-expires.** Every exception has an expiration, stop condition, and accountable owner.
7. **Clear exit and recovery path.** The system knows what to do with sessions, credentials, and evidence generated during the outage.

Invariants must fit the real design. For example, whether temporarily failing to query a revocation source is acceptable depends on access type, credential lifetime, and organizational policy. This is a pre-defined decision, not an ad-hoc choice by a gateway during a fault.

## 4. Separating Decisions by Operation Type

A global "allow on error" toggle is too coarse for PAM. Assess at least these operation types separately:

- Fresh authentication and re-authentication.
- Granting new sessions.
- Continuing running sessions.
- Extending sessions or leases.
- Issuing credentials to humans or workloads.
- Creating, modifying, or approving grants.
- Rotating credentials.
- Revoking access and terminating sessions.
- Storing, forwarding, and querying evidence.

A validly issued session may continue within its original lease while opening new sessions is denied. However, **continuing a session does not include automatic renewal.** If renewal requires a fresh decision from a disconnected service, the gateway must not assume the old approval covers extra time.

Similarly, permitting reads of a previously issued secret does not permit creating new administrative accounts or altering who receives the secret.

### Illustrative Decision Matrix

The table below is a reference design, not default behavior of every PAM product.

| Condition | New Sessions | Existing Sessions | Credential Management Ops |
|---|---|---|---|
| Only log search lost; raw audit still writes well | May continue per policy | Continue if conditions remain met | Evaluate per other dependencies |
| Central audit receiver lost; local spool safe | May grant bounded within approved budget | Monitor capacity and duration | Execute only with durable audit and valid coordination |
| Unable to write mandatory audit anywhere acceptable | Deny | Apply resource class's session-stop rule | Deny operations requiring that evidence |
| Approval service lost | Consider only pre-issued, unexpired, exact-matching grants | Do not extend old grants | Pause changes needing new approval |
| Vault lacks safe serving conditions | Deny if fresh credentials needed | Do not assume old sessions closed | Never force writes or rotations from unauthoritative side |
| Unable to determine policy validity of privileges | Deny new grants | Evaluate recheck requirements and termination | Never use untrusted data to expand privileges |

Crucially, every cell in the matrix needs an owner, measurable conditions, and enforcement mechanisms. "Continue if needed" is not a testable policy.

## 5. Fail-Closed and Conditional Bounded Access

Fail-closed means denying an operation when the system cannot prove mandatory conditions permitting it. This does not necessarily mean shutting down every component or severing all sessions the moment any dependency fails.

Examples:

- Cannot verify permission to receive new credentials: deny credential issuance.
- Cannot load reporting UI while audit writes work: operations not needing that UI may continue.
- Cannot persist mandatory session recordings: admit no more sessions requiring recordings.
- Disconnected from policy source: consider local policy only if that mechanism is designed, authenticated, time-bounded, and accepted by the organization.

Distinguish **continuing an already-granted privilege within approved limits** from **self-approving a new privilege because the central system is unreachable.**

In certain environments with special operational requirements, organizations may define exceptions for specific scenarios. Those exceptions still require an accountable owner, activation triggers, resource scope, action limits, expiration, and substitute evidence. Never turn exceptions into permanent access paths.

## 6. Failure Types and Appropriate Degradation

### 6.1. Loss of IdP or MFA

When the identity provider or MFA is disconnected, the PAM portal should not silently skip verification steps mandatory for fresh access.

Some systems may support local verification or independently verifiable auth evidence. If used, explicitly define:

- What that mechanism verifies and what it cannot verify.
- Auth timestamp, expiration, and acceptable assurance level.
- Ability to detect locked accounts or revoked privileges.
- Whether evidence is bound to the exact person, device, service, and request.
- Controls against replay, theft, or out-of-context usage.

An unexpired token does not automatically prove the subject retains all original permissions. Identity authentication and authorization for an action are separate conditions requiring separate evaluation.

For running sessions, define when policy requires re-authentication. If a mandatory re-auth cannot execute, the system must enforce designed expiration or termination rules.

### 6.2. Loss of Policy or Approval Service

If the policy service is unreachable, never convert "unknown" into "allow."

A locally cached, authenticated policy bundle may support a finite set of decisions if the design permits. However, a policy bundle and a grant are two different things: policy defines evaluation rules, while a grant specifies which privilege was issued to a specific subject.

A grant used in degraded mode should carry at minimum:

- Grant ID and recipient subject.
- Exact resource or resource set.
- Permitted actions; for JEA, a restricted command set or management endpoints.
- Start time, expiration, and usage conditions.
- Approval reference and policy version.
- Required constraints such as device, session, use count, or issuer.

If a grant is single-use yet multiple gateways cannot sync consumed state, letting each gateway accept it independently risks repeated use. Appropriate anti-replay mechanisms or refusing that flow during network partitions are required.

### 6.3. Loss of Quorum or Network Partition at Vault

Not every vault shares the same architecture, yet the general rule is never letting a component claim write authority when it no longer meets system coordination rules.

During a network partition, two sides may observe different states. If both sides rotate credentials for an account, target systems and stored copies diverge. A freshly issued password may already be overwritten by the other side.

Handling must follow the deployed architecture:

- Preserve valid writer roles and stop components lacking coordination authority from writing.
- Never lower required node counts or disable safeguards to "regain availability."
- Never treat a readable replica as eligible to issue credentials for every access type.
- When credential state is indeterminate, flag it un-issuable and route to reconciliation.
- Halt rotation jobs on sides lacking authority to execute them.

High availability tolerates planned fault models; it creates no right to bypass secret-store consistency conditions.

### 6.4. Loss of Audit or Session Recording

Separate at least three stages: generating evidence at the enforcement point, durable persistence, and forwarding evidence centrally.

If only forwarding connectivity drops, a local spool can sustain operations. The spool must have pre-designed traits: access control, integrity protection, appropriate encryption, capacity quotas, error checking, and replay mechanisms.

Without acceptable durable storage, pushing events only into RAM does not provide equivalent assurance. Processes or hosts can lose data upon restart.

Event logs and session content recordings also differ. An "SSH opened" audit event does not substitute for video or command streams when policy mandates session recording. Decisions must check the exact mandatory evidence type.

### 6.5. Loss of Target Connectivity During Credential Rotation

A credential rotation may drop after the target changed the password yet before PAM received confirmation. A timeout does not prove the target made no change.

In this case, do not retry writes continuously or revert to old secrets without determining state. Instead:

1. Flag the credential as having an uncertain outcome.
2. Prevent further issuance of that credential on the assumption its state is known.
3. Use a supported reconciliation mechanism to verify state at the target.
4. Log attempts and outcomes without placing secret values into logs.
5. Return the credential to service only after identifying the active version and completing secure storage.

This is a key reason to include credential state management in degraded mode design, rather than monitoring network connectivity alone.

## 7. Designing Degraded Mode Budgets

Degraded mode needs resource and time bounds. A system may still work technically while exceeding acceptable risk.

Values below illustrate the lesson only, not universal recommended thresholds:

| Budget | Illustrative Value | Meaning |
|---|---|---|
| Degraded mode duration | 20 minutes | Upon expiration, re-evaluate via approved flow; no auto-renewal |
| New sessions in degraded mode | Max 10 sessions across managed scope | Shed load and cap newly generated access |
| Local grant | No more than 5 minutes and never past original grant limit | Bound exposure window of potentially stale info |
| Audit spool | Dedicated 4 GiB | Isolate space from normal storage demands |
| Session-admission throttle threshold | 70% spool capacity | Leave time to react before saturation |
| Stop new sessions threshold | 85% spool capacity | Reserve remainder for running sessions and close events |
| Permitted resources | Explicit approved list | Never use a blanket pattern like "all internal servers" |

If a session cap is cluster-wide, per-gateway local counters do not enforce that global cap. When the central coordinator disconnects, pre-allocate quotas or deny operations whose budget cannot be controlled. Document explicitly which limits apply per node, per zone, and system-wide.

Spool capacity must also be evaluated by data generation rate, not just usage percentage. Under roughly steady rates, estimate:

~~~text
remaining recording time ≈ usable free space / evidence generation rate
~~~

With 600 MiB remaining and evidence generated at 20 MiB per minute, theoretical time is roughly 30 minutes. Practically, subtract margin for bursts, metadata, close events, and measurement error. When recording throughput spikes, percentage thresholds alone may be insufficient for decisions.

Time bounds must not rely solely on clocks that can jump backward. Designs often need absolute time for token limits and monotonic elapsed time to bound an already-started mode. When time confidence drops, narrow or halt decisions relying on validity deadlines.

## 8. Illustrative Policy and Evaluation Order

The configuration below expresses intent for a hypothetical system; it is not configuration syntax of any concrete PAM product.

~~~yaml
degradedMode:
  enabled: true
  cause: AUDIT_FORWARDER_UNREACHABLE
  maxDurationSeconds: 1200
  entryRequires:
    - LOCAL_AUDIT_DURABLE
    - POLICY_BUNDLE_VALID
    - TIME_CONFIDENCE_ACCEPTABLE
    - NO_SUSPECTED_GATEWAY_COMPROMISE
  newSessions:
    allowedResourceIds:
      - payment-db-maintenance
    allowedActionSets:
      - diagnostics-readonly
    requirePreissuedGrant: true
    allowGrantRenewal: false
    maxNewSessionsPerGateway: 2
  existingSessions:
    allowWithinOriginalLease: true
    allowPrivilegeExpansion: false
  credentialChanges:
    requireAuthoritativeWriter: true
    allowUncertainCredential: false
  audit:
    durableSpoolRequired: true
    mandatoryRecordingRequired: true
    stopNewSessionsAtPercent: 85
  recovery:
    requireReconciliation: true
    requireControlledExit: true
~~~

Limits in this config are per gateway, so cluster-wide new session totals also depend on participating gateway count. If a true cluster-wide cap is required, add corresponding budget mechanisms.

An evaluation order for new session requests can be described as:

~~~text
evaluateNewSession(request, health, grant, mode):
    if normalPolicyCanBeEvaluatedSafely(health):
        return evaluateNormalPolicy(request)

    if mode.isInactive or mode.isExpired:
        return DENY("DEGRADED_MODE_NOT_AVAILABLE")

    if not health.timeConfidenceAcceptable:
        return DENY("TIME_NOT_TRUSTED")

    if not health.policyBundleAuthenticAndWithinValidity:
        return DENY("POLICY_NOT_USABLE")

    if not health.requiredEvidenceCanBeStoredDurably:
        return DENY("EVIDENCE_NOT_DURABLE")

    if health.suspectedCompromise:
        return DENY("SECURITY_INCIDENT")

    if not grant.validForExactRequest(request):
        return DENY("GRANT_NOT_VALID_FOR_REQUEST")

    if not mode.permits(request.resource, request.actionSet):
        return DENY("OUTSIDE_DEGRADED_SCOPE")

    if not reserveCapacityAndRecordDecisionAtomically(request):
        return DENY("CAPACITY_OR_AUDIT_RESERVATION_FAILED")

    return ALLOW_UNTIL(earliestOf(
        grant.expiresAt,
        mode.expiresAt,
        request.originalMaximumSessionEnd
    ))
~~~

This pseudocode explains decision ordering, not a complete access-control engine. Signature checking, anti-replay, budget coordination, decision persistence, and deadline enforcement must be handled by trusted system components.

In particular, "check space remaining" and "increment counter" as two separate steps can be bypassed by concurrent requests. Admission must reserve budget before issuing access and handle mid-step failures cleanly. If that coordination component fails, the allow branch must not default to succeeding.

## 9. Controlling Sessions and Credentials During Degradation

### 9.1. Running Sessions

Each session type needs explicit rules for lease expiration, lost re-auth, lost recording, lost control channel, and risk changes.

For proxied sessions, closing the proxy connection stops the user from sending further commands over that path. However, commands already launched on the target machine may keep running, and detached processes may survive. Never report "all target privileges terminated" purely from closing a socket.

If the user received a credential for direct connection, PAM may no longer sit inline to sever the session. Expiring a lease inside PAM also does not guarantee the target invalidates that credential automatically. Design must specify target revocation capability, real credential lifetime, and compensating actions on recovery.

### 9.2. Locally Cached Credentials

Credential caches reduce reliance on central connectivity yet add another secret storage point. Specify:

- Which credentials are cached, for which resources, and for how long.
- Encryption, access controls, and erasure once usage conditions expire.
- Mechanisms preventing accidental issuance of rotated or revoked credentials.
- Ability to detect credentials in an uncertain state.
- Evidence per issuance without writing secret values to logs.

Disk encryption alone does not resolve stale data or revoked privilege risks. A well-encrypted cache can still serve wrong data without explicit validity conditions.

### 9.3. Workloads and Service Accounts

Workloads typically request credentials automatically and continuously. When secret issuance degrades, synchronized retries can amplify load and prolong outages.

Specify retry limits, exponential backoff with jitter, concurrency caps, and classifiable error responses. Workloads must never fall back to a shared long-lived credential simply because a short-lived one failed to fetch.

If a workload may continue using an already-obtained credential, usage duration must not exceed actual validity and policy. Never confuse an app staying connected with proof its access remains valid.

## 10. Audit in Degraded Mode

Audit must suffice to answer: who received what access, based on what info, which component decided, why the system was degraded, and what enforcement occurred.

An illustrative event:

~~~json
{
  "eventId": "evt-gw02-000184",
  "incidentId": "pam-incident-042",
  "gatewayId": "gw02",
  "eventType": "DEGRADED_SESSION_DECISION",
  "subjectId": "operator-17",
  "resourceId": "payment-db-maintenance",
  "actionSet": "diagnostics-readonly",
  "grantId": "grant-782",
  "policyVersion": "policy-118",
  "modeReason": "AUDIT_FORWARDER_UNREACHABLE",
  "decision": "ALLOW_LIMITED",
  "evidenceStorage": "LOCAL_DURABLE_SPOOL",
  "observedAt": "2026-01-15T08:10:00Z",
  "sessionNotAfter": "2026-01-15T08:14:00Z"
}
~~~

Never include passwords, private keys, bearer tokens, recovery codes, or full credential payloads in events.

When forwarding resumes, use stable event IDs so receivers deduplicate retransmissions without triggering unwanted duplicate actions. Preserve source sequence info; timestamps alone may be insufficient when nodes experience clock skew or resynchronize.

Senders should free local data only per designed durable-persistence acknowledgments. A successful TCP connection or intermediate API accepting a request does not necessarily prove evidence is durably stored in a recoverable location.

If an evidence segment is lost, record the gap and assess impact. Never fabricate dummy events to make logs appear continuous.

## 11. Managing the Degraded Mode Lifecycle

A state model keeps components from entering and exiting degraded mode unpredictably.

~~~text
NORMAL
  → DEGRADED
  → RECOVERING
  → NORMAL

DEGRADED or RECOVERING
  → RESTRICTED
  when a mandatory guarantee is lost or budget is exceeded

RESTRICTED
  → RECOVERING
  after conditions recover sufficiently and a valid decision occurs
~~~

- **NORMAL:** required capabilities satisfy normal operating conditions.
- **DEGRADED:** a subset of capabilities is bounded; reason, scope, and expiration are published.
- **RESTRICTED:** privileged activities failing conditions are denied; monitoring and permitted control actions may continue.
- **RECOVERING:** dependencies returned, yet the system is reconciling evidence, privileges, sessions, and credentials.

A single passing health check is insufficient to jump straight back to NORMAL. Require appropriate stabilization duration, checks from actual execution points, and functional confirmations. For instance, the vault answering a health endpoint does not prove gateways hold permission to execute required operations on the right resources.

To dampen flapping on unstable networks, designs can use observation windows and distinct entry/exit thresholds. However, anti-flap logic must never prolong access grants after a mandatory guarantee is lost.

## 12. Operational Runbook

### Step 1: Confirm Impact

Record the incident, blast radius, and detection source. Identify whether failure sits in identity, policy, credential, session, or evidence planes. Check from gateways and execution components, not solely overview screens.

Also separate availability incidents from compromise indicators. If a gateway, vault, or policy source is suspected compromised, operating modes trusting that component are no longer appropriate.

### Step 2: Select Approved Degraded Policy

Match the cause against surviving conditions. Explicitly state what continues, what is denied, which resources are in scope, and mandatory stop times.

If no policy fits, never invent a broad exception mid-incident. Route urgent needs through the appropriate authorized emergency workflow.

### Step 3: Activate and Communicate

Attach the state to an incident ID, accountable owner, and deadline. Clearly inform operations: which actions remain usable, which errors are intentional, and where emergency paths reside.

A notice saying "PAM partially recovered" is insufficient if operators do not know which resources new sessions are restricted to.

### Step 4: Track Budgets and Stop Conditions

Monitor remaining time, evidence space, active session counts, uncertain credentials, and denied requests.

Upon hitting a stop condition, the system must enforce the defined rule—not merely fire another alert while continuing to grant access. If a new exception is needed, require a new decision through an authorized channel.

### Step 5: Recover and Reconcile

Confirm dependencies truly recovered; move to RECOVERING. Replay evidence, reconcile local decisions, and check credential states. Reopen functions per each capability's readiness criteria.

### Step 6: Exit Degraded Mode

Verify no expired exceptions remain in use, no stale grant requests hang, and sessions slated for revocation are handled. Archive state-transition evidence, evaluate gaps, and update runbooks post-incident.

## 13. Practice Scenario: Lost Audit Forwarding Path

Suppose a PAM cluster serves database operations. Policy mandates event audits and session recordings; gateways have acceptable local storage for both evidence types.

At minute 0, the link to the central repository drops. Gateways still verify identities, evaluate grants, and persist durably. The system enters DEGRADED scoped to read-only diagnostics on a specific resource group.

At minute 4, an engineer requests a diagnostic session using a valid grant. The gateway verifies subject, resource, action set, and expiration; reserves budget capacity; logs the decision; and then opens the session.

At minute 7, another engineer requests a session to modify configuration. Even though that person normally holds admin rights, the request is denied because degraded mode allows only the diagnostic action set.

At minute 11, recording generation rates spike. Current disk usage has not crossed the hard stop percent yet, but projected remaining recording time falls below reserve margin for running sessions. The gateway stops accepting new sessions and applies policy to active sessions.

At minute 14, connectivity returns. The system transitions to RECOVERING, replays data by event ID, and verifies storage persistence. Forwarding is prioritized and rate-limited so recovering services are not overwhelmed.

At minute 18, the system confirms evidence reconciled, budgets restored, zero uncertain credentials, and functional tests passing. The accountable owner approves exiting degraded mode.

In this example, session continuity did not come from waiving audit requirements. It came from an accepted redundant evidence-persistence path with sufficient capacity.

## 14. Recovery Is More Than Turning Health Checks Green

After a degraded interval, central systems may lack full visibility into what happened at gateways. Recovery must address these data groups.

### Evidence

Reconcile event counts, per-source sequence ranges, session recordings, and storage acknowledgments. Classify duplicates, pending backlogs, and unrecoverable gaps.

### Privileges and Sessions

Inspect which grants were consumed, which privileges were revoked during disconnection, and which sessions remain alive. Enforce revocation decisions per target capabilities; document any unverifiable cases.

### Credentials

Reconcile every rotation with an uncertain outcome. For emergency credentials used during the outage, execute post-incident rotation, invalidation, or revocation procedures and verify on target systems.

Never assume restoring an old vault copy aligns credentials with hosts whose passwords changed during the incident. Data restoration and determining active target credentials are related yet distinct tasks.

### Job Queues

Never blindly replay all queued administrative requests. Requests may have expired, been canceled, or already executed on targets even though PAM missed responses. Verify current validity and deduplication before re-executing.

### Post-Recovery Load

Simultaneous reconnections, credential fetches, and log shipping can overload newly recovered services. Reopen capabilities in batches, rate-limit, and watch latency, errors, and queue depth.

## 15. Testing Degraded Mode Designs

Testing must occur in authorized environments and scopes with clear rollback plans. Each case needs measurable expected outcomes.

| Test Case | Evidence to Observe |
|---|---|
| Cut connectivity to IdP | New auth requests do not silently skip MFA; running sessions obey limits and re-auth rules |
| Loss of approval service | No assumed new approvals; existing grants work only within exact scope and lifetime |
| Network partition among nodes | Non-writer side does not issue or rotate credentials violating coordination |
| Loss of central audit store | Evidence still persists durably locally within quotas |
| Fill local spool near capacity | System throttles or stops admitting sessions at exact threshold; designed margin remains |
| Restart gateway with unsent data | Needed evidence and state recover per design; time limits do not auto-reset |
| Skew or lose time confidence | Grants, leases, or degraded mode do not extend past bounds |
| Timeout mid-credential-rotation | Credential enters reconciliation state; never issued based on guesswork |
| Replay a request or grant | Anti-replay and use-count limits remain enforced per design |
| Flapping connectivity recovery | Full functions do not reopen after a single fleeting success |
| Concurrent grants across gateways | Quotas enforced accurately per node or cluster-wide as committed |
| Terminate proxy session | Verified what severed vs what may still survive on target machine |

A test proving only "users can still log in" is insufficient. Test allow branches, deny branches, expiration behavior, and recovery data.

## 16. Common Design Mistakes

**Using shared admin accounts when PAM fails.** This weakens accountability and can leave credentials outliving the incident. If emergency access is needed, route through a purpose-built flow.

**Treating caches as perpetual sources of authority.** Data once true is not always true. Caches must carry validity bounds, scope, provenance, and handling when revocations cannot be checked.

**Auto-renewing degraded mode every time a process restarts.** This can turn a brief exception into a permanent state. Start timestamps and hard end limits must persist and verify per design.

**Monitoring only CPU and health endpoints.** PAM must measure authorization evaluation, credential issuance/revocation, session control, and evidence persistence.

**Stopping new sessions only when disk hits full.** By then the system may lack space to write close events or recordings of running sessions. Enforce caps and reserves well before saturation.

**Auto-retrying privileged operations after timeout.** The operation may have completed on target. Re-running can repeat mutations or skew credential state.

**Returning to NORMAL before reconciliation.** This masks consumed grants, uncertain credentials, or pending evidence; it can widen load while the system is unready.

## 17. Knowledge Self-Check

1. The audit search store is unreachable while gateways still persist evidence durably. Why does this differ from gateways being unable to write audits?
2. A session has 3 minutes left on its lease when the policy service disconnects. Why does "permitted to continue until original expiration" not mean "extended by another 3 minutes"?
3. A single-use grant reaches two gateways separated by a network partition. Which risk must design resolve before permitting grant usage?
4. Why is closing a proxy connection insufficient to assert all privileged tasks on the target system stopped?
5. When credential rotation times out after the target change command, why can you not conclude the old secret remains valid?
6. Which reconciliations must finish before exiting RECOVERING?

Answer hint: focus on surviving guarantees, granted privilege scopes, coordination capabilities, and execution evidence. A degraded mode has quality when it states clearly what the system still proves, enforces corresponding bounds, and brings all generated state back under governance upon recovery.
