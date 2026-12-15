# Monitoring break-glass account usage

## 1. Why does emergency access need dedicated monitoring?

Break-glass is an emergency access mechanism that enables accountable personnel to restore administrative capability when the normal access path stops working or cannot handle a defined situation. Within a Privileged Access Management (PAM) program, these are usually highly sensitive privileges: the account may be long-lived, kept outside certain normal dependencies, and used only under extraordinary circumstances.

That nature creates two simultaneous requirements. Responders must receive the privileges needed to rescue the system; the organization must know who used those privileges, for which incident, and which resources were affected. Knowing only that the account can still sign in without observing how it is used allows break-glass to easily become a routine administrative path or a means to maintain unauthorized access.

**Usage monitoring** is the process of collecting, correlating, and evaluating traces before, during, and after emergency access. A successful sign-in log is only one piece of this process. It does not prove who physically held the credential, what that person did, or whether access was fully terminated afterward.

After this lesson, you will be able to:

- Identify the events that must be collected for a break-glass use.
- Design alerting paths that remain useful when an IAM, PAM, or monitoring component fails.
- Link the operator, credential retrieval, access session, and resource actions.
- Distinguish accounted usage, usage with deviations, and usage with an unidentified accountable person.
- Close a usage record with evidence of privilege revocation, credential handling, and post-use review.

## 2. Distinguishing readiness from actual usage

Three questions are frequently conflated:

| Question | Example observation | Conclusion that can be drawn |
|---|---|---|
| Is the break-glass mechanism ready? | Inspecting credential containers, reachability of key custodians, controlled drills | The mechanism can meet the tested scenario |
| Is anyone using or attempting to use the privilege? | Sign-ins, auth failures, credential checkouts, opening admin connections | Usage-related signals have appeared |
| What was the privilege used for? | Configuration changes, admin commands, API requests, permission edits | Evidence of activity on resources exists |

An availability test can generate real usage events. Therefore, tie it to a specific drill ID, scope, and time window. Do not mark the entire account as a “test account” and permanently disable alerts.

Also distinguish **usage** from **credential exposure or access**. Opening an envelope, decrypting a secret, or checking out a password might not lead to a sign-in yet still changes the credential's control state. That remains an event that must be monitored and handled per policy.

In environments with shared emergency accounts, the target account name alone is insufficient to identify the operator. The monitoring system must seek to link that account to an individual identity or accountable handover evidence. If linkage cannot be established, clearly show “operator unidentified” rather than turning speculation into a conclusion.

## 3. Observing the entire lifecycle of a single use

Each break-glass use can be treated as an event record spanning multiple milestones. Not every platform emits every log type; designs must clearly state available sources, alternate sources, and remaining gaps.

| Milestone | Events to observe | What must be explained |
|---|---|---|
| Activation | Incident declaration, decision to use emergency mechanism | Why was the normal access path unsuitable? |
| Credential access | Checkout, decryption, container handover, secret vault access | Who gained the ability to use the credential? |
| Authentication | Success, failure, denial, new session creation | Where did access start and by which method? |
| Actions | Permission, config, resource, or policy changes | Did activity stay within the recovery objective? |
| Persistence | Creating new keys, tokens, accounts, or group memberships | Could any privileges survive past the emergency session? |
| Termination | Sign-out, session close, connection termination | By what evidence did the operating window end? |
| Control restoration | Credential rotation, token revocation, temporary privilege removal | Which access paths were invalidated or replaced? |
| Post-use review | Activity reconciliation, exception acceptance, investigation launch | Does the record hold enough evidence to close? |

Activation does not always have prior approval. An organizationally authorized emergency scenario may require the responder to act immediately and add confirmation afterward. Monitoring systems must reflect this accurately: lacking prior approval may be a deviation requiring verification, without automatically proving an attack.

Conversely, having a ticket or incident ID does not automatically legitimize every action. The ticket may have the wrong scope, already be closed, or be reused. Reconcile timing, participants, resources, and actual impact.

### Example: an authentication service recovery session

An operations team cannot use normal admin accounts because the central authentication service is down. The on-call engineer activates the emergency mechanism to fix the service's connection configuration.

The monitoring record should allow reconstructing this chain:

1. The on-call engineer declares incident `INC-DEMO-042` and the reason break-glass is required.
2. The credential custodian confirms handover via the defined backup channel.
3. The emergency account authenticates against the expected administrative resource.
4. The operator fixes the required configuration; any out-of-scope changes are flagged for review.
5. The session ends, derived privileges are checked, and the credential is handled per policy.
6. An independent reviewer reconciles logs, confirms the recovery outcome, and documents any evidence gaps.

Collecting logs only at milestone 3 leaves the organization blind to when the credential was accessed or what residual privileges were created at milestone 4.

## 4. Designing log sources and alerting paths

### 4.1. Cross-verify using multiple sources

A practical design typically combines these sources:

- **Account identification source:** inventory of emergency accounts and their stable identifiers per system.
- **Credential management source:** checkout history, secret access, handovers, or offline container checks.
- **Authentication source:** logs from target systems, identity platforms, or services accepting the credential.
- **Action source:** administrative audits, permission changes, API calls, processes, or commands if platform-supported.
- **Session source:** PAM gateways or proxies, session recordings, and connection telemetry where available.
- **Context source:** incident records, on-call rosters, drill plans, and emergency activation decisions.

Do not track display names like `emergency-admin` alone. Names can change, collide across environments, or be reused. When platforms provide stable identifiers, store that identifier, administrative domain, environment, and display name at event time.

PAM proxy recordings only cover sessions that actually traverse the proxy. If break-glass permits direct access to handle PAM outages, target-system or alternate observation sources are required. “No session seen in PAM” does not mean “no usage occurred.”

### 4.2. Avoid depending entirely on the component being rescued

Suppose an emergency account is meant to recover the identity system, yet every alert requires signing in to that same identity system to read it. Alerts may exist while on-call staff cannot reach them when needed most.

The design must evaluate the entire dependency chain:

```mermaid
flowchart LR
    A[Resource audit sources] --> B[Ingestion and buffering]
    B --> C[Protected evidence store]
    B --> D[Break-glass usage detection]
    D --> E[Primary on-call channel]
    D --> F[Backup channel suited to failure mode]
    E --> G[Acknowledgment and handling]
    F --> G
```

Independence must match the chosen failure scenarios. Not every organization needs separate infrastructure for every component, yet shared dependencies must be known: network, DNS, power, admin privileges, alert-reading accounts, and notification services.

Key decisions to clarify:

- If the log collector disconnects, does the target system buffer logs, for how long, and what happens when full?
- If the SIEM is down, which source can emit direct signals or store evidence for later retrieval?
- If the primary on-call channel fails to deliver, who receives alerts on the backup channel?
- If the break-glass user can modify logs at the source, which copy has already been shipped to another control domain?
- If no logs arrive at all, which health signal identifies the blind window?

Do not automatically block all emergency access when monitoring disconnects. Doing so can defeat the recovery goal. Handling must be defined by severity, service continuity needs, and alternate observation sources. Under accepted degraded monitoring, record the decision-maker, timestamp, and compensating controls.

### 4.3. Detect loss of visibility as well

Usage alerts are only reliable when data sources are known to be alive. Because emergency accounts are rarely used, seeing zero usage logs for days can be normal; it is not a log pipeline health check.

Use collector health heartbeats, controlled test events, or routine audit events to confirm data is flowing. Monitor last-received time, ingestion latency, forwarding errors, queue depth, and audit configuration changes. Log gaps must appear in investigation records as gaps, never treated as proof of zero activity.

## 5. Building correlatable event records

### 5.1. Useful data fields

No single schema fits every system. However, the following field set usually suffices to start a design:

| Group | Suggested fields | Purpose |
|---|---|---|
| Event identity | `event_id`, `event_type`, `source_system` | Distinguish events and deduplicate |
| Time | `occurred_at`, `ingested_at`, timezone or offset | Distinguish event time from receipt time |
| Emergency account | `account_id`, `account_name`, `tenant_or_domain` | Identify exact account in exact domain |
| Operator | `operator_id`, `operator_evidence`, confidence level | State operator and attribution basis |
| Scope | `environment`, `target_id`, `target_type` | Bound impacted resources and environment |
| Access context | `source_address`, `device_id`, `auth_method` | Support evaluating access origin |
| Correlation | `incident_id`, `checkout_id`, `session_id` | Link milestones of the same usage |
| Outcome | `outcome`, `action`, modified objects | Describe what happened |
| Evidence health | `collection_health`, `evidence_reference` | Indicate completeness and evidence location |

An IP address is only a contextual signal. NAT, VPNs, jump hosts, and shared environments can make multiple people appear under one address. Never use IP alone to conclude operator identity.

Similarly, a user-entered `incident_id` does not prove validity. The system or reviewer must reconcile it against actual incident records.

### 5.2. Normalized event example

The following example is illustrative data, not a schema or configuration for a specific product:

```json
{
  "event_id": "evt-demo-00087",
  "event_type": "break_glass.authentication.success",
  "source_system": "admin-plane-audit",
  "occurred_at": "2026-11-20T03:14:22Z",
  "ingested_at": "2026-11-20T03:14:29Z",
  "account_id": "bg-account-demo-01",
  "account_name": "emergency-admin-demo",
  "tenant_or_domain": "training.example.invalid",
  "operator_id": "operator-demo-17",
  "operator_evidence": "checkout-record-and-duty-confirmation",
  "attribution_confidence": "corroborated",
  "incident_id": "INC-DEMO-042",
  "checkout_id": "checkout-demo-091",
  "session_id": "session-demo-308",
  "environment": "training",
  "target_id": "identity-admin-demo",
  "source_address": "192.0.2.45",
  "auth_method": "platform-reported-emergency-method",
  "outcome": "success",
  "collection_health": "healthy"
}
```

The example contains no passwords, private keys, recovery codes, or access tokens. Keep these secrets out of logs, alert titles, and tickets. For command and session recordings, assess the risk of capturing sensitive data while restricting viewers and auditing evidence access.

Not every source supplies `session_id` or `checkout_id`. When missing, correlate using a combination of account, resource, time window, and handover evidence. Mark this clearly as an inferred link; do not synthesize a shared ID and treat it as source-confirmed.

### 5.3. Time and reliability of event ordering

Normalize timestamps during processing while preserving original source values and timezones. Clock synchronization helps correlation, yet offline sources or tampered hosts can still exhibit clock skew.

For instance, a checkout log arriving after a sign-in log does not prove the operator signed in before retrieving the credential. Checkout log delivery might have been delayed. Compare `occurred_at`, `ingested_at`, known clock skew, and source-provided relationships before concluding.

High latency also hurts response effectiveness. Recovering complete logs post-incident helps review, but it does not equal timely alerting during an active session.

## 6. Designing detection and alerting rules

### 6.1. Signal every use, prioritize by context

Because break-glass is reserved for rare, high-impact situations, every successful emergency account authentication should emit a clear monitoring signal. A credential retrieval also needs its own signal, even if no sign-in appears.

Priorities and on-call routing may vary by environment, usage purpose, and drill plans. The tiers below are design examples for organizational tuning, not mandatory thresholds:

| Signal | Initial classification | What to check |
|---|---|---|
| Emergency sign-in with matching incident record | Usage requiring confirmation | Operator, scope, supervisor |
| Sign-in without matching context | Unexplained usage | Was an incident declared via a backup channel? |
| Credential checkout without observed sign-in | Credential accessed | Reason unused; possible use outside monitored sources |
| Sign-in without corresponding checkout | Control chain deviation | Offline credential, cache, alternate retrieval, or unauthorized use |
| Multiple failures followed by success | Signal warranting escalation | Operator error, drill, or credential guessing? |
| Audit disabled or log destination changed | Visibility interference | Part of a defined recovery action? |
| Persistent access privileges created | Residual privilege risk | Is the new privilege needed and has it been revoked? |
| Activity continues after record marked closed | Timing discrepancy or residual privilege | Old session, unrevoked token, or delayed logs? |

Break-glass accounts should not be allowlisted from detection just because their activity is “always special.” Doing so blinds monitoring to the exact subjects requiring close observation.

### 6.2. Separate detection from violation rulings

A ruleset can operate under the following conceptual logic:

```text
On receiving an event related to a break-glass identity:
    Store raw source event and normalized data.
    Search for matching incident or drill records.
    Create or update the open usage record.

    If credential access or successful authentication:
        Emit signal to the designated on-call responder.

    If operator is not yet identified:
        Set status ATTRIBUTION_PENDING and require verification.

    If action exceeds scope or impacts auditing:
        Raise priority and route to accountable investigator.

    If data is missing or delayed:
        Explicitly record visibility degradation level.
```

This pseudocode does not automatically terminate every session. Technical response must follow a tested playbook. An unattributed session may require immediate isolation, while an active session fixing a vital system requires coordinating with the incident commander to pick the right containment.

### 6.3. Alert content must help responders act

A useful alert should answer:

- Which emergency account, environment, and affected resources?
- Is the signal a checkout, failed sign-in, successful sign-in, or admin action?
- What are the occurrence time, log ingestion latency, and pipeline health?
- Who is attributed as the operator, and on what evidence?
- Is there a matching incident or drill record; what still mismatches?
- Who must acknowledge, what is the internal response SLA, and what is the escalation path?

Send links to access-controlled evidence instead of attaching full session recordings. Alerts need enough information for routing without spreading secrets or sensitive data across multiple communication channels.

### 6.4. Avoid noise and lost signals

One action may produce duplicate logs or logs across multiple sources. Group them into one usage record while preserving raw events. Deduplicate using per-source event IDs when available; grouping solely by account within a one-minute window can mask two independent sign-ins.

For drills, only adjust routing or priority after matching the exact drill ID, participants, resources, and time window. Activity outside drill scope must still be handled as a deviation.

If alerts are batched over a window to reduce noise, ensure the initial signal is not unduly delayed and subsequent severe changes still escalate.

## 7. Response workflow when usage is detected

### Step 1: Acknowledge receipt of the alert

On-call personnel record receipt time and take ownership. The system must detect unacknowledged alerts and escalate per on-call schedules. A “delivered successfully” status does not prove a human read and acted on it.

### Step 2: Reconcile operator and reason

Contact the operator via a pre-verified organizational channel, not solely using a phone number or contact address supplied inside the suspicious alert itself. Reconcile incident records, on-call rosters, and credential access evidence.

If unverified, keep the status “unverified” and execute the appropriate playbook. Do not close an alert merely because a user replies that they are handling an incident.

### Step 3: Observe activity and bound impact

Check target resources, permission changes, and unplanned actions. Where possible, have a second person watch or confirm critical changes. With delayed log sources, explicitly note up to what timestamp current visibility reflects.

Also look for persistence traces such as new keys, new tokens, secondary accounts, admin group edits, and automated jobs. Someone holding emergency privileges can create access mechanisms that outlive the initial session.

### Step 4: Handle deviations per playbook

If signs of abuse appear, the owner decides containment based on evidence confidence and recovery impact. Closing a session, revoking a token, rotating credentials, or isolating an access point may be needed. These actions are not always equivalent.

Do not delete accounts, purge logs, or destroy evidence to “clean up” an incident. Preserve sufficient traces for investigation and authorized recovery.

### Step 5: Confirm closure and restore controls

Close the emergency operating window with concrete checks:

- Related sessions and connections are terminated where needed.
- Credentials are replaced or handled per post-use policy; new backup copies are properly stored.
- Tokens, keys, and derived privileges are checked individually per platform revocation capabilities.
- Post-closure activity is reconciled, including late-arriving logs.
- The break-glass mechanism remains ready for the next emergency per the approved plan.

Changing a password does not automatically invalidate all issued sessions or tokens. Conversely, closing a proxy session does not prove direct connections or other credentials were revoked. Closure records must state what was checked and what remains unconfirmed.

### Step 6: Post-use review and record closure

The reviewer compares the original objective against actual activity. A record can close once internal criteria are met, deviations have owners, and evidence gaps are accepted or spun off to a separate investigation.

Distinguish **usage ended** from **post-use review closed**. A session may end at 10:30, while evidence review and revocation confirmation finish the next day. These two milestones have distinct meanings.

## 8. Protecting evidence and monitored personnel

Logs residing on a system that the emergency account itself can administer must be treated as a source vulnerable to tampering. Shipping copies to an isolated administrative domain reduces this risk. Immutable storage, access controls, and evidence-access auditing must align with real infrastructure.

Hashes support integrity verification, but a hash stored beside a file under the same admin rights does not create tamper-proof evidence. Protect originals, verification data, and ingestion pipelines alike. When exporting evidence, record exporter, timestamp, source, filters, time range, and copy verification method.

Access to logs and session recordings must follow need-to-know. Operators should be aware of monitoring mechanisms per internal policy. Recordings may capture personal or business data; full screen or command capture should not be the default across every environment without evaluation.

Retention periods must derive from operational, investigative, and organizational obligations; this lesson sets no single day count for all systems. Verify in practice that critical records do not expire before incident files close. If legal/evidence preservation holds arise, follow authorized procedures.

## 9. Measuring monitoring effectiveness

Metrics should measure visibility and handling capability, not just count alerts.

| Metric | Suggested measurement | Limitations to understand |
|---|---|---|
| Account coverage | Break-glass accounts with monitored auth sources / total inventoried accounts | Does not prove all access paths are covered |
| Scenario coverage | Tested usage scenarios successfully detected / total test scenarios | Reflects only the selected test set |
| Detection latency | Signal creation time minus raw event time | Skewed by clock drift and delayed logs |
| Acknowledgment latency | On-call acknowledgment time minus signal creation time | Delivery success is not acknowledgment |
| Attribution rate | Records identifying operator via evidence / observed usage records | May miss undetected uses |
| Post-use review completeness | Records with sufficient evidence per internal criteria / records needing review | Requires clearly defined sufficiency criteria |
| Visibility blind time | Total time critical sources failed health checks | Cannot infer usage counts during blind intervals |

For example, this month the system recorded four uses, all four attributed to operators. The attribution rate for **observed uses** is 100%. Do not use that figure to claim no fifth use slipped past while a collector was down.

For detection latency, inspect distributions or worst-case tails rather than averages alone. One alert arriving an hour late among many arriving in seconds can be masked by a flattering average.

Operations and security owners must agree on response targets. Thresholds must account for source latency and realistic human response times, validated via drills.

## 10. Practice: reconstructing a single use in a simulated environment

This exercise uses synthetic data. Real emergency credentials or production configuration edits are unnecessary.

### 10.1. Input data

Assume drill record `EX-DEMO-022` authorizes `operator-demo-17` to use `bg-account-demo-01` on `identity-admin-demo` during 03:00–03:30 UTC. The goal is restoring a connection setting; creating persistent admin access is not requested.

| Occurrence time UTC | Source | Event |
|---|---|---|
| 03:02 | Drill channel | Coordinator confirms start |
| 03:04 | Credential store | Checkout performed by `operator-demo-17` |
| 03:05 | Resource audit | Sign-in via emergency account |
| 03:07 | Resource audit | Connection configuration change matching objective |
| 03:09 | Authorization audit | New access key created for a secondary account |
| 03:12 | Session source | Administrative session ends |
| 03:14 | Credential store | Emergency account password changed |
| 03:18 | Resource audit | New key continues being used to read configuration |

Assume the authorization audit source only ships data at 03:20. Other sources have under one minute of latency.

### 10.2. Tasks

1. Create a usage record containing account, operator, drill ID, resource, and correlated evidence.
2. Identify at which milestone the first alert must fire and who must acknowledge.
3. Flag out-of-scope activity, distinguishing occurrence time from actual detection time.
4. List evidence to verify before concluding the session fully ended.
5. Decide whether the record qualifies for closure or requires continued handling.

### 10.3. Outcome analysis

The 03:04 checkout signals credential access. The 03:05 sign-in signals target system usage. Both must link to the drill record while confirming operator identity per available evidence.

The 03:07 config change fits the stated objective. Creating a key at 03:09 exceeds the described scope and introduces residual access. Since authorization audit arrived at 03:20, responders cannot claim rules on this source detected it at 03:09. Record both timestamps.

Session termination at 03:12 and password change at 03:14 are insufficient to close the record. Activity at 03:18 shows the new key, using subject, and validity scope require inspection. Confirm key revocation or handling, review related privileges, and check subsequent activity within platform observability.

If the access-key source lacks user attribution evidence, the record must note that. Do not automatically conclude the person who checked out the password performed every action solely due to time proximity.

### 10.4. Additional tests

Repeat with simulated data for these cases:

- Successful sign-in without a checkout.
- Checkout with no subsequent sign-in observed.
- Account renamed while stable identifier stays unchanged.
- Log collector disconnected during the usage window.
- Primary on-call channel fails to receive alerts.
- Valid drill with actions outside permitted resources.
- Two distinct sessions using the same account in a short span.
- Credential rotated yet another token or key stays active.

For each case, verify not only alert generation but routing, on-call acknowledgment, evidence storage, and representation of unknown data.

## 11. Common design mistakes

### Monitoring only successful sign-ins

This misses credential access, failed attempts, and post-session residual privileges. Monitor credential lifecycles and platform-appropriate action audits too.

### Treating a ticket as sufficient evidence

An existing ticket does not prove the right operator, right time, or right actions. Reconcile multiple attributes and store verification outcomes.

### Attributing every action to the latest checkout user

Multiple people might already know the same credential; an old token might also remain active. Attribute only as far as evidence allows, stating confidence levels and unidentified cases.

### Suppressing alerts for all drills

Exempting an entire account hides out-of-scope behavior during drills. Match exact time windows, personnel, resources, and drill IDs while keeping full auditing active.

### Equating password changes with ending all access

Sessions, tokens, keys, and new privileges have separate lifecycles. Verify each relevant access mechanism rather than inferring all from a password rotation event.

### Relying on a single log repository

If the emergency account can edit or delete the sole source, evidence can be lost. Consider protected copies, privilege separation, and alerts on ingestion config changes.

### Auto-locking accounts without assessing recovery impact

Context-blind automation can lock out responders rescuing a system. Choose responses per playbook, confidence, and impact; drill both abuse and valid emergencies.

### Closing records once a notification is sent

A notification only proves the system attempted delivery per channel capability. Records need human acknowledgment, handling results, and proper closure evidence.

## 12. Self-check questions

1. Why is a credential checkout with no sign-in still an event requiring action?
2. When can an operator be identified from logs, and when must insufficient evidence be recorded?
3. What sources remain observable if a break-glass session bypasses the PAM proxy?
4. How do you detect loss of visibility when emergency accounts are rarely used?
5. Why must occurrence time and ingestion time be stored separately?
6. Under what conditions can an alert during a drill be deprioritized?
7. What must be checked after changing a password and closing the initial session?
8. What evidence permits transitioning a record from “usage ended” to “post-use review closed”?

A sound monitoring design enables accountable personnel to answer each question with concrete evidence. For uncollected or unverified information, the record must state those limits clearly so responders pick the appropriate next step.
