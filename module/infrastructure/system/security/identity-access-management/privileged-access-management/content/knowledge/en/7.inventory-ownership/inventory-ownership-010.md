# Creation Date and Expiration Date in PAM Inventory

## 1. Why Do These Two Timestamps Matter?

In a Privileged Access Management (PAM) inventory, **creation date** helps establish an object's origin and age; **expiration date** helps determine when an object or access capability is no longer permitted to continue under policy.

These two fields support inventorying administrative accounts, service accounts, credentials, JIT grants, and access sessions into sensitive infrastructure. They also help owning teams plan reviews, extensions, rotations, revocations, and evidence retention.

However, an inventory row bearing an expiration date does not automatically guarantee target-side access was blocked on time. To govern lifecycles effectively, you must know which object a timestamp belongs to, which source provided it, and what the corresponding enforcement mechanism is.

Example:

~~~text
Account svc-pay-deploy:
  created at identity source: 2025-05-08
  first discovered: 2026-11-26
  current credential issued: 2026-11-25
  current job grant expires: 2026-11-26 at 10:15 +07:00
~~~

These are four distinct timestamps. Replacing account creation date with discovery date erases the account's true age. Using grant expiration as credential expiration can cause misunderstandings about whether the credential remains usable in other contexts.

Learning objectives:

1. Record the exact semantics of each timestamp field in inventory.
2. Distinguish account, credential, privilege, and session lifecycles.
3. Standardize timezones, expiration boundaries, and undetermined data.
4. Organize alerts, extensions, and expiration handling with accountable owners.
5. Prove revocation via execution status and evidence across relevant systems.

## 2. Creation Date of Which Object?

### 2.1. Account Creation Date

account_created_at is when the account was created in the authoritative identity management source or resource, if the source provides that info.

Renaming an account does not necessarily create a new account. Conversely, deleting and recreating an account with the same name can create a distinct object with a different identifier and creation date.

Therefore, always bind timestamps to stable identifiers and sources:

~~~text
account_reference = authority_namespace + immutable_account_id
~~~

If a source lacks a suitable immutable identifier, establish alternative identification mechanisms and document limitations. Do not merge two accounts solely based on name and matching creation dates.

### 2.2. Credential or Credential Version Creation Date

credential_issued_at or credential_version_created_at describes a specific credential or version. This timestamp can change upon each issuance or rotation while the account creation date stays constant.

For example, a two-year-old service account may be using a credential issued yesterday. Account age does not reflect current credential age.

Also distinguish when a credential was issued from when a secret record was created in a vault. Importing an old credential into a vault does not make that credential new.

### 2.3. Discovery Date and Inventory Entry Date

| Field | Meaning |
|---|---|
| first_discovered_at | First time the discovery system observed the object |
| inventory_record_created_at | When the record was created in the inventory store |
| imported_at | When data was imported from another source |
| last_observed_at | Most recent observation of the object during a specific collection run |
| last_confirmed_at | Most recent verification of information per applicable process |

These timestamps are useful for data quality, yet do not replace account_created_at.

A successful scan also does not confirm every attribute. Reading only account name and status should not update last_confirmed_at for an expiration date that was neither read nor verified.

### 2.4. Owner Accountability Start Date

ownership_valid_from describes when a group or role accepted responsibility. It is not the account creation date.

During service handovers, an account may keep its identifier and history while a new owner assumes responsibility from a different timestamp. Preserve history so you know who was accountable when an event occurred.

## 3. Expiration Date of Which Object?

### 3.1. Account Expiration

account_expires_at is the milestone ending an account's usage lifecycle per source or defined policy.

Behavior at that milestone depends on the platform and enforcement mechanism: it may block new authentications, require status updates, or need a separate management task. Do not assume all open sessions terminate automatically.

A contractor account may have an end date tied to a contract. A long-lived service account may have no account expiration date yet still require an owner, reviews, and credentials with appropriate lifecycles.

### 3.2. Credential Expiration

credential_expires_at is when a credential or version is no longer accepted by its corresponding mechanism.

Examples include time-limited tokens, certificates, or passwords subject to platform validity rules. Not every credential type has automatic expiration mechanisms.

If a static key has no source-side expiration, record that fact explicitly. You can set a policy-driven replacement or retirement date, while distinguishing a governance deadline from a source-enforced cutoff.

### 3.3. Privilege, Activation Eligibility, and Session Expiration

| Milestone | Question Answered |
|---|---|
| eligibility_expires_at | Until when does the subject remain eligible to activate privileges? |
| activation_window_ends_at | Until when can an authorization decision be used to start? |
| grant_expires_at | Until when do granted privileges remain active? |
| session_expires_at | When must the session terminate or lose access by design? |
| idle_timeout | After how much defined inactivity is the session handled? |

An approval valid until 11:00 does not necessarily mean a session opened at 10:59 can run forever. Policy must define session duration and how it combines with activation windows.

Idle timeout does not replace an absolute deadline. Relying solely on activity allows a session with steady traffic to outlive the approved need.

### 3.4. Review Dates, Rotation Dates, and Evidence Retention Deadlines

The following milestones must also be managed, though they are not privilege expirations:

- next_access_review_at: when privilege needs must be re-reviewed.
- rotation_due_at: deadline for executing rotation per policy.
- ownership_review_due_at: deadline for re-confirming accountability.
- evidence_retention_until: evidence retention milestone per applicable requirements.

An overdue review does not prove an account was disabled. Reaching a rotation due date does not prove the old credential stopped working. Privilege expiration also does not mean related logs can be deleted immediately.

## 4. One Object Has Multiple Lifecycle Clocks

This can be visualized as:

~~~mermaid
flowchart LR
    A["Account: creation date and lifecycle"] --> C["Credential: issuance, rotation, expiration"]
    A --> E["Eligibility and privilege grant decision"]
    E --> G["Grant: start and expiration"]
    G --> S["Session or job: start and end"]
    A --> O["Ownership: accountability timestamps"]
    C --> I["Inventory and evidence"]
    G --> I
    S --> I
    O --> I
~~~

Lifecycles are related yet distinct. Extending an account does not automatically extend tokens. Rotating a password does not necessarily invalidate an already issued token. Closing a session does not automatically undo changes made during it.

For a new operation, the system must check relevant constraints simultaneously. If one mandatory constraint has expired, another constraint still being valid does not make the operation permitted.

Conceptually, this can be expressed as:

~~~text
New operation is permitted when:
  appropriate identity
  AND accepted authentication mechanism
  AND privileges and applicable conditions remain valid
  AND valid session or job context
  AND no relevant policy blocks the operation.
~~~

This is not a universal evaluator for every platform. Map checks onto actual enforcement points and identify states cached inside sessions or tokens.

## 5. Representing Time Unambiguously

### 5.1. Retain Timezones or Normalize to UTC

Data representing exact instants should include an offset or UTC representation. For example, both values below denote the exact same instant:

~~~text
2026-11-26T17:00:00+07:00
2026-11-26T10:00:00Z
~~~

Normalize to UTC for comparisons while retaining original values and interpretations for audits. In user interfaces, display timezones clearly so owners do not misread expiration hours.

Do not compare timestamp strings with different offsets lexicographically. Parse using a unified format before comparing instants.

### 5.2. Dates Without Times Need a Rule

"Expires on 26/11/2026" does not answer whether privileges end at the start of that day or after that day ends, nor in which timezone.

If policy specifies "usable through the end of the 26th in +07:00," an exclusive end boundary can be expressed as:

~~~text
expires_at = 2026-11-27T00:00:00+07:00
           = 2026-11-26T17:00:00Z
~~~

Under this rule, privileges are usable before expires_at; at exact expires_at, validity has ended.

This interpretation choice must be published and mapped accurately to sources. Do not arbitrarily tack on 23:59:59 or guess timezones for manually entered dates.

### 5.3. Use Validity Intervals with Explicit Boundaries

An easy-to-handle model is the half-open interval:

~~~text
[valid_from, expires_at)

Temporally valid when:
  valid_from <= now AND now < expires_at
~~~

The start boundary is inclusive; the end boundary is exclusive. This rule defines exact behavior at expiration, though it only works if applied consistently across control points.

Do not add hidden grace periods. If a mechanism includes clock skew tolerance, document which checks use it, which component manages it, and its bounds.

### 5.4. Duration vs. Calendar Days Differ

"Every 24 hours" and "at the start of the next local day" are two different rules. In environments with seasonal offset changes, a calendar day does not always equal a fixed duration.

Record explicitly whether policy uses a duration or calendar rule, the timezone used for calculation, and recalculation triggers. Avoid mixing both methods when computing rotation deadlines or account extensions.

### 5.5. Clocks Must Be Trustworthy

Authorization decision points must use authoritatively managed time sources rather than trusting arbitrary client-supplied timestamps.

Clock skew can end privileges early or prolong them unexpectedly. Monitor drift, synchronization methods, and behavior when time trustworthiness drops.

For measuring duration within a single process, appropriate elapsed-time clocks avoid impacts from system clock adjustments. However, absolute deadlines across distributed systems still require synchronized time references and reconciliation; never replace audit timestamps with local counters.

## 6. No Value Does Not Mean No Expiration

### 6.1. Distinguishing States

| State | Meaning | How to Manage |
|---|---|---|
| finite | Has a defined expiration milestone | Store value, source, and enforcement mechanism |
| no_expiry_configured | Verified that the source configures no expiration for the object | Evaluate policy compliance and whether an exception is needed |
| unknown | Unknown due to missing or failing data | Track gaps and re-verify |
| unsupported | Source does not supply or support required mechanism | Use compensating controls and document limits |
| not_applicable | Field has no meaning for the object type under review | Record rationale instead of leaving arbitrarily blank |

This is an illustrative data model. If a system uses different values, preserve these distinct meanings.

An account verified to have no source-side expiry may be an accepted design or a gap requiring remediation. Technical state and risk-acceptance decisions are two separate pieces of information.

### 6.2. Do Not Replace Missing Data with Fake Dates

Avoid these practices to make fields look "complete":

- Setting creation date to inventory import date when source cannot be read.
- Setting a far-future expiration date to represent unknown.
- Setting an epoch start date as default creation date.
- Turning empty strings into "never expires."
- Keeping an old expiration date while displaying it as verified in a new scan.

If creation date is unknown, store unknown with rationale. You may still use first_discovered_at for tracking, provided it is displayed with accurate semantics.

### 6.3. Special Values Must Be Decoded Per Source

One source may use numbers, strings, or sentinel values to represent no expiration, unset, or other states. Do not apply one source's decoding logic to another source solely because data types match.

Adapters should retain raw values, decoding rules, and normalized outputs. If a value is unrecognized, flag an error or unknown instead of converting it into a plausible-looking timestamp.

## 7. Provenance-Backed Data Model

### 7.1. A Timestamp Requires Evidence

| Attribute | Role |
|---|---|
| object_reference | Identifier of the object the timestamp belongs to |
| field_semantics | Account creation, credential expiry, or governance deadline |
| normalized_value | Normalized value for processing |
| raw_source_value | Original value protected appropriately for cross-checking |
| source_system | Authoritative or derived source |
| source_observed_at | When the attribute was read |
| derivation | Calculation method if not read directly from source |
| policy_reference | Relevant policy version |
| verification_status | Verification level and remaining gaps |

Not every system needs to store all fields in the same record. Evidence can live via references, provided how the conclusion was produced remains reproducible.

### 7.2. Example Account Record

The sample below only illustrates inventory design, not a configuration directly loadable into a product:

~~~json
{
  "account_reference": {
    "source": "identity-prod",
    "object_id": "account-temp-42"
  },
  "account_created_at": {
    "value": "2026-11-20T02:00:00Z",
    "source_field": "source_account_creation_time",
    "observed_at": "2026-11-26T02:00:00Z",
    "verification_status": "verified"
  },
  "first_discovered_at": "2026-11-21T02:00:00Z",
  "inventory_record_created_at": "2026-11-21T02:01:00Z",
  "account_expiry": {
    "kind": "finite",
    "value": "2026-11-30T10:00:00Z",
    "authority": "identity-prod",
    "enforcement_mode": "source_control",
    "observed_at": "2026-11-26T02:00:00Z"
  },
  "ownership_reference": "owner-team-infrastructure",
  "next_access_review_at": "2026-11-28T02:00:00Z",
  "policy_reference": "temporary-privileged-account/revision-4"
}
~~~

Credential and grant attributes should be stored under their own identifiers rather than cramming every milestone into account_expiry. One account may have multiple concurrent credentials and grants, each with different deadlines.

enforcement_mode describes the expected or verified mechanism per source data. It does not prove the account was already blocked at a future milestone; execution evidence is needed when that milestone arrives.

### 7.3. Policy-Derived Deadlines

If a source does not supply an expiration date and inventory computes it from rules, preserve provenance:

~~~text
Derived value:
  rotation_due_at = credential_last_changed_at + policy_interval

Must retain:
  credential_id or version_id,
  baseline timestamp used,
  duration or calendar rule,
  policy_version,
  computed_at,
  source data limitations.
~~~

Do not use account_created_at instead of credential_last_changed_at if the two milestones have different meanings. Without knowing the baseline timestamp, the calculated deadline lacks reliability.

When policies change, deadlines may need recalculation. Recalculation must distinguish a rule change from an actual rotation; never emit a "credential was rotated" event simply because the due date moved.

## 8. Organizing Handling Before and at Expiration

### 8.1. Before Deadline: Assignment and Preparation

For a critical milestone, identify:

- Owner confirming continued need and privilege scope.
- Technical team applying changes on target resources or identity sources.
- Credential operations team handling issuance, rotation, or revocation per duties.
- Party responsible for tracking outcomes and exceptions.
- Consumers, jobs, or services potentially affected.

Multiple pre-deadline reminders can be configured, such as 14 days, 7 days, and 1 day in an illustrative policy. These numbers are not mandatory recommendations; select based on actual turnaround times and sensitivity.

Alerts must specify the exact object and required action. "Account expiring soon" differs from "credential needs rotation" or "session grant ending soon."

### 8.2. Extension Is a Lifecycle Change

An extension requires rationale, scope, new deadline, authorized principal, and decision evidence per applicable workflow.

Do not auto-extend indefinitely simply because the account shows activity or nobody responded. Activity proves usage, not that privileges remain appropriate.

When extending:

1. Confirm exact object and milestone being modified.
2. Evaluate business need, owner, and privilege scope.
3. Determine whether related limits need separate updates.
4. Apply at the authoritative source.
5. Read back to verify the new deadline was saved.
6. Retain history of old deadline, new deadline, rationale, and decision.

Extending an account must not silently extend open grants. Extending a grant also does not automatically issue new credentials, unless the mechanism is explicitly designed to perform both steps.

### 8.3. At Expiration: Distinguish Time and Enforcement

State layers can be tracked separately:

~~~text
Time state:
  not_started / within_validity / expired / unknown

Enforcement state:
  not_required_yet / pending / requested / applied / failed / unknown

Verification state:
  not_verified / verified_for_declared_scope / incomplete
~~~

For example, a time state of expired with an enforcement state of failed indicates the deadline passed while handling failed. Never collapse into a single "expired" label and assume controls succeeded.

If the platform enforces expiration automatically, still verify how far that enforcement reaches: new logins, new requests, open sessions, or running jobs. Collect evidence matching that scope.

### 8.4. Revoking Privileges and Cleaning Up Effects

When validity ends, depending on object and design, you may need to:

- Block issuance or usage of new grants.
- Prevent new authentications or requests.
- Terminate or constrain related sessions.
- Revoke credentials or replace disclosed ones.
- Disable temporary accounts per supported mechanisms.
- Handle running jobs, child processes, or temporary resources.
- Check for other remaining privilege paths.

Closing a session does not automatically delete newly created keys inside the session. Account expiration does not automatically roll back modified configs. Cleanup of persistent effects must be designed with an accountable party.

### 8.5. When Running Operations Cross the Deadline

A long query, backup, or deployment job may start before expiration and continue past it. Define clearly:

- Block starting operations if remaining time is insufficient?
- Cancel in-flight operations, allow bounded completion, or transition to different monitoring?
- Who holds authority to decide exceptions?
- What evidence confirms actual behavior?

Do not treat disconnecting a client as proof that target-side processes stopped. For tasks needing safe completion, design privileges and lifecycles for those tasks upfront instead of leaving privileged sessions open indefinitely.

## 9. End-to-End Example: Deployment Account and Per-Job Grant

### 9.1. Scenario Milestones

Suppose account svc-pay-deploy has the following data:

| Object or Event | Timestamp |
|---|---|
| Account created at source | 2025-05-08T09:00:00+07:00 |
| First discovered by inventory | 2026-11-26T08:00:00+07:00 |
| Credential version cred-v17 issued | 2026-11-26T08:30:00+07:00 |
| cred-v17 expires per source | 2026-11-26T11:00:00+07:00 |
| Grant gr-job-62 starts | 2026-11-26T10:00:00+07:00 |
| gr-job-62 expires | 2026-11-26T10:15:00+07:00 |
| Job completes | 2026-11-26T10:08:00+07:00 |

The account creation date is the 2025 timestamp. The 2026 discovery date and cred-v17 issuance do not alter that milestone.

### 9.2. What Does the Earlier Milestone Mean?

In this example's design, all job actions must pass through the grant enforcement point. The grant ends when the job finishes or at the deadline, whichever occurs first.

Thus, after 10:08, the job may no longer use gr-job-62, even though cred-v17 has not reached 11:00. If enforcement points only check credentials and ignore grants, job privileges could persist longer than intended.

However, do not conclude from this that cred-v17 expired or was revoked across all other paths. Determine credential usage scope, constraints, and whether it can be reused for other tasks.

If the requirement is a single-job credential, design a dedicated credential and corresponding lifecycle. If the platform lacks that constraint, document the limitation and apply appropriate compensating controls.

### 9.3. Expected Event Timeline

~~~text
10:00  Authenticate workload; open grant for task scope.
10:04  Execute permitted deployment actions.
10:08  Job completes; grant transitions to unusable state.
10:08+ Enforcement point blocks new requests under ended grant.
10:09  System confirms privilege cleanup within designed scope.
10:15  Attempt to reuse gr-job-62 remains denied.
11:00  cred-v17 reaches credential's own expiration milestone.
~~~

Timestamps reflect an operational example, not latency guarantees of any product. In practice, measure state propagation latency to enforcement points and address breaches of targets.

### 9.4. If the Job Needs More Time

A job unfinished at 10:14 does not gain automatic extension rights. A workflow-compliant decision with a new deadline and evidence is required.

If not extended in time, job behavior at 10:15 must follow agreed design: halt new actions, cancel, or handle in-flight tasks per task type. Never silently bypass expiration checks to avoid deployment errors.

After extension, verify which grants remain valid and which credentials retain sufficient lifetime. A grant extended past 11:00 may require another credential or authentication method, rather than merely editing a field in inventory.

## 10. Collecting and Reconciling Time Data

### 10.1. Which Source Is Authoritative?

| Attribute | Source to Reconcile |
|---|---|
| Account creation and expiry | Identity source or account-managing resource |
| Credential lifetime | Issuing source or related auth mechanism |
| Policy-based rotation due date | Policy and verified baseline timestamp |
| Grant duration | Grant-issuing and management system |
| Session state | Access gateway, target resource, or session management system |
| Owner handover timestamp | Authoritative ownership decisions and records |

One source may be reliable for one attribute without being reliable for all attributes. Manual inventory fields do not override identity source states without an explicit decision.

### 10.2. Reconciling Without Losing History

If inventory records expiration on Nov 30 while the source records Nov 28:

1. Verify both values describe the same object and deadline type.
2. Check timezones, date boundaries, and conversion methods.
3. Cross-check the most recent change decision.
4. Preserve both observed values and sources while resolving the conflict.
5. Confirm the authoritative current value and update with history.

Do not use a "pick the later value" rule to avoid disruption. Nor use "newest read wins" if that source lacks authority over the attribute in question.

### 10.3. Pseudocode for Normalizing an Attribute

~~~text
normalize_expiry(source_record, adapter_rules):
    raw = source_record.expiry_value
    meaning = adapter_rules.interpret(raw)

    if meaning == UNKNOWN_OR_INVALID:
        return {
            kind: UNKNOWN,
            raw_reference,
            reason,
            observed_at
        }

    if meaning == NO_EXPIRY_CONFIGURED:
        return {
            kind: NO_EXPIRY_CONFIGURED,
            source_reference,
            observed_at
        }

    parsed = parse_using_declared_format_and_timezone(raw)

    if parsed is ambiguous or missing_required_timezone:
        return unresolved_time_value(raw, reason)

    return {
        kind: FINITE,
        value_utc: parsed.instant_utc,
        original_representation: raw,
        source_reference,
        observed_at,
        conversion_rule_version
    }
~~~

This snippet is a processing model, not executable code. Adapter rules must be defined per source; invalid data must be preserved for remediation rather than converted into a fake deadline.

## 11. Operational Risks and Handling

### 11.1. Inventory Deadline Differs from Source Deadline

Editing only inventory without updating enforcement sources can display privileges as expired while the resource still accepts access.

Maintain references to enforcement mechanisms, task states, and read-back results. If the source cannot be updated, preserve an explicit incomplete state and temporary containment per design.

Do not mark applied simply because a request entered a queue. Requested, applied, and verified are distinct evidence levels.

### 11.2. Tokens or Sessions Retaining Stale State

Some mechanisms evaluate validity at authentication or token-issuance time. Subsequent account deadline or policy changes do not guarantee active tokens, connections, and running processes pick up changes immediately.

Identify:

- Which points re-evaluate on every operation.
- Which points rely on self-contained claims or caches.
- How to revoke or terminate within supported scope.
- Maximum lag before stale state ceases to be accepted.
- Handling steps when targets are not met.

Do not describe revocation as instantaneous if propagation lag or uncontrolled usage paths remain.

### 11.3. Certificate Expiration and Open Connections

Certificate validity may be checked at specific protocol phases. An earlier authenticated connection does not necessarily close just because the certificate reached expiration.

If business requirements demand zero operations after a deadline, session limits or privilege checks are needed beyond setting certificate lifetimes alone. Actual behavior must be verified across components on the access path.

### 11.4. Unreachable Source or Enforcement System

An expiration-handling job can fail due to unavailable identity sources, network errors, or missing connector rights. Systems must log failures, retry per rules, and escalate when needed.

Never extend deadlines automatically to turn processing failures into compliant states. If controlled exceptions are required, record the decision, scope, and exception end milestone separately.

For high-risk privileges, local enforcement with known deadlines can reduce reliance on central tasks. However, actual assurance depends on execution capabilities and operational models.

### 11.5. Long-Lived Accounts Without Source Expiry

Lacking an account expiry does not always mean misconfiguration. Some service identities tie lifecycles to long-running services.

Control via clear purpose, owner, least privilege, credential management, reviews, and retirement procedures when services decommission. If policy requires an exception, keep decision references and exception review deadlines.

An account expiry exception does not waive rotation, time-bound grants, or session tracking if those requirements still apply.

### 11.6. Old Accounts Are Not Necessarily Forgotten Accounts

High account age is merely a signal to review. A long-standing account may serve stable work; a newly created account may already hold overly broad privileges.

Combine age with owner, purpose, privileges, credential state, and usage evidence. Missing last_used_at or zero activity in one log source is insufficient to conclude an account is unused.

## 12. Evidence for Auditing

A useful evidence chain can include:

~~~text
Account identifier and source creation date
  → lifecycle or deadline decision
  → related credentials/grants/sessions
  → pre-deadline alerts and actions
  → extension or termination decision
  → execution results at source and resource
  → exceptions or incomplete items
~~~

For each deadline change, retain:

| Item | Purpose |
|---|---|
| Old and new values | Know how the deadline changed |
| Object and deadline type | Avoid mixing accounts, credentials, and grants |
| Executing user or workload | Identify the acting principal |
| Authorized decision-maker | Trace decision authority when needed |
| Rationale and references | Explain why change was needed |
| Decision, application, and observation times | Separate intent from actual state |
| Read-back or evaluation outcomes | Prove change reached exact targets |
| Verification scope and limits | Avoid claiming beyond evidence |

If data arrives late, retain both event timestamp and recording timestamp. Never rewrite history to hide periods when privileges ran overdue.

Evidence never needs to contain credential values. Use credential or version identifiers, log references, and protected trails for linking.

Evidence retention policies must be managed separately. An expired account or credential does not permit immediately deleting records needed for investigation and audit.

## 13. Data Quality and Enforcement Effectiveness Metrics

| Metric | Meaning |
|---|---|
| % of objects with verified source creation date | Measures provenance quality, excluding import dates as substitutes |
| Distribution of finite, no_expiry_configured, unknown, unsupported | Clarifies deadline posture instead of lumping all nulls |
| Count of overdue objects with unconfirmed enforcement | Tracks actual control gaps |
| Lag from deadline to blocking within defined scope | Evaluates expiration handling effectiveness |
| Extension count and duration | Helps spot temporary rights frequently dragged out |
| Count of credentials overdue for rotation | Tracks credential lifecycle work separately |
| Count of timezone errors or unparseable values | Evaluates adapter quality |
| Count of applied decisions not yet reconciled | Separates task completion from verified evidence |

Define denominators, start points, and end points when measuring. For example, an API accepting a revocation call is insufficient to count all resources as having stopped accepting privileges.

Do not exclude sources lacking expiry support from reports without disclosure. Also do not merge "verified no expiry configured" with "unknown" to inflate completion rates.

Prioritize remediation by impact: accounts with broad privileges, exportable credentials, sensitive infrastructure, or grants usable past deadlines typically warrant review before low-impact metadata issues.

## 14. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Creation date equals discovery date | Distorts account age and provenance | Separate source timestamps from observation timestamps |
| Using account age as password age | Misjudges credential lifecycle | Track credentials or versions separately |
| Omitting timezones | Expires early or late unexpectedly | Normalize instants and preserve interpretation |
| Ambiguous end-date interpretation | Boundary bugs at date cutoffs | Publish cutoff hour, timezone, and exclusive bounds |
| Null interpreted as never expires | Hides missing data | Use typed states and reasons |
| Extending one layer assumed to extend all | Grants or credentials still misalign | Cross-check each related lifecycle |
| Inventory expiration assumed to block access | Actual privileges may remain usable | Track enforcement and verify at control points |
| Assuming rotation invalidates all old tokens | Misses persistent access paths | Determine revocation mechanics per credential type |
| Access error treated as lost privileges | Wrong conclusions from network/service outages | Rely on privilege-evaluation evidence |
| Auto-extending to avoid ops errors | Temporary rights become standing | Keep explicit decisions, rationale, and end milestones |

## 15. Applied Exercise

A support account has the following data:

~~~text
account_created_at:        2026-10-01T09:00:00+07:00
first_discovered_at:       2026-11-20T10:00:00+07:00
inventory_created_at:      2026-11-20T10:02:00+07:00

Request content:           usable through 26/11/2026 in +07:00
Agreed rule:               end boundary is start of next day, exclusive

credential_expires_at:    2026-11-27T02:00:00+07:00
grant_expires_at:         2026-11-26T23:30:00+07:00
Session opened at:        2026-11-26T23:00:00+07:00
~~~

Answer:

1. Is the account creation date 20/11?
2. To what instant should account_expires_at be normalized?
3. At 23:45 on 26/11, is the unexpired credential enough to keep using the grant?
4. When account expiration arrives, what must be known about the open session?
5. If the system cannot read expiry for another credential, what state should be recorded?
6. If extending until the next morning is needed, which time layers must be examined separately?

Analysis guidance:

- Account creation date is 01/10; 20/11 is the observation and record-creation timestamp.
- Per agreed rules, account expiration is 2026-11-27T00:00:00+07:00, equivalent to 2026-11-26T17:00:00Z.
- At 23:45, the grant has expired; an active credential does not automatically restore the grant.
- Determine handling mechanics for open sessions, requests, and in-flight operations, plus execution evidence.
- Unreadable data should be represented as unknown or a specific error state, never assumed non-expiring.
- Extending requires inspecting account, credential, grant, session, and related conditions; any change requires the right source and scope.

You can extend the exercise with a task running past 23:30. Describe safe handling, who is accountable, and what evidence confirms it rather than merely closing the access window.

## 16. Takeaways

Creation dates establish an object's origin; expiration dates bound a specific lifecycle. Accounts, credentials, grants, sessions, and ownership have distinct milestones that must be linked via identifiers and evidence.

In PAM, time management matters when milestones are accurately understood, originate from appropriate sources, and bind to enforcement mechanisms. A passed deadline is only a temporal state; whether privileges were blocked or effects cleaned up must be verified separately.
