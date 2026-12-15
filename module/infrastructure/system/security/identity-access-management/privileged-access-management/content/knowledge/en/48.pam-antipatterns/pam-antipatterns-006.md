# Not recording sessions

## 1. When access control stops at login time

An engineer is approved to access a production server to handle an incident. They authenticate with MFA, receive temporary privileges, and connect through the PAM gateway. Twenty minutes later, a critical configuration is altered, yet no one can determine which action caused the change.

PAM logs only indicate who received access, which target account was used, and when the connection opened. There is no session recording, target operation logs lack detail, and the admin account is used by multiple people across different sessions. The operations team has evidence that access was permitted, but lacks evidence of what happened afterward.

That is the **not recording sessions** anti-pattern in Privileged Access Management: allowing privileged activity to proceed without logging, reconciliation, and evidence protection commensurate with risk.

"Session" in this lesson refers primarily to interactive human sessions, such as SSH terminals, remote administrative desktops, or application admin consoles. For APIs and service tasks, evidence typically takes the form of audit events, workload identities, and execution trails rather than screen video. Do not force every access type into the same recording format.

After this lesson, learners should be able to:

- Distinguish authorization logs, login logs, session recordings, and target-system audit events.
- Recognize access paths falling outside recording mechanisms.
- Design an evidence chain linking actor, granted privilege, session, and action outcomes.
- Clearly specify behavior when a recorder or storage repository fails.
- Verify recordings can be searched, read, protected, and used in investigations.

## 2. Where does the anti-pattern reside?

### 2.1. No recording despite high-risk sessions

The most obvious case is routine issuance of production admin privileges while the system stores only login events. When investigating a firewall rule change, authentication config update, or data modification, the admin team has only a list of people who connected.

A successful login does not prove that person performed a specific change. Conversely, missing evidence does not clear that person. This gap weakens accountability and incident recovery.

### 2.2. Recorder enabled without usable recordings

A configuration labeled "recording enabled" is insufficient. The anti-pattern persists if:

- The recorder does not operate on the right protocol or connection path.
- Only part of a session is recorded, yet the session is reported complete.
- Files are created but missing the tail end, undecryptable, or unplayable.
- Recordings cannot be linked to individual identities and target accounts.
- Recordings are deleted early, decryption keys are lost, or recordings cannot be queried by session ID.
- Monitored users can delete or alter their own evidence.
- Direct access paths to targets remain in use without corresponding controls.

Here, the issue is not just producing a file. The system must sustain a trustworthy evidence chain from session open through session close and expiration of retention.

### 2.3. Exceptions become the default

A legacy system not yet supporting session recording may require a temporary compensating approach. An exception becomes an anti-pattern when it lacks an owner, an expiration date, and periodic re-evaluation.

For example, "vendor needs an urgent fix" gets reused repeatedly to allow direct access via a shared admin account. Months later, all maintenance sessions follow the exception path while the tracking sheet still reports the system as covered by PAM.

Exceptions must be described by actual scope: which asset, who accesses, doing what, for how long, what evidence remains available, and who accepts residual risk.

## 3. Types of evidence that do not fully substitute for one another

| Evidence source | What question does it answer well? | Limitations to remember |
|---|---|---|
| Privilege request and approval logs | Who requested rights, who approved, purpose, and time window? | Does not fully describe behavior after access is granted |
| Authentication and connection logs | Which identity authenticated, connected where, and when? | Insufficient to reveal business changes or specific commands |
| Terminal or desktop recordings | What interactions did the recorder observe inside the session? | Does not automatically cover other channels, background tasks, or final target state |
| Command or process logs | Which commands or processes did the log source record? | Depends on collection point; may miss in-app actions, input payloads, or out-of-scope tasks |
| Target system audit logs | Which resources were accessed or changed per target auditing? | Reflects only events configured and supported for logging |
| Config, data, and deployment diffs | How do before and after states differ? | Must correlate with identities and timelines to pinpoint cause |

A desktop recording might show an admin clicking Save, without proving the server successfully applied the config. Target audit events or post-change state must be checked.

Similarly, a terminal transcript records displayed output without independent structured execution events. Not every line of text in a transcript should be called an "executed command." When confirming target behavior, cross-reference appropriate sources.

Personal shell history is also not a complete audit mechanism. It typically lacks contextual metadata and is not an independent source managed separately for audit purposes.

The right approach combines evidence sources playing distinct roles, then correlates them using session IDs, identities, assets, timestamps, and change IDs.

## 4. Why skipping session recording causes severe consequences

### 4.1. Inability to tie real individuals to actions

PAM may broker target accounts like `admin-app` or `root` instead of personal accounts. When doing so, the link between the authenticated personal identity and the privileged account used in each session must be maintained.

If two people use the same target account in adjacent sessions, logs showing only the target account name may fail to tell them apart. Guessing the actor from temporal proximity is particularly error-prone under concurrent connections.

Session recordings need stable identifiers and clear linking metadata. Where possible, target systems should log trusted identity or correlation IDs rather than forcing investigators to rely on timestamp guesswork.

### 4.2. Prolonging investigation and recovery

When a service goes down, responders need to know what changed in order to choose a recovery path. Knowing only "someone logged in" forces checking multiple hypotheses and risks restoring the wrong component.

Good evidence narrows the incident window, compares operations against change plans, and locates the state needing restoration. Recordings do not replace backups, yet they help explain how a system transitioned from normal to broken.

### 4.3. Weakening verification of temporary privilege effectiveness

JIT limits how long privileges exist. JEA or similar controls limit task scope. However, a privilege granted within valid time limits can still be misused during that window.

Without behavioral evidence, organizations struggle to confirm users stayed within approved scope or privileged tasks finished as intended. Thus, constraining rights and recording behavior answer different questions.

### 4.4. Obscuring both malicious actions and operational errors

Recording gaps are not solely about malicious intent. An engineer can run the right command on the wrong server or omit a step in a runbook. Recordings help reconstruct context to fix processes and training.

Recordings should not be used to blame individuals before reconciling against change plans, system states, and independent sources. Evidence aids investigation; interpretation must remain grounded.

## 5. Designing an evidence chain for an administrative session

### 5.1. Linking stages of a session

An evidence chain can be modeled as follows:

```text
Personal identity
    -> privilege request and approval
    -> temporary grant on specific asset
    -> PAM session with session_id
    -> recorded interactions
    -> target audit events and state changes
    -> session close, completeness check
    -> controlled storage, retrieval, and expiration
```

This is a logical relationship, not a mandate that every system split each stage into separate microservices.

Linking metadata should suffice to answer:

- Who authenticated and through which mechanism?
- Which privileges were granted, for what purpose, and by whom?
- Which privileged account was used on which asset?
- What is the session ID, and when did it start and end?
- Which evidence sources attach to the session?
- Is the recording complete, partial, or missing?
- Who viewed, exported, preserved, or deleted the recording?

Never embed passwords, private keys, session tokens, or credentials into metadata just to "be thorough."

### 5.2. Distinguish session lifecycle from recording lifecycle

An ended session does not mean the recording has reached the archive. Conversely, having a file in storage does not mean the entire session's activity was captured.

Track at least three independent dimensions:

| State dimension | Example descriptive values | Meaning |
|---|---|---|
| Access session | active, closed normally, disconnected | Indicates connection lifecycle |
| Capture completeness | complete within checked scope, gaps present, not captured, undetermined | Indicates whether recorder captured expected data |
| Transfer and storage | buffering, transferring, received, failed, unverified | Indicates where data resides and how far it was verified |

A temporary network drop between recorder and repository may only delay transfer if buffering continues working properly. It should not automatically be labeled content loss.

Conversely, if the recorder stops capturing mid-session, successfully uploading the partial file does not make the recording complete. "Stored" status must carry completeness context.

### 5.3. Metadata example with dummy data

```yaml
# Example data design; not configuration for a specific PAM product.
sessionId: lab-session-006
requestId: lab-change-042
humanPrincipal: lab-operator-a
targetAsset: lab-server-a
targetAccount: lab-admin
accessType: interactive-terminal
startedAt: "2026-01-15T09:00:00Z"
endedAt: "2026-01-15T09:12:00Z"
sessionState: ended
recording:
  captureState: complete
  deliveryState: verified
  objectId: lab-recording-006
  coverageProfile: terminal-visible-stream-v1
evidence:
  targetAuditCorrelationId: lab-audit-006
  integrityManifestId: lab-manifest-006
exceptionId: null
```

In this example, `complete` should only be assigned after satisfying capture-profile checks. It does not claim the recorder observed every possible activity on the server.

`coverageProfile` describes the verified scope, such as interactive terminal streams passing through the PAM gateway. If file-transfer channels or background jobs exist, they require separate appropriate evidence.

## 6. Covering real-world access paths

### 6.1. SSH and terminals

For terminal sessions, identify where the recorder observes traffic, which streams are captured, and whether it covers the entire administrative duration. An SSH connection-open event does not prove interactive streams were recorded.

Shell sessions, non-interactive command executions, file transfers, and processes detached to run after disconnect can differ in recording characteristics. Claim coverage only after testing all permitted usage patterns in the environment.

If tasks continue running after session disconnect, target-system auditing or other execution trails are required to track the remaining work.

### 6.2. Remote administrative desktops

Screen video or UI event logs help reconstruct actions, yet channels capable of carrying data outside rendered graphics—such as clipboards or file transfers if enabled—still require verification.

Never assume screen video captures file-transfer contents. When a channel falls outside capture scope, options include adding auditing, restricting the channel based on need, or applying other approved controls.

Also verify playback quality: resolution, frame rate, timestamps, and readability of administrative text matter for practical investigations.

### 6.3. Web admin consoles, cloud consoles, and databases

Admin portal sessions may require pairing browser-side evidence with application or platform auditing. Recording screens while omitting audit logs for permission or config changes weakens outcome verification.

For databases, login records cannot substitute for auditing critical operations within selected scope. Avoid logging full query payloads and result sets by default if that excessively collects sensitive data.

Audit scope must suffice for traceability goals while remaining bounded by operational and data-protection needs.

### 6.4. APIs, service accounts, and automation

For automation, "no video session" is not automatically a failure. Evidence must fit how the task executes, such as:

- Authenticated workload or job identity.
- Pipeline run ID or task ID.
- Role, permission scope, and grant timestamp.
- Audit events at the target service.
- Deployment outcomes or config diffs.

Do not use "this is a service account" to skip logging. At the same time, do not apply video-recording criteria to evaluate API workflows lacking interactive interfaces.

### 6.5. Direct access and emergency channels

If a server still accepts direct administrative sessions from multiple sources, PAM gateway recording rates may look impressive while covering only traffic passing through the gateway.

Target host logs and connection telemetry must be reconciled against PAM session lists. A privileged session appearing on a target without a matching PAM session or approved exception warrants investigation.

Break-glass channels need their own evidence design. During emergencies, normal paths might be unavailable, yet activation timestamps, actors, permission scopes, surviving log sources, and post-incident reviews must be recorded.

## 7. When the recorder fails: decide ahead, enforce consistently

Do not wait until the recorder stops working to decide whether access may continue. Decisions must rest on asset criticality, evidence preservation capability, and service continuity needs.

The table below is an example internal policy for design and testing, not a mandatory rule for all environments:

| Scenario | Designed handling | Evidence to retain |
|---|---|---|
| New session to critical asset while recorder cannot capture | Deny opening per policy; route urgent needs to dedicated emergency flow | Denial event, reason, and related request |
| Repository temporarily disconnected; recorder still writes to protected buffer | Continue only if buffering is supported, tested, and capacity remains | Outage timestamps, buffer status, and replay outcome |
| Recorder drops data mid-session | Alert immediately; handle session per tested policy and technical capability | Capture gap, operational decision, and compensating evidence |
| Buffer nearing capacity or integrity no longer assured | Trigger defined action threshold; do not report recording path healthy | Capacity metrics, alerts, actions taken |
| Must rescue service while normal recording path is down | Use governed emergency exception with accountable owner, bounded rights, and post-audit | Identity, timestamps, purpose, alternative audit source |

"Fail-closed" means disallowing an access action when mandatory control conditions fail. Rules for **new sessions** versus **active sessions** must be specified separately.

Not every platform can safely terminate an active session when a recorder fails. Moreover, cutting off an administrative operation mid-flight can cause operational harm. Policies must describe supported behavior, alerting, and who holds authority when conditions exceed automation.

Claiming "always fail-closed" without testing across each connection type creates false confidence. Test at session open, mid-session, session close, and repository upload.

## 8. Session recordings are also sensitive data

### 8.1. Limit collected content

Recordings may capture internal configs, customer data, system paths, tokens, or information displayed during debugging. Therefore, expanding capture must go alongside data minimization and viewing controls.

Keep secrets out of operational streams: use proper credential injection into connections, avoid echoing secrets, and design tasks so secrets need not be copied onto screens.

If masking or exclusion mechanisms are used, test their actual coverage. Never assume a password-masking mode automatically hides every token or sensitive string printed by applications.

Exclusions must be documented in the capture profile so investigators know where evidence is absent. An area masked for data protection must not be reported as fully observed content.

### 8.2. Separate operational privileges from evidence access

Server operators should not automatically read all peers' recordings or delete their own session recordings. PAM administrators do not necessarily need rights to decrypt all recording content either.

Permissions can be segregated across:

- Configuring PAM connections and policies.
- Operating recorders and storage repositories.
- Searching metadata.
- Viewing or playing back content.
- Exporting recordings for investigations.
- Managing keys and retention periods.
- Approving data preservation or destruction.

The degree of separation depends on organization size, yet every view, export, or critical policy change should be logged via a source sufficiently independent from the person being audited.

### 8.3. Storage and integrity protection

Encryption protects content at rest or in transit, yet does not by itself prove who created a recording or whether it is complete. Hashes check data modification against a reference value, yet if the same person can alter both file and hash, assurance is minimal.

Consider protecting metadata, integrity manifests, time sources, signing or verification mechanisms where available, and permissions to alter reference values. These controls complement each other; none secures the entire evidence chain alone.

Retention periods should match investigative needs, internal requirements, storage capacity, and organizational obligations. No single day count fits every system.

When a recording is placed on hold for an open case, automatic expiration must follow corresponding legal/incident hold workflows. Exported copies also require owners and expirations, preventing scenarios where the main vault is controlled while downloaded files live forever.

## 9. Searching and using evidence in incident response

A vault holding thousands of videos that cannot be queried by user, asset, or timestamp still poses a major obstacle. Metadata and searchability must be verified alongside recording mechanics.

An investigation workflow may proceed in order:

1. Identify the event to investigate and initial timeframe from monitoring sources.
2. Preserve relevant sources to prevent expiration or alteration during investigation.
3. Locate sessions by asset, identity, target account, and change request ID.
4. Verify capture status, data transfer, and recording integrity.
5. Build a timeline using normalized timestamps; note clock skew or unresolved timing precision.
6. Correlate observed interactions with audit events and before/after target states.
7. Document both what is proven and where evidence is insufficient.
8. Log viewer access, exports, and evidence chain of custody.

If a session lacks a recording, explicitly mark the gap. Never reconstruct a hypothetical transcript from memory or treat a change plan as proof of execution.

An accurate conclusion could read: "Target audit recorded the change at this timestamp; the associated PAM session was active yet lacks the corresponding capture segment; insufficient evidence to confirm specific interactions." This phrasing is far more accurate than assigning an action to whoever logged in closest in time.

## 10. Measuring coverage to avoid flattering yet misleading reports

### 10.1. Choose the denominator from the scope requiring control

Suppose a target system records 100 interactive privileged sessions in a day, all within mandatory recording scope. PAM observes 90 sessions; 86 have complete, retrievable recordings.

Reporting 86/90 only measures completeness among sessions PAM already knew about. To assess full-scope coverage, examine 86/100 and investigate the 10 sessions unmatched in PAM plus the 4 sessions lacking valid recordings.

This example assumes deduplication and aligned session definitions across sources. In practice, one PAM session can spawn multiple target connections, so raw counts must not be subtracted before mapping relationships.

Unclassified sessions should be reported separately as undetermined. Never drop them from the denominator just to boost pass rates.

### 10.2. Useful metrics

| Metric | Interpretation | Pitfall to avoid |
|---|---|---|
| Required session recording coverage | Ratio of in-scope sessions with valid capture evidence | Using only recorder-routed sessions as the denominator |
| Playable recording rate | Pass rate in tested samples per published criteria | Extrapolating a few samples to verify the entire archive |
| Missing or gapped session rate | Sessions lacking recordings or expected data | Conflating transfer delay with capture loss |
| Time to searchable recording | Interval from session end or capture point to usability | Measuring only file-creation speed at the recorder |
| Recording-failure detection time | Interval from failure occurrence to actionable alert | Discovering gaps only when investigators report missing recordings |
| Unresolved exceptions | Count, age, and residual risk of exceptions | Counting only signed-off tickets |

Metrics need accompanying actions: who investigates unmatched sessions, who restores recorders, when access must be restricted, and how exceptions close.

## 11. Roadmap to fix the anti-pattern

### Step 1: Inventory access paths and evidence sources

List sensitive assets, protocols, user identities, service accounts, connection paths, and emergency channels. For each path, record existing sources and what they actually observe.

Do not stop at "Does PAM support recording?" The question to answer is "What evidence exists for the access types actually used on this asset, and where are the gaps?"

### Step 2: Select controls by risk

Prioritize admin sessions into sensitive systems, permission changes, authentication configs, and high-impact operations. For human interactions, consider session recording and target auditing. For automation, prioritize workload identities, run IDs, and action audits.

Define capture scope, retention, viewing permissions, and failure-handling conditions before broad rollout.

### Step 3: Test with benign operations

Use a lab environment and authorized test accounts. Open a session, run a small traceable operation, close the session, and verify search, playback, and correlation with target audit logs.

For example, edit a dummy config file in a lab directory and read it back. There is no need to make dangerous privileged changes just to prove the recorder works.

### Step 4: Test failures and exceptions

In a controlled test environment, simulate authorized operational conditions such as upload delays, recorder unavailability, or storage limits.

Compare observed behavior against policy. If a product cannot enforce desired behavior, adjust the design, add compensating controls, or narrow access scope; never check off compliance via a configuration claim alone.

### Step 5: Reconcile and maintain

Post-deployment, continue matching target sessions against PAM, sample-check recordings, and track exceptions. Re-run tests whenever connection types, versions, access paths, or policies change.

Recordings retain long-term value only when their management controls are operated as an integral part of the PAM system.

## 12. Exercise: finding the missing evidence

An admin team uses lab asset `lab-server-a`. All data below is simulated:

| Session or task | Available evidence | Issue to evaluate |
|---|---|---|
| A: admin opens terminal via PAM | Personal identity, privilege request, full transcript, linked target audit | Sufficient traceability within defined terminal scope |
| B: vendor connects directly to target | Login log with shared account only | Cannot tie to specific individual; lacks action evidence |
| C: desktop session via PAM | Video covers first half only; no alert fired | Capture gap present and failure detection failed |
| D: pipeline updates service config | Workload identity, run ID, action audit, change outcome | Evaluate via automation evidence, not video criteria |
| E: emergency session during PAM portal outage | Identity, emergency ticket, target audit, post-audit deadline | Check compensating evidence adequacy and risk acceptor |
| F: terminal session fully captured at recorder | Delayed upload to vault, buffer intact, alert triggered | Distinguish storage delay from capture loss; verify upload completion |

Perform three tasks.

First, for each row, write what can and cannot be concluded. For B, do not conclude an individual changed configs based solely on a shared account. For C, do not call the recording complete just because the beginning plays back.

Second, propose remediation actions with accountable owners. B may need out-of-band paths blocked or routed through designed controls; C needs capture and alerting fixed; E needs timely post-audit completion; F needs upload completion and integrity verification.

Third, define evidence-based closure criteria. "Recording option enabled" is not enough. A test session must be searchable, playable, correlated with audits, and accurately reflect lifecycle states.

## 13. Acceptance criteria

An implementation resolves the anti-pattern when responsible teams can prove the following within defined scope:

- Every privileged access path is classified and covered by a recording mechanism or governed exception.
- Personal or workload identities trace to grants, target assets, and corresponding sessions or tasks.
- Capture content matches protocols; observation limits are clearly documented.
- Recorder failures, data gaps, and transfer delays are detected, distinguished, and handled per policy.
- Behavior when recording conditions fail has been tested for both new sessions and active sessions within supported scope.
- Recordings can be queried, read, or played back under authorized access; integrity verification sources are protected.
- Viewing, exporting, altering retention, and destroying data leave appropriate trails.
- Recordings are protected as sensitive data and avoid capturing excessive unnecessary secrets.
- Reconciliation with target systems detects sessions bypassing PAM.
- Emergency exceptions have accountable owners, deadlines, and post-audit evidence.

The desired outcome is that whenever a question arises about a privileged activity, the organization can locate the right evidence, understand its boundaries, and state any gaps clearly. A lone "login succeeded" log does not meet that goal.
