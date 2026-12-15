# Break-glass session recording

## Lesson objectives

In PAM (Privileged Access Management), break-glass is a mechanism granting extraordinary privileges to recover systems when normal administrative access paths cannot handle an emergency. Session recording is the capability to capture activity occurring during sessions using those privileges. Both mechanisms must be designed together: responders need timely access, while the organization needs to know who did what, on which assets, and why.

After this lesson, you will be able to:

- Define the scope of data to record for a break-glass session and the limits of each evidence type.
- Design the session recording flow from privilege activation through evidence sealing.
- Specify handling when the recorder, storage repository, or identity system suffers an outage.
- Apply least privilege, JIT/JEA, separation of duties, and access controls to recordings.
- Evaluate a recording design using test scenarios with clear acceptance criteria.

This lesson focuses on emergency access sessions for administrative accounts, service accounts, and sensitive infrastructure. Session recording does not replace privilege inventories, vault credential management, secret rotation, or security monitoring; it provides complementary evidence for those controls.

## 1. Why do break-glass sessions need dedicated recording?

Suppose a database fails after a configuration change. SSO for administrative access is also disrupted. The on-call engineer must use an emergency account to fix the configuration and restore service.

After the incident, the question is not just “is the service back up?”, but also:

- Who actually received and used emergency privileges?
- During which timeframe were privileges open and to which assets were they restricted?
- What data did the operator view, modify, copy, or delete within observable scope?
- Which actions related to recovery, and which need further explanation?
- Once the session ended, do privileges still persist or were credentials replaced and re-verified?

Sign-in logs only prove an authentication occurred. Vault logs only show a credential was issued or used through a given flow. A screen video only shows what the recorder saw. Answering all the questions above requires linking multiple evidence sources using the same incident ID and session ID.

A crucial trait of break-glass recording is that this access path may be used when part of the monitoring infrastructure is already broken. Consequently, recording must have pre-planned degraded-mode options rather than operating only under normal conditions.

## 2. Which layers does session recording cover?

No single recording type reflects every administrative action completely. Select recording layers suited to the protocol and activity type.

| Evidence layer | Content it can provide | Limitations to understand |
|---|---|---|
| PAM orchestration events | Requester, reason, approver or witness, asset, duration, grant outcome | Does not fully describe activity inside the session |
| Terminal recording | Input/output observed by terminal recorder, relative timing, shell interactions | Does not automatically cover background processes, secondary connections, file transfers, or activity on other hosts |
| Graphical UI recording | On-screen progression of a remote admin session | May contain sensitive data; actions via API or off-screen channels are not fully captured |
| Target process & audit events | Processes, config changes, resource access per enabled audit settings | May be disrupted or tampered with by highly privileged actors on the target |
| Application/API audit | Admin commands, API calls, modified objects, execution results | Depends on application capability; do not assume every API logs full parameters and results |
| Network & connection telemetry | Source, destination, duration, routing, or related forwarding | Connection metadata does not fully explain business intent of actions |

For example, someone opens SSH via a gateway and creates a tunnel to connect to a second host. Terminal or video recording of the first session may capture creating the tunnel, yet not necessarily capture actions taken over the second channel. If policy forbids such channels, restrict tunnel creation rather than merely expecting the recorder to see it.

For service accounts, break-glass activity is sometimes config updates, temporary grants, or credential changes via API. Without an interactive screen, use API audits, workload identities, job logs, and state changes as corresponding evidence. Do not create a “token video” and call it a complete recording.

### Three properties to keep distinct

- **Identity binding:** linking the session to a verified individual or workload, even when the target account is shared.
- **Integrity:** detecting tampering, missing segments, or post-collection substitution of the recording.
- **Completeness within scope:** knowing which channels and time ranges the recorder observed, and any gaps.

A recording with a valid signature could still have dropped segments at capture time. A video playable start to finish might still lack solid attribution to an individual operator. Do not infer two properties from the presence of the third.

## 3. Reference architecture for break-glass recording

The architecture should include controlled admin access paths, evidence collectors, and storage separated from target asset administrative rights. For critical systems, assess whether the recorder and evidence store depend on the very system needing recovery.

```mermaid
flowchart LR
    O[On-call responder] --> G[PAM gateway and temporary grant]
    I[Incident coordination] --> G
    G --> T[Target asset]
    G --> R[Session recorder]
    T --> A[Target or application audit]
    R --> B[Bounded encrypted buffer]
    B --> E[Privilege-separated evidence store]
    A --> E
    G --> M[Session metadata and grant events]
    M --> E
    E --> V[Review and evidence export flow]
```

This diagram illustrates responsibilities; it does not mandate every box be a separate product. In deployment, verify actual capabilities of the gateway, recorder, and each connection type.

### Control plane vs. evidence plane

The control plane decides who accesses what and for how long. The evidence plane collects and retains traces. Both coordinate, yet they should not both fail simultaneously due to one fragile dependency without a contingency plan.

For instance, an evidence store sharing the same admin accounts and authentication domain as the failing system creates dual risk: the responder fixing the outage could alter evidence, or an auth outage takes down both access and evidence review.

Design principles:

1. Recorders write to a destination that target admin accounts cannot edit or delete.
2. Recorder operations accounts hold least privilege; administering the recorder and reviewing recording content are separate permissions.
3. Use a consistent session ID across request, grant, target connection, recording, and revocation events.
4. If local buffering is supported, buffers must be encrypted, capacity/time bounded, and alert when nearing full.
5. Maintain reliable clocks, log time skew, and use event or segment sequence numbers to reconstruct timelines.
6. Emergency policy must pre-define conditions allowing continuation when recording is degraded.

## 4. Lifecycle of a recorded break-glass session

### 4.1. Before opening the session

Break-glass requests need an incident ID, recipient, target asset, recovery goal, duration, and action scope. Reasons like “need admin rights” are insufficient to evaluate proportionality. A more specific reason is “restore connection config for data cluster A in incident INC-DEMO-042.”

PAM must know the individual identity upfront, even when connecting to targets via shared emergency accounts. If the normal auth path is down, identity and backup activation conditions must be verified via mechanisms pre-built, tested, and approved by the organization. Having video does not make unattributed privilege grants acceptable.

Before granting access, the system or coordinator checks:

- Can the recorder ingest data for the exact protocol?
- Do storage or buffers have capacity for the expected session?
- Is current recording policy full or degraded?
- Was the operator notified about recording and what data might be captured?
- Who receives alerts, who monitors the session, and who reviews post-incident?

### 4.2. Upon opening the session

Generate a unique `session_id` per connection. One incident may have multiple sessions; one grant may permit multiple connections within policy scope. Never group all activity solely under an incident ID and lose per-session distinction.

Start events must link:

- Requesting identity and verified identity.
- Target account, target asset, and connection route.
- Grant ID, start time, expiry time, and granted roles/privileges.
- Incident ID, approval, or emergency activation basis.
- Recorder status and intended evidence storage destination.

If credential injection is supported, the gateway can use vault credentials without showing secrets to the operator. This lowers secret exposure risk, though it does not guarantee secrets will not appear elsewhere, such as in config files or command output.

### 4.3. During the session

Recording must reflect activity within declared scope. Simultaneously, monitoring tracks recorder health: lost recorder connection, capture halt, dropped segments, write errors, or abnormal buffer growth.

Live observers must distinguish “session running” from “session fully recorded.” A green connection indicator does not prove the evidence store is receiving data.

Out-of-scope actions like opening unapproved port forwards, pivoting to extra targets, or escalating privileges should be blocked or alerted by design. Recording provides evidence; JEA and route restrictions actually reduce the ability to perform unauthorized actions.

### 4.4. Upon closing the session

Closing a terminal window does not always end emergency privileges. Check live connections, long-running processes or jobs spawned by the session, temporary tokens, and granted permissions.

After the operator finishes:

1. Log the end event with reason: completed, expired, terminated, or connection error.
2. Revoke temporary privileges and block new sessions past expiry.
3. Terminate active sessions per policy, coordinating to avoid breaking in-flight recovery steps.
4. Rotate credentials or revoke tokens/certificates per account type and policy; verify dependencies before changing service account secrets.
5. Confirm recording stopped and all segments transferred completely, or flag exact missing parts.
6. Attach the recording to the ticket, configuration change, and post-incident operations report.

If credential rotation is incomplete, the report must show open status. Do not write “break-glass closed” merely because the video stopped.

### 4.5. After the session ends

An independent reviewer verifies required milestones rather than assuming the operator's self-attestation suffices. Review covers activation justification, privilege scope, actual changes, evidence gaps, and privilege revocation.

Outcomes may be accepted, require further explanation, require deviation handling, or trigger investigation. A valid emergency session may still leave operational flaws needing fixes without presuming malice.

## 5. Handling recording failures

“Always block if recording fails” and “drop recording in emergencies” are both overly simplistic. Proper decisions weigh access delay impact, asset sensitivity, and alternative evidence options.

### Illustrative decision matrix

| Condition | Expected behavior | Additional evidence or controls |
|---|---|---|
| Recorder and evidence store healthy | Open session via recorded route | Monitor recorder health and target auditing |
| Evidence store temporarily unreachable; encrypted buffer available | May continue within policy thresholds | Log unsynced state, alert, forward upon recovery |
| One recorder fails; tested backup route operational | Fail over to backup route | Link route switch and corresponding session IDs |
| No recording; request lacks emergency qualification | Delay or deny access | Log decision and restore control path first |
| No recording; delay causes severe impact and policy permits exception | Open degraded session per defined authority | Restrict privileges/time/targets, witness if feasible, alternate audit, post-incident review |
| Recording breaks mid-session | Triage in-flight actions before deciding to continue or stop | Mark loss timestamp, notify coordination, apply degraded plan |

This is an illustrative framework, not universal policy. Organizations must decide beforehand who can grant exceptions, what minimum evidence is required, and timelines to resolve missing data.

### Do not blindly cut an in-progress recovery action

If the recorder stops while an engineer executes a stateful recovery step, killing the session instantly could leave partial state. Define handling by operation type: finish the current safe step and stop, shift monitoring to an alternate route, or terminate immediately if risk demands.

Coordinators must log timestamp, reason, decision-maker, and continuing limits. Never let operators silently turn off the recorder and continue with full privileges.

### Do not turn “no video” into “no evidence”

In degraded mode, still collect:

- Privilege-open events and identity verification via backup path.
- Target or application audits shipped to an independent system, if operational.
- Timestamped logs and decisions from the coordinator or witness.
- Config diffs, service check results, and recovery milestones.
- Exact timestamps when each evidence source failed and recovered.

These supplement the gap; they must not be presented as full equivalents to lost recording. There is no reliable way to “reconstruct video” from a few log lines and call it the original recording.

## 6. Evidence integrity and chain of custody

### 6.1. Hashes help but are insufficient

Hash values verify whether data changed since hashing. If someone with edit access can also replace the reference hash, a checksum sitting beside a video fails to create reliable tamper-evident proof.

Stronger designs combine:

- Splitting recordings into segments with sequence numbers, timestamps, sizes, and hashes.
- Creating a manifest linking segments to the session ID and completeness/gap state.
- Authenticating the manifest via signature or equivalent, with keys managed separately from target operations.
- Storing in repositories with restricted edit/delete policies, retention locks, or platform immutability.
- Auditing every view, export, retention change, or evidence-store admin action separately.

Signatures authenticate signed content based on key and signing trustworthiness; they do not prove the recorder observed all activity. Immutability features must also be configured and tested accurately, not trusted by product feature names alone.

### 6.2. What must chain of custody track?

Chain of custody describes provenance, transfers, and relevant accesses. For a break-glass session, know at minimum which recorder generated data, which session spawned it, where data traveled, and who was authorized to export copies.

When exporting evidence for investigations, retain controlled originals and log:

- Requester, approver, and export purpose.
- Time range, assets, and exported dataset.
- Manifest, tool versions needed to read, integrity checks, and known gaps.
- Recipient, copy storage location, and corresponding protections.
- Applied transformations, such as redacting sensitive data on a review copy.

Never overwrite the original with a redacted copy while keeping the same integrity seal. Transformed copies need distinct IDs linked cleanly to the source.

### 6.3. Time is not always perfect

A reliable timeline needs timezones or explicit offsets, sync status, and known clock skew. Also keep event sequence numbers to clarify ordering when clocks disagree.

For example, the recorder logs `09:12:05Z`, while the target logs `09:11:58Z`. Do not immediately conclude the target command ran before the session opened. Check clock skew, ingestion times, and session ID links. If exact ordering cannot be proven, state that uncertainty in reports.

## 7. Protecting secrets and personal data in recordings

Session recordings can become a new sensitive data store. A database admin video may show customer data; terminals can display tokens, keys, or connection strings. Therefore, protecting the recorder must be part of privileged governance.

### 7.1. Minimize sensitive data at the source

Prefer vault workflows, credential injection, and narrowly scoped recovery tasks. Restrict commands that dump all environment variables, secret files, or production data unless required for recovery.

A password prompt showing `*` does not prove every recording layer missed the password. Some input loggers capture keystrokes before the application masks them. Test with synthetic secrets to see what the recorder actually captures.

If using redaction features, clarify whether masking happens at capture, pre-storage processing, or playback UI only. Those three approaches expose raw data to very different degrees. Never instruct operators to pause recording whenever seeing sensitive data without an authorized, audited pause mechanism.

### 7.2. Restrict viewing and exporting

System administration privileges do not grant automatic rights to watch every recording. Separate these permissions on a need-to-know basis:

| Permission | Appropriate scope |
|---|---|
| View session metadata | Look up session IDs, duration, recording status, and review outcomes |
| View content | Only sessions or intervals needed for an approved task |
| Export data | Dedicated workflow with purpose, destination, and audit |
| Retention/store admin | Separated from target break-glass usage rights |
| Post-incident review | Accountable evaluators sufficiently independent from the operator |

Viewing permissions can be granted JIT per incident instead of giving one group blanket history read access. Every recording access must also be logged.

### 7.3. Retention and deletion

Retention periods must follow organizational policy, investigative needs, data sensitivity, and environment obligations. Do not default to keeping every recording forever or a fixed arbitrary number of days.

When an investigation requires preservation, place legal/evidence holds before automated deletion runs. Upon expiration without holds, deletion must cover platform-managed copies per capability and policy. Log disposal outcomes; do not promise recovery of copies already exported outside managed control.

## 8. Sample metadata for a session

The example below illustrates an information model only. It is not a mandatory schema for a PAM product and contains no real credentials.

```yaml
session_id: bg-demo-session-017
incident_id: INC-DEMO-042
grant_id: bg-demo-grant-008
operator:
  person_ref: oncall-demo-12
  identity_verification_ref: emergency-check-demo-09
target:
  asset_ref: database-cluster-demo
  account_ref: emergency-maintainer-demo
  access_route: approved-pam-gateway
privilege:
  scope: restore-connection-configuration
  expires_at: '2026-05-10T09:45:00Z'
recording:
  mode: full
  coverage:
    - terminal-session
    - target-audit
  known_exclusions:
    - unmanaged-out-of-band-console
  started_at: '2026-05-10T09:12:00Z'
  ended_at: '2026-05-10T09:31:00Z'
  upload_state: complete
  completeness_state: complete_within_declared_coverage
  manifest_ref: evidence-demo/manifest-017
closure:
  access_revoked: true
  credential_rotation_state: verified
  review_state: pending
```

Understand the fields accurately:

- `account_ref` references the account only; never store passwords or tokens in metadata.
- `coverage` declares observable scope. `known_exclusions` does not authorize uncontrolled routes; it keeps reviewers from over-extrapolating.
- `upload_state: complete` only shows expected data finished transferring. A separate state describes whether source gaps occurred.
- `review_state: pending` can cleanly coexist with closed sessions and rotated credentials. Technical closure and content review are distinct milestones.
- When recording gaps exist, use accurate missing/degraded states storing timeframe, cause, and authorizing decision; never keep a “complete” label to polish reports.

In real systems, timestamps, states, and references should be generated or verified by trusted sources rather than self-entered by the operator post-incident.

## 9. Operations runbook

### Pre-incident: preparation and drills

1. Inventory assets and administrative paths, including SSH, GUIs, consoles, APIs, and service-account jobs.
2. Specify which paths are recorded, which rely on alternate auditing, and which are prohibited.
3. Test break-glass accounts, backup identity verification paths, and time-bound grants.
4. Test recorders against high-volume output, long sessions, flaky networks, and synthetic secrets.
5. Verify highly privileged target accounts cannot edit or delete evidence in the repository.
6. Drill recorder failures and confirm responders locate degraded plans without improvising procedures.

### Mid-incident: operation and monitoring

1. Document recovery objective and open an incident ID.
2. Verify the privilege recipient via primary or approved backup paths.
3. Grant minimum privileges with clear target, duration, and scope; apply JIT/JEA where supported.
4. Confirm session ID, recording status, and alert recipients.
5. Monitor recording health throughout recovery.
6. If degradation occurs, follow the decision matrix, mark data-loss timestamps, and apply compensating controls.
7. Once complete, close sessions, revoke access, and handle credentials per procedure.

### Post-incident: evidence verification and review

1. Reconcile opened sessions against recorded sessions or logged exception rationales.
2. Confirm segments uploaded to storage, checking manifests and integrity status.
3. Verify residual privileges/tokens and credential rotation results.
4. Assign an independent reviewer, logging findings and items needing clarification.
5. Route technical issues like dropped segments, missing audits, or bypass paths to owned remediation tasks.
6. Apply retention or evidence holds per policy.

A good runbook must remain executable while part of the system is broken. Do not store emergency guides solely inside the identity system or document repository rendered unreachable by the incident.

## 10. Practice scenario: evidence store disconnects mid-session

### Context

In a test environment, an on-call engineer opened a break-glass session to fix connection settings. PAM records the terminal via a recorder; application audits also ship to an independent store. Eight minutes in, the recorder fails to forward data to the evidence store, while its encrypted buffer remains available.

### Analysis

First, distinguish transport failure from capture failure. If the recorder still captures and confirms buffer growth as expected, unsynced evidence does not mean lost evidence. However, do not rely solely on the recorder process being alive to conclude capture is healthy.

The coordinator checks remaining capacity, estimated time to finish recovery, and policy thresholds. If met, the session may continue with an open alert. If the buffer nears capacity, shorten access duration, fail over to a backup route, or pick a safe stopping point per procedure.

Once store connectivity returns, confirm full transfer, continuous segment sequence numbers for the expected dataset, and matching manifest. Reconcile afterward with application audits and PAM events.

### Conclusion to record in the report

If zero data was lost within observed scope, the report can confirm completeness after sync and checks. If a segment was uncaptured, state the gap, alternate sources, and impact on conclusions. Never relabel “data loss” as “sync delay” just because other logs exist.

## 11. Testing the design in a lab

Use synthetic accounts, assets, and secrets in an authorized environment. The goal is testing visibility and process response without impacting production systems.

| Test | Simulated action | Acceptance criteria |
|---|---|---|
| Normal session | Open session, view sample config, edit one test value, close | User ID, session ID, timestamps, change, and revocation link cleanly |
| Pre-session failure | Make recorder unavailable in lab | Workflow picks block, backup path, or approved exception; decision trace recorded |
| Mid-session failure | Disconnect recorder/store at a known point | Alert fires, failure type and gap identified; continue/stop decision has an owner |
| Buffer near full | Cap buffer and generate synthetic log load | Alert fires pre-threshold; full behavior matches policy without silent overwrite |
| Evidence tampering | Test target admin rights against test evidence | Cannot edit/delete evidence store; denied attempts logged at appropriate layer |
| Missing segment | Drop one segment from a test copy dataset | Verification catches gap; system does not report complete session |
| Clock skew | Generate sample logs with known timestamp offset | Timeline explainable via offset/sequence numbers with uncertainty noted |
| Secret exposure | Use synthetic strings in prompts and output | Exact knowledge of which layers store vs. mask; view/export rights controlled |
| Privilege expiry | Let test grant expire per prepared scenario | New sessions denied; active session handled per policy with event logged |
| View/export recording | Attempt access by authorized and unauthorized users | Access matches scope; valid and denied views/exports audited properly |

A failed test must pinpoint whether the flaw lies in capture, transport, storage, access control, or operational workflow. This prevents vague fixes like “increase logging” when the real root cause is an admin route bypassing the recorder.

## 12. Common design mistakes

### Enabling recording only at the gateway while missing other admin routes

The organization has videos of PAM sessions while emergency accounts still sign in directly via console or APIs outside that route. Inventory access paths, block bypasses, and govern mandatory alternate routes appropriately.

### Believing shared accounts remain traceable via video alone

Video cannot distinguish individuals sharing a credential. Govern provisioning, bind identity at session start, restrict secret disclosure, and rotate post-use per policy.

### Giving operators full control over their own recordings

Target admin, recorder admin, evidence deletion, and content review rights held by one person undermine independent inspection. Separate permissions and audit recording infrastructure admin actions.

### Recording everything while nobody reviews

Large video archives do not create detection on their own. Set recorder health alerts, break-glass review criteria, and deviation owners. Link high-risk milestones so reviewers find the relevant segments quickly.

### Equating a closed session with a contained incident

Recording stopping does not prove tokens expired, privileges were revoked, credentials rotated, or background jobs stopped. Require dedicated events and checks for each outcome.

### Using recording as a substitute for least privilege

Playback does not prevent the fallout of out-of-scope commands. Standing privilege reduction, JIT time bounds, JEA command bounds, and target limits remain necessary alongside recording.

## 13. Metrics that reveal operational gaps

Metrics should reflect observation quality rather than just counting stored videos:

- Percentage of break-glass sessions with evidence meeting full policy-required recording coverage, plus exception list.
- Count of degraded sessions and total capture gap duration, distinct from transport delay time.
- Time to detect broken recorders and time to clear sync backlogs.
- Count of unreviewed sessions or sessions overdue for review per policy.
- Count of unverified privileges, tokens, or credential rotations after session end.
- Count of admin routes discovered outside declared recording/audit coverage.

When computing ratios, take the denominator from reliable access session or privilege grant sources, not just existing recording lists. Counting only from the video store drops failed recordings from reports and inflates metrics artificially.

## 14. Key takeaways

A break-glass session recording design delivers value when it connects the user, temporary privilege, target asset, actions, and revocation process. Recordings need clearly declared observation scope, protection from unauthorized edits/deletes, and review workflows matched to data sensitivity.

Degraded recording scenarios must be planned upfront with clear decision authority, access limits, and alternate evidence. When gaps occur, report them honestly. The goal is enabling timely system recovery while retaining sufficient basis to inspect what happened within genuinely observed bounds.
