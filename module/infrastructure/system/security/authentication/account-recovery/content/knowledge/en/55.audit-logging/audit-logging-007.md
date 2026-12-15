# Audit investigation workflow

## 1. What does an audit investigation in account recovery aim to answer?

An audit investigation is the process of reconciling events, authoritative state, and related evidence to explain an account recovery flow. In recovering passwords, MFA, passkeys, or authenticator devices, the goal goes beyond finding a log line reporting success or failure.

An investigation must be able to answer:

- Who or which component initiated, approved, and executed the actions?
- What evidence did the requester hold at each step?
- Which recovery grants were issued, used, expired, or revoked?
- Which credentials and sessions actually changed?
- Did decisions comply with the policy in effect at that time?
- What has been confirmed, what remains a hypothesis, and what lacks sufficient data?

Running example: an account owner reports being signed out after an MFA recovery request they do not recognize. Audit records show an approval event, an authentication factor change, and a session revocation request. The investigation must determine the actual impact and crossed boundaries while avoiding automatically concluding that the requester was definitely an attacker.

**Audit is evidence of what the system recorded; it must be reconciled with authoritative sources to draw conclusions about impact and identity.**

## 2. Separating three workstreams

| Workstream | Goal | Output |
| --- | --- | --- |
| Investigation | Determine events, causes, and certainty levels | Timeline, evidence, hypotheses, and conclusions |
| Incident containment | Reduce ongoing impact, protect the account | Authorized actions and confirmed results |
| Systemic remediation | Eliminate root cause or reduce recurrence | Policy, technical, or operational changes |

The three workstreams can run in parallel under assigned roles. Necessary authorized protective measures do not need to wait for every detail. However, protective actions must also be recorded so they are not confused with the original activity.

An investigator with audit read access does not automatically have authority to disable MFA, enroll passkeys, or issue recovery tokens. Every sensitive change must go through the proper authorization mechanism and corresponding workflow.

## 3. Overall workflow

```mermaid
flowchart TD
    A[Intake signal and open case] --> B[Define scope and access permissions]
    B --> C[Preserve relevant evidence]
    C --> D[Correlate identifiers and build timeline]
    D --> E[Reconcile policy and authoritative state]
    E --> F[Evaluate hypotheses and impact scope]
    F --> G[Execute authorized containment actions]
    G --> H[Confirm effectiveness and finalize findings]
    H --> I[Remediate root cause and close case]
```

This is not a rigid one-way chain. New information may require expanding the time window, adding data sources, or revising hypotheses. When expanding scope, record the reason and maintain access boundaries.

## 4. Step 1 — Intake and defining investigation questions

Signals may come from user reports, anti-abuse alerts, anomalous session behavior, suspicious support actions, or discrepancies between recovery state and credential state.

Open a case with a distinct case ID. The initial dossier should contain:

```text
case_id
opened_at
trigger_type
reported_scope
assigned_owner
investigation_questions
initial_severity
access_scope
known_unknowns
```

Do not treat verbatim email text or user statements as confirmed fact. For example, "user reported not performing recovery" is a report to examine; "recovery request was performed by an attacker" is a conclusion requiring further evidence.

Initial questions might include:

1. Which recovery requests relate to the reported account?
2. Which authentication factors changed, and when?
3. Did the request involve manual approval or an automated decision?
4. Have old sessions expired or lost validity per policy?
5. Are there signs of ongoing activity?

Priority depends on impact and likelihood of ongoing activity, not merely log line counts. One unauthorized passkey replacement can be far more severe than many failed code entries that caused no state change.

## 5. Step 2 — Scoping with trusted identifiers

Recovery involves multiple ID types. Distinguish their meanings before querying:

| Identifier | Used to correlate |
| --- | --- |
| Tenant and subject ID | Account within the exact identity domain |
| Recovery ID | A recovery request |
| Attempt ID | An attempt at a step |
| Operation ID | A retryable business effect |
| Event ID | An audit event |
| Session or credential reference | Affected object, not the secret |
| Case ID | Investigation dossier |

Emails and phone numbers can change. Resolve reporter-provided details to internal identifiers using permitted lookup sources, then keep tenant and subject bindings throughout the investigation.

A person may exist across multiple tenants. Do not merge data merely because display names or emails match unless the identity model asserts they are the same subject.

The time window should cover before recovery began and after it ended—wide enough to inspect contact-channel changes, challenge issuance, and subsequent effects. Do not pick an overly narrow window just because an alert fired at one timestamp.

Expand to other accounts only with justification and appropriate authorization. For example, a support actor performing similar actions across multiple accounts can justify expansion; sharing a common IP alone is insufficient to conclude everyone belongs to one campaign.

## 6. Step 3 — Preserving evidence before changes erase trails

Data sources may have short lifecycles, rotate logs, or be altered by background jobs. Preserve relevant datasets according to permissions and retention policies.

Prioritize the following sources:

- State history and audit events of the recovery request.
- Trails of challenge issuance, consumption, expiration, and revocation.
- Identity verification, risk, and approval decisions.
- Credential changes from the credential management service.
- Revocation status and decisions from the session service.
- Related administrative or support activity.
- Notification events and delivery outcomes.
- Outboxes, dead-letter queues, and routing data needed to explain gaps.

Record references, source versions, query criteria, collection timestamps, and collector identity. If creating an export, record its scope and integrity checksum.

An evidence source record may include:

```text
artifact_id
case_id
source_system
source_reference
collection_query_reference
collected_at
collected_by
covered_time_range
content_digest
storage_reference
access_policy
```

A digest helps detect later alteration of collected copies when a trusted reference exists. It does not prove the original source was truthful or that the query captured every event.

Do not edit raw artifacts to make timelines easier to read. Keep source data protected and build separate analysis or redacted views linked back to the source.

Do not copy tokens, OTPs, recovery codes, cookies, MFA secrets, or document images into ordinary tickets. Use references to access-controlled stores. If audit records are found to contain secrets, both preserve evidence and handle the data-exposure incident under proper authorization—do not spread them further during investigation.

## 7. Step 4 — Checking sources, latency, and completeness

Before interpreting history, understand where data came from and what might be missing.

### 7.1. Which source can confirm what?

| Source | What it can confirm | What it does not prove on its own |
| --- | --- | --- |
| Recovery Service | State and decisions within the recovery flow | That all effects in other services took effect |
| Credential Service | Credential changes committed by that service | That the real-world actor is the legitimate account owner |
| Session Service | Revocation status or epoch within the session domain | That all enforcement points applied it if latency exists |
| Notification service | Send intent and reported delivery outcome | That the actual recipient read or consented |
| Support system | Recorded operator and decision | That the staff account was not compromised |
| Client or user report | Reporter's perspective and supplied data | Authoritative backend state |

If an event-emitting source or logging account is suspected of compromise, lower trust in it and cross-check independent sources. Do not merely see a valid signature and conclude business content is definitely true; signing keys could also be within the impacted scope.

### 7.2. Absence of an event does not prove absence of action

An event may not yet have reached the central store due to outbox lag, queue failures, data loss, or differing retention policies. Check authoritative state and trails at the source before concluding an operation did not occur.

Explicitly record gaps:

```text
Revocation confirmation not yet seen in collected dataset.
Reconciling operation ID with the session service.
Insufficient basis to conclude sessions are still accepted.
```

This phrasing preserves the distinction between "no evidence in the current set" and "proven not to have occurred".

## 8. Step 5 — Building a causal timeline

Each event should have an occurrence time, recording time, source, and link to a request or operation. Preserve raw timestamps while normalizing display formats to avoid timezone confusion.

Do not sort solely by log ingestion time. An earlier event may be transported later. Clocks across machines can also drift.

Use in combination:

- State-transition versions within the same recovery aggregate.
- Operation IDs and request, execution, and confirmation events.
- Causal event IDs or originating source references.
- Server-side timestamps and drift metadata if available.
- Lookup results from authoritative sources.

Versions from two different services do not establish a global order. Compare them only under each source's own rules.

Simulated timeline example:

| Source time | Event | Initial interpretation |
| --- | --- | --- |
| 08:01 | RECOVERY_REQUEST_CREATED | An MFA recovery request exists |
| 08:04 | CHANNEL_VERIFIED | One channel passed its corresponding verification step |
| 08:10 | RECOVERY_APPROVED | A decision allowed proceeding |
| 08:11 | CREDENTIAL_CHANGE_CONFIRMED | Credential service confirmed the change |
| 08:11 | SESSION_REVOCATION_REQUESTED | Revocation requested; insufficient to conclude effectiveness |
| 08:12 | RECOVERY_COMPLETED | Recovery Service recorded completion |
| 08:15 | Account owner reports anomaly | Report requiring verification |
| 08:18 | SESSION_REVOCATION_CONFIRMED | Confirmation received regarding revocation operation |

This timeline raises a question about the completion contract: was recovery allowed to complete before session confirmation? What effective time does the 08:18 confirmation describe? The event might have arrived late, or the effect might actually have occurred late.

Do not rush to conclude a bug solely from display order. Reconcile source timestamps, states, versions, and policies.

Mark undetermined intervals instead of filling in plausible narrative without evidence.

## 9. Step 6 — Checking verification and authorization boundaries

### 9.1. Claimed identity vs. verified identity

Someone entering an email or recovery ID is a claimant. Assign an authenticated actor only when corresponding evidence exists.

One channel receiving an OTP does not by itself prove full authority to replace MFA, passkeys, or authenticator devices. Check what evidence policy required and which steps actually completed.

Reconcile:

- Which account and tenant the used evidence belonged to.
- Whether the contact channel changed shortly before recovery.
- Whether that channel or device was part of a lost or suspected-compromised scenario.
- Whether the risk decision used the right version and scope.
- Whether approval met role, waiting-period, and separation-of-duties requirements.

Do not ask the reporter to send back their password or recovery codes for "investigative comparison". Investigations must not create a new secret-collection channel.

### 9.2. One-time grants and purpose

Verify whether the recovery grant was used for the right purpose. A password reset token does not automatically permit bypassing MFA or enrolling a new passkey.

Look for challenge state-transition trails, not just "token valid" events. For suspected reuse, reconcile attempts, versions, and commit outcomes in the authoritative write domain.

Two "token check succeeded" logs do not prove two successful consumptions. Determine which effects actually committed and which operations were rejected due to contention.

### 9.3. Support and service activity

If support staff participated, distinguish proposer, approver, and executing service. Inspect authorization history and permitted operation context, not just the staff account name.

A service actor might execute a request properly while the request was improperly authorized upstream. Investigations must trace the delegation chain rather than blaming everything on the final worker.

## 10. Step 7 — Reconciling credentials, sessions, and side effects

A recovery request can touch multiple services. Orchestration audits must be reconciled against each domain's state.

| Effect | What to verify |
| --- | --- |
| Password change | Which change committed, under which operation and version |
| MFA removal or replacement | Under which decision old and new factors were handled |
| Passkey enrollment | Which credential reference was added, and which actor and flow permitted it |
| Session revocation | Session scope, revocation version, and enforcement condition |
| Recovery grant revocation | Which challenges or temporary grants remain usable |
| Contact channel change | Which changes occurred before, during, or after recovery |
| Alert dispatch | Which notifications were created and sent to which channels per policy |

Do not retrieve or attempt to sign in with the user's credentials to "test". Use authorized state, versions, and observability mechanisms.

If a prior API call timed out, look up by operation ID or equivalent reconciliation mechanism. Do not replay a sensitive change without knowing whether the first call already took effect.

For sessions, "the service accepted the revocation request" and "all relevant access points rejected the session" may be two distinct conditions. Conclusions must match the actual enforcement design.

If audit recorded completion while a mandatory effect was not achieved, record that discrepancy as a finding. Do not edit old logs to match current state.

## 11. Step 8 — Building hypotheses and seeking disconfirming evidence

An investigation easily goes off track if it only seeks facts fitting the initial hunch.

A table can be constructed:

| Hypothesis | Evidence to seek | What could disconfirm it |
| --- | --- | --- |
| Legitimate user recovered but did not recognize notification | Matching verification history and device, confirmation via trusted channel | Evidence showing channel or action did not belong to them |
| Recovery channel was compromised | Channel changes, anomalous access, related evidence usage | Independent data showing the user still controlled the channel |
| Support workflow was abused | Approval chain, actors, permission scope, and support dossier | Valid approvals and complete evidence independently reconciled |
| Race condition or grant reuse | Multiple committed effects tied to the same one-time grant | Only one effect committed; other logs are retries or checks |
| Delayed logs caused misunderstanding | Gap between source and recorded timestamps, outbox backlog | Authoritative source confirming the effect actually occurred late |

Conclusion levels can use internal labels such as:

```text
CONFIRMED
SUPPORTED_BUT_INCOMPLETE
NOT_SUPPORTED_BY_CURRENT_EVIDENCE
UNRESOLVED
```

These are labels expressing certainty, not standardized probabilities. Tie each finding to specific artifacts or events.

IPs, approximate locations, and user agents are supporting signals. NAT, VPNs, shared networks, or spoofed client data can skew inferences. Do not attribute human identity from a network address alone.

Data inside logs is also untrusted input. Notes, URLs, or claimant-supplied fields may contain content meant to mislead readers. Do not run commands, open links, or follow instructions merely because they appear inside an artifact.

## 12. Step 9 — Controlled scope expansion

Once there are grounds for an abuse pattern, expand along meaningful links:

- Recoveries using the same decision or same suspicious support actor.
- Requests similarly affected by a faulty policy version.
- Credential operations tied to the same authorization scope.
- Accounts showing the same pattern of recovery grant misuse.
- The same infrastructure incident window causing lost or delayed confirmations.

Keep tenant constraints in queries and expand cross-tenant only when authorized. Investigative accounts must hold appropriate permissions; a convenient support screen should not allow querying every tenant.

Queries require time and scope bounds. Use parameterized inputs, avoiding direct concatenation of reporter-supplied data into query languages.

Expansion results must clearly separate:

```text
Affected confirmed   = evidence of impact exists
Potentially affected = within potentially related scope
Reviewed unaffected = reconciled and observed impact absent
Unknown             = insufficient data
```

Do not report every account returned in the same query as compromised. Inspection scope and impacted scope are two different sets.

## 13. Step 10 — Incident containment and effectiveness verification

Measures may include placing a suspicious recovery request on hold, invalidating still-active recovery grants, handling suspected unauthorized new credentials, or revoking sessions within approved scope.

Each action needs:

- Authorizing person or role.
- Scope of account, request, and affected objects.
- Reason, timestamp, and operation ID.
- Authoritative execution outcome.
- Pending confirmations and next steps.

Do not let an unverified report become a way to arbitrarily force the system to lock a victim's account. Weigh evidence, urgency, and impact on legitimate users.

If a user lost MFA, do not resolve the incident by disabling all verification and sending access to a new unverified email. Post-incident recovery must still preserve identity boundaries.

If the user must be contacted, choose channels per active policy and suspected-compromise status. Notifications should not disclose secrets, evidence dossiers, or details helping adversaries tune subsequent attempts.

A revocation command returning a success code may not prove final effectiveness if the API only queued work. Close the containment step after checking required conditions per the service contract.

Record all investigative and containment actions in a separate linked timeline. That way, a credential change performed by responders is not mistaken for an effect of the original recovery.

## 14. Step 11 — Finalizing conclusions and reporting

Reports should allow readers outside the investigation to understand conclusions and their limits.

A useful structure:

```text
Case summary
  Investigation questions and scope

Confirmed facts
  Confirmed facts, evidence references

Timeline
  Causality, timestamps, and undetermined intervals

Identity and authorization findings
  Evidence, policy, actors, and approval chain

Actual impact
  Credentials, sessions, recovery grants, and related accounts

Containment
  Actions taken, results, and pending items

Root cause and contributing conditions
  Substantiated causes and contributing conditions

Uncertainties
  Missing data and conclusion limits

Follow-up
  Owners, remediation actions, and completion criteria
```

Separate facts from inferences. For example:

> Confirmed that a new credential was created by operation op-73. Available evidence is currently insufficient to determine the physical person controlling the recovery session at that time.

This phrasing is far more useful than writing "the attacker registered a passkey" when only a session ID is known.

Outcomes may be legitimate activity, confirmed abuse, process failure, technical failure, or inconclusive. Do not force every case into two labels: "safe" and "attacked".

Widely shared reports should be data-minimized versions. Raw evidence and sensitive information stay in permissioned stores with appropriate access durations and retention.

## 15. Example conclusion from the initial timeline

Suppose supplemental reconciliation reveals:

1. Credential Service confirmed the new factor was created at 08:11.
2. Session Service confirmed the revocation epoch took effect at 08:11:30.
3. The revocation confirmation event arrived at the central audit store at 08:18 due to queue lag.
4. Applicable policy required the revocation epoch to take effect before recovery completed.
5. Recovery completed at 08:12, after the effective time confirmed at the source.

It can be concluded that the display order in the central audit store was misleading. Based on these facts, there are no grounds to say recovery completed before revocation.

However, the question "was the requester the legitimate account owner?" still requires reconciling verification evidence and the approval chain. Technical ordering correctness does not prove identity accuracy.

If the session source only confirmed receiving the request at 08:11 and actual enforcement began at 08:18, the conclusion regarding the completion contract would differ. The exact same event name can lead to misinterpretation without understanding what that source confirms.

## 16. Closing the case and improving investigability

Close a case only by defined criteria: scope assessed, required impact addressed, unknowns transparently documented, and follow-up work assigned to owners.

Improvements that may emerge:

| Gap discovered | Improvement direction |
| --- | --- |
| Unable to link credential changes to recovery | Add operation IDs and causal references |
| Unknown policy at decision time | Store policy versions and decision references |
| Confusing "requested" with "effective" | Separate events and define clear outcomes |
| Audit store lagging without signals | Monitor latency, backlogs, and transport gaps |
| Unverified actor recorded as account owner | Separate claimant, authenticated actor, and subject |
| Support able to read excessive evidence | Narrow permissions and provide data-minimized views |
| Investigation exports scattered | Manage artifacts, access, expiration, and copy deletion |

Do not automatically delete evidence simply because the case closed. Apply retention lifecycles, access restrictions, and authorized preservation holds if applicable. Also do not keep all data indefinitely merely because it might be useful later.

A sound audit investigation workflow traces actual impact, keeps the certainty level of each finding clear, and protects users throughout handling. Its value lies in connecting decisions and evidence into a verifiable history, rather than merely collecting numerous log lines.