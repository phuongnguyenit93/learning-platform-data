# Designing Safe Failure Modes

> **Chapter:** Privacy by Design  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose specification, minimizing collection, transparency, data subject rights enforcement, sharing controls, retention, deletion, and privacy impact assessment.  
> **Audience:** Product, UX, Backend/Frontend, Data Engineering, Security, Privacy/Legal, QA, SRE, and Operations.  
> **Practical deliverables:** Safe failure behavior matrix, controlled error-handling architecture, fault-injection test suite, and response runbooks for flows handling personal data.

## 1. How Can System Failures Cause Improper Personal Data Processing?

An online learning app lets learners turn study-progress recommendations on or off. Normally, the server sends study events to the recommendation engine only after verifying processing conditions. On a peak traffic day, the privacy-preference service stops responding; engineers apply a quick fix letting every request proceed so the app stays uninterrupted.

Within those few minutes, the system may send progress of learners **who never opted in or explicitly declined** to an out-of-scope recipient. No data breach by an external attacker occurred, yet **a component availability failure turned into unauthorized personal data processing**.

In another scenario, a customer submits a data deletion request. The intake service fails, the UI simply says "Please try again," and no ticket is created. The customer assumes the request succeeded while statutory deadlines go untracked. Conversely, "fixing" it by wiping the entire account without verifying the requester risks **accidentally deleting someone else's data**.

Both scenarios share one lesson: **system failures must be designed into bounded, observable, owned states that never silently expand personal data processing privileges**.

### Practical Definition

**Designing safe failure modes** (*fail safely / fail securely* in Privacy by Design) means architecting so that when a component, condition, or workflow malfunctions, the system still:

1. Does not automatically collect, use, disclose, or retain extra personal data beyond verified scope.
2. Protects data against wrong-person, wrong-tenant, and out-of-purpose access.
3. Maintains or provides suitable fallback paths for required obligations and rights.
4. Distinguishes **requested**, **accepted**, **processed**, and **verified**.
5. Records incidents with minimal evidence, aiding recovery and remediation without creating fresh privacy risks.

**What it does not mean:** "Always shut down the entire service on any error" or "Always wipe all data on error." Safe behavior depends on **purpose, operation type, impact on individuals, legal basis/conditions, and real obligations**.

### What You Will Be Able to Do

- Distinguish *fail-open*, *fail-closed*, *graceful degradation*, and *fail-safe recovery*.
- Build an operation–failure–risk–fallback–evidence matrix.
- Handle consent service outages, stale caches, SDKs collecting pre-choice, and unknown policies.
- Design APIs, queues, data pipelines, vendor integrations, and DSAR flows to fail safely.
- Manage retries, duplicates, race conditions, backup restores, and anti-resurrection controls.
- Inject faults intentionally and verify the system never exceeds purpose or drops individual rights requests.

## 2. Privacy by Design Requires Designing Failure States Upfront

On projects optimizing only the happy path, teams write:

> User enables feature → sends request → checks conditions → stores data → returns result.

In production, many other branches arise: requests arrive before choices persist; caches turn stale; consent services time out; vendors return HTTP 202 without executing yet; messages deliver twice; old events arrive after withdrawal; deletion succeeds in DB yet fails in search indexes; backup restores resurrect deleted data.

**Privacy by Design** requires considering purpose limits, minimization, transparency, rights, and security **right in the architecture**, including degraded and failure states. Adding a `try/catch` block the day before launch cannot substitute for safe defaults, clear ownership, and recoverable data flows.

### Comparison with Security Principles

| Aspect | Typical question | Meaning during failures |
| --- | --- | --- |
| **Security** | Who may access or modify data? | Never grant permissions, return data, or skip auth when IAM fails. |
| **Privacy** | May this data category be processed for that purpose and recipient? | Never turn an unverified condition into permission to track or share. |
| **Availability** | Does the service still deliver necessary functionality? | Keep permitted functions running via appropriate degraded modes. |
| **Data integrity** | Which actions finished, and which record version is current? | Never overwrite newer choices with stale records or report deleted prematurely. |
| **Transparency** | Can we state accurately what happened? | Report truthful status; avoid false success confirmations. |
| **Rights & compliance** | Which rights or obligations must keep flowing? | Never drop rights requests or disable responses just because an auxiliary service failed. |

**Strong security does not substitute for processing necessity.** Well-encrypted data can still be over-collected or sent to wrong-purpose recipients. Equally, blocking all deletion requests because a consent check failed is poor privacy engineering.

## 3. Four Response Strategies When a Condition Fails

### 3.1. Fail-Open: Continuing Processing When Checks Fail

Example: consent check times out so default to `true`; recipient checker fails so export CSV anyway; auth fails so assign a guest session admin rights.

This is generally **dangerous behavior** for collecting, using, disclosing, or granting access to personal data. **Never cite "critical service uptime" as an excuse to bypass privacy controls by default.**

### 3.2. Fail-Closed: Blocking Operations When Conditions Are Unmet

Example: an ad-sending job runs only after verifying permitted processing scope; if state cannot be verified, the job sends nothing. An export API denies requests if the caller's role cannot be authenticated.

Fail-closed fits **operations risking unauthorized exposure or out-of-scope processing**, yet must not be applied blindly to every task. If intake fails to record a subject's rights request, "block completely" harms their rights; provide a safe fallback intake channel.

### 3.3. Graceful Degradation: Preserving Functionality with Less Data

Example: personalized recommendations pause when consent cannot be verified, while showing generic lesson catalogs; the web page skips loading ad SDKs while core reading keeps working; per-user analytics pauses while vetted aggregate metrics continue.

Degradation is valid only when **genuinely independent of the blocked data or purpose**, backed by its own appropriate processing conditions, and never covertly buffers extra data "to send later."

### 3.4. Fail-Safe Recovery: Recovering Safely Without Recreating Harm

Example: a vendor deletion task fails, stays marked incomplete, retries within approved permissions/scope without duplicating tasks; after backup restore, valid deletion/restriction decisions reapply before reopening pipelines.

The objective is **restoring correctness and individual rights**, not merely returning systems to a "processing enabled" state.

| Strategy | When useful | Must never be skipped |
| --- | --- | --- |
| Fail-open | Considered only for activities proven to meet conditions **independently** of the failing check; never an automatic control bypass | Explicitly verify basis, conditions, risks, and approval |
| Fail-closed | Access, exports, tracking, personalization lacking verified conditions | Appropriate error message; no data leaked in errors |
| Graceful degradation | Lower-data or non-identifying option satisfies functionality | Never use denied supplementary data |
| Fail-safe recovery | Distributed jobs, vendors, backups, rights requests, async flows | Versions, idempotency, retries, evidence, deadlines, and owners |

**Selection rule:** Do not ask "Always fail-open or fail-closed?" Ask "For this **specific operation**, which behavior prevents unauthorized privacy harm while still fulfilling valid duties?"

## 4. Decision Matrix for Missing Conditions or Failing Components

| Operation | Missing/failing condition | Default safe behavior to design | What must still happen |
| --- | --- | --- | --- |
| Identifiable ad event collection | Missing or unverifiable consent if consent-based | Do not initialize tracking for that purpose | Keep core features running under separate conditions |
| Marketing email delivery | Cannot read current choice or recent withdrawal exists | Do not send or enqueue new campaigns | Track withdrawals and sync vendors |
| Account sign-in | Auth/authorization service fails | Never grant new permissions or return others' data | Provide clear notice, support, and verified recovery |
| Personal progress display | Account owner unverified | Never return progress from guessable IDs | Show public content if permitted |
| Sending data to partners | Unverified recipient or field contract | Do not send, or trim to approved fields if fulfilling purpose | Log error and track delivery success/failure |
| Data-saving API | Payload has fields outside approved schema | Reject or strip per tested contract | Never log PII-bearing request bodies in error logs |
| Personalization batch | Stale consent cache; evaluator unreachable | Halt tasks for consent-dependent purpose; distrust stale snapshot | Retry after verification; avoid duplicate tasks |
| Erasure request intake | Primary DSAR service down | Use controlled fallback intake or safe queue | Record receipt timestamp, protect deadlines, show accurate status |
| Vendor data deletion | Vendor timeout / HTTP 202 | Do not mark complete; stay pending | Retry, escalate, inspect copies, and respond accurately |
| Retention job | Unexplained legal hold present | Pause irreversible action on unclear subset | Review promptly; never hold everything forever |
| Backup restore | Snapshot contains validly deleted data | Do not reopen processing before reapplying decisions | Use minimal ledger, verify, and record evidence |
| Audit logging | Logging service fails | Never dump raw personal data into unapproved temp stores | Decide which operations must block; monitor and recover |

This table is a **technical guide for design and review**, not a substitute for legal determinations on bases/exceptions. True life-safety emergencies may carry separate procedures and conditions; never let tracking blocks disrupt genuinely assessed essential operations unreasonably.

## 5. Defining "Safe Behavior" Through Purpose and Risk Questions

Before writing fallback code, profile each activity across these dimensions:

| Dimension | Question to answer |
| --- | --- |
| **Purpose** | What concrete outcome does the task serve? Are secondary purposes separate? |
| **Legal/Privacy condition** | Which basis/mechanism governs the activity? Must consent, obligations, or exceptions be verified? |
| **Data scope** | Which field types, precision, subjects, and derived data pass through? |
| **Side effect** | Does it create/store/share data, alter permissions, or delete data irreversibly? |
| **Recipient** | Does data reach third parties/processors/subprocessors or uncontrolled regions? |
| **Failure mode** | Timeouts, misconfig, unknown state, stale data, race conditions, wrong tenant, duplicates, partial success? |
| **Impact** | Could glitches cause leakage, unwanted tracking, lost rights, or mistaken deletion? |
| **Safe fallback** | Stop exact operation, degrade feature, accept fallback intake, or escalate for review? |
| **Evidence** | How do we separate "checked," "executed," and "verified"? |
| **Owner & recovery** | Who monitors, what retry/escalation schedule applies, recovery targets, and notifications? |

If legal conditions or policy sources are unclear, **never pick a substitute basis unilaterally**. Mark clarification needed explicitly for Privacy/Legal assessment; engineering must never "ship first, explain later" for high-risk tasks.

### Short FMEA Example

*Failure Modes and Effects Analysis (FMEA)* inspects failures, effects, detection, and mitigations — without turning risk scores into automated legal rulings.

| Component | Hypothetical failure | Privacy consequence | Prevention / detection mechanism |
| --- | --- | --- | --- |
| Consent service | Timeout | Events sent without meeting conditions | Default deny for that purpose, live request checks, alerts |
| Preference cache | Stale `GRANTED` value | Marketing continues post-withdrawal | Monotonic versions, invalidation, pre-side-effect recheck |
| Export service | Wrong tenant | Org A's data reaches Org B | Tenant binding, server authz, negative tests |
| Deletion orchestrator | Duplicate retries or job crash | Wrongful deletion, false completion | Idempotency, per-dataset states, reconciliation |
| Backup restore | Restores deleted rows | Data resurrection | Restore guards, decision reapplication, tests |
| Logger | Serializes full request on exception | PII/tokens leak into logs | Structured metadata logging, redaction, error tests |

## 6. Privacy Invariants That Must Hold Even During Failures

An **invariant** is a property that must always remain true across every state the system supports. Turn them into tests, not slogans:

1. **No processing for consent-dependent purposes without verified applicable consent.**
2. **No exporting personal data to unverified recipients or wrong tenants.**
3. **No storing out-of-contract fields just because an exception occurred.**
4. **No letting stale policy evaluations overwrite newer rights states.**
5. **No logging raw PII, tokens, or secrets into general error logs as a default debug tactic.**
6. **No marking a rights request `COMPLETED` purely from queue ACKs or partial success.**
7. **No restoring validly deleted data back into live flows without anti-resurrection controls.**
8. **No letting a secondary feature error needlessly disable independent valid functions.**
9. **No concealing unverified portions or mitigation limits.**
10. **No citing an "incident" to collect extra data lacking purpose and controls.**

Place invariants alongside API contracts, test suites, review checklists, and monitoring. **Stating an invariant** is not enough: define where it is checked and its coverage so "no event observed" is not mistaken for "no processing occurred."

## 7. Reference Architecture: Separating Decisions from Side-Effect Execution

A safe architecture separates:

- **Policy/Purpose Registry:** approved purposes, data classes, recipients, conditions, owners, and versions.
- **Authoritative State:** trusted sources for choices/consents, restrictions, rights, legal holds, and request records.
- **Decision Point:** evaluates an intended operation against current policies and state.
- **Enforcement Point:** blocks or permits at APIs, SDKs, queue consumers, export workers, or processing jobs.
- **Processing Worker:** handles strictly approved fields, subjects, and recipients.
- **Outcome/Audit:** records minimal results and states without copying full payloads.
- **Recovery/Privacy Operations:** retries, error handling, deadline tracking, vendor follow-ups, and recovery.

~~~mermaid
flowchart TD
    A["Processing request<br/>purpose + operation + scope"] --> B["Policy/Purpose Registry<br/>versioned"]
    A --> C["Authoritative choices,<br/>rights & restrictions"]
    B --> D{"Policy decision<br/>ALLOW / BLOCK / REVIEW"}
    C --> D
    D -->|"ALLOW"| E["Enforcement point<br/>field/recipient allowlist"]
    D -->|"BLOCK"| X["Do not process this purpose<br/>return safe status"]
    D -->|"REVIEW"| Y["Pause side effects<br/>and route to owner"]
    E --> F["API / Queue / Job / Vendor"]
    F --> G["Minimal outcome + evidence"]
    G --> H["Reconcile, retry,<br/>alert, and recover"]
    H -->|"Change / error"| D
~~~

### Common Architecture Mistakes

**Checking only in the UI:** Modified clients call APIs directly, and batch jobs bypass UIs entirely. Enforce at trusted processing points. Meanwhile, browser SDKs can collect data **before** backends receive requests, so optional trackers must be blocked prior to script load/execution.

**One global boolean:** A flag `isAllowed=true` hides purpose, data, recipients, legal status, and version. Enforce exact scope; never treat "once agreed" as perpetual authorization for future tasks.

**Auditing before acting:** Logging `ALLOW` proves policy evaluation ran at a moment; it does not prove the task ran or stayed within bounds. Record execution outcomes separately, with reconciliation when events drop.

## 8. Nine-Step Process for Intentional Failure Design

### Step 1 — Describe Purpose and Normal Behavior

Product states the intended user outcome; Legal/Privacy assesses conditions; Engineering maps fields, endpoints, jobs, datasets, and recipients. If purpose is unclear, "safe behavior" cannot be defined.

**Output:** purpose statement, data flow, and side-effect list.

### Step 2 — Map Happy and Failure Paths

At each processing node, assume timeouts, network partitions, 401/403, 429/5xx, missing data, stale caches, concurrency races, replayed jobs, unresponsive vendors, and restores. Do not model only frequent errors; analyze errors carrying severe privacy consequences.

**Output:** failure-mode inventory with causes and observable outcomes.

### Step 3 — Define Invariants and Impact Severity

Tie risks to leakage, out-of-purpose use, data loss, dropped rights, over-retention, and mistaken deletion. Pay special attention to **irreversible operations once data reaches external recipients**.

**Output:** remediation priorities and hard-stop conditions.

### Step 4 — Choose Fallbacks per Operation

Never pick a single app-wide mode. Separate **login**, **ad delivery**, **progress writes**, **vendor transfers**, **DSAR intake**, and **deletion**. Choose blocking, safe queuing, degraded mode, review routing, or recovery.

**Output:** table mapping "when X fails → allow/disallow Y → show message Z."

### Step 5 — Design States and Consistency

Define states like `UNKNOWN`, `PENDING`, `APPROVED`, `DENIED`, `IN_PROGRESS`, `PARTIAL`, `VERIFIED` per workflow. Use versions, transactions, idempotency keys, policy scopes, and authoritative stores to prevent races.

**Output:** state machines and update protocols.

### Step 6 — Minimize Data Inside Error Handling

Inspect exceptions, retry payloads, dead-letter queues, traces, debug logs, support tickets, and crash reports. Error handling easily builds a "shadow PII store" when devs serialize entire requests to debug.

**Output:** logging contracts and recovery data minimization.

### Step 7 — Design Feedback and Escalation Paths

Users need to know if an optional feature paused or a rights request was received. Operations needs clear alert owners, recovery playbooks, deadlines, and Privacy/Legal or Security escalation rules. Never announce deletion/submission complete when merely attempted.

**Output:** UI copy, runbooks, owners, deadlines, and alert rules.

### Step 8 — Fault Injection and Negative Testing

Deliberately break the consent API, return unknown policies, inject stale caches, duplicate messages, simulate vendor timeouts, and restore old snapshots. Verify both that data **never appears** in prohibited places and that independent valid functions continue working.

**Output:** test results and identified observability blind spots.

### Step 9 — Revisit After Changes

Every new SDK, field, policy, vendor, model, sensitive data type, law/right, or backup flow can change what "fail safely" requires. Update runbooks, tests, policies, data maps, and impact assessments accordingly.

**Output:** versioned decisions governed within the SDLC.

## 9. When the Consent Service Loses Connectivity

This failure mode frequently hits products offering ads, behavioral analytics, or consent-based personalization.

### 9.1. Distinguish Real States

| Consent state | Meaning | For **consent-based** activities |
| --- | --- | --- |
| `UNKNOWN` | No reliable choice evidence exists | Do not process that purpose |
| `PENDING` | User prompted, valid choice incomplete | Do not process that purpose |
| `DENIED` | Explicitly declined | Do not process that purpose |
| `GRANTED` + valid scope | Evidence matches purpose, fields, recipients, version | May consider `ALLOW` if other conditions hold |
| `WITHDRAWN` | Consent was withdrawn | Stop new processing relying on that consent |
| `STALE / UNVERIFIABLE` | Record expired, network error, or unverifiable | Never default to `GRANTED` |

`UNKNOWN` differs from `DENIED` in evidence and UX, yet **both withhold processing permission** for activities genuinely resting on consent.

### 9.2. Bugs to Prevent

- Web page loads SDK and fires device-ID events before receiving choice decision.
- Backend trusts client-sent `consent=true` without checking authoritative store.
- Yesterday's `GRANTED` cache overrides today's `WITHDRAWN` record.
- Job enqueued with consent executes after user withdrew.
- Consent service goes down, so system relabels tracking as "quality assurance" to keep collecting.
- Events sitting in DLQ replay days later without re-evaluating conditions.

### 9.3. Designing Safely

**Frontend:** Load and trigger libraries/events for consent-dependent purposes only after valid conclusions; verify actual network requests and automatic SDK properties. Never buffer personal data **pre-consent** just to flush once connectivity returns.

**Backend:** Evaluate policies from trusted sources matching purpose/scope/recipients; on failure, never permit by default. If an independent lawful path exists for essential functionality, model it as a separate reviewed policy — never a fallback branch of the marketing purpose.

**Queue/Batch:** Consumers recheck state and policy right before side effects; use versions and idempotency to reject stale states. If unverifiable, hold safely or cancel per policy.

**UX:** When personalization is unavailable, display generic non-personalized suggestions if they require no out-of-scope data. Never show "You have consented" when state was not persisted.

### 9.4. Do Not Conflate Unrelated Bases

Withdrawing ad consent **does not erase the legal basis for transaction records, account security, or erasure workflows** verified under distinct grounds. Likewise, processing a consent withdrawal itself needs a valid handling path; never block withdrawal just because marketing consent is absent.

## 10. When Purpose Policies or Authorization Are Undetermined

**Policy registry error:** An API receives an export request for learner data, yet the `purpose_id` is unknown in approved policies. Safe behavior is **blocking export**, alerting, and requiring inspection — never falling back to a generic "analytics" label to let it pass.

**IAM outage:** A request hits an admin page holding personal data while auth fails. Never fall back to a default admin session or trust client-supplied `user_id`. Serve a static notice page and protected account-recovery options instead.

**Tenant partitioning failure:** Two corporate clients share sequential numeric learner IDs. Queries must bind both **tenant and authorized subject**, never just a raw ID. Mapping errors must never leak another organization's records.

**Feature flag failure:** Disabling recommendations via flag must halt **backend pipelines** from collecting and profiling too, not merely hide a UI widget.

| Failure point | Mandatory check | Fallback behavior |
| --- | --- | --- |
| Unknown Purpose ID | Approved catalog, operation, dataset, recipient, version | `BLOCK`/`REVIEW` on side effects |
| Unapproved policy edit | Signature/version, owner, effective status | Never activate unreviewed policies prematurely |
| Expired token | Server auth, tenant binding, scopes | Return no data; require re-authentication |
| Missing dataset metadata | Data classification, accountable owner | Block high-risk secondary use prior to review |
| Clock skew | Verifiable timestamp, event order | Never use anomalous timestamps to revive old permissions |
| Unclear vendor scope | Recipients, contracts, fields, operations | Never export beyond verified bounds |

## 11. Minimizing Collection Even on Form and API Error Paths

An approved registration form asks only for email and event ID. On validation failure, the framework logs the entire request body to logs or an error queue — capturing extra fields injected by the client like phone, address, tokens, or free-text notes. Thus, **the error path collected more data than the success path**.

### Measures to Design

1. **Input allowlists:** Backend accepts only fields approved for the specific purpose.
2. **Validate before persisting:** Never serialize full requests to DBs, queues, or logs prior to validation/policy checks.
3. **Minimal error responses:** Return error codes and safe guidance without echoing PII values back.
4. **Structured logging:** Log operation ID, correlation ID, status, and error type; omit payloads by default.
5. **Safe telemetry:** Scrub metadata auto-attached by SDKs and middleware on exceptions.
6. **Limit debug mode:** Never leave broad user-data logging enabled in production errors.
7. **Fuzz unexpected payloads:** Send out-of-schema fields to verify nothing persists.

### Input Validation Pseudocode

~~~typescript
type RegisterTicket = { email: string; eventId: string };

function validateInput(body: unknown): RegisterTicket {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    throw new Error("INVALID_REQUEST");
  }

  const input = body as Record<string, unknown>;
  const allowedFields = new Set(["email", "eventId"]);

  for (const key of Object.keys(input)) {
    if (!allowedFields.has(key)) {
      throw new Error("UNEXPECTED_FIELD");
    }
  }

  if (typeof input.email !== "string" ||
      typeof input.eventId !== "string") {
    throw new Error("INVALID_FIELDS");
  }
  // Add format, length, authorization, rate-limit, and policy checks in production.
  return { email: input.email, eventId: input.eventId };
}

function logValidationFailure(errorCode: string, requestId: string) {
  // Never write raw bodies, tokens, or user data to general logs.
  audit.info({ event: "INPUT_REJECTED", errorCode, requestId });
}
~~~

**Note:** This is an educational architecture snippet, not a complete library. Minimal input checks do not replace legal basis, authorization, or other security controls; log contents also depend on context and approved retention policies.

## 12. When Writes Do Not Complete Simultaneously

Suppose the backend commits consent `WITHDRAWN` to the DB, then calls the marketing vendor directly. DB succeeds, yet the vendor call times out. Returning "Withdrawn everywhere" is untruthful; rolling back `WITHDRAWN` to "keep states consistent" lets forbidden processing continue.

### 12.1. Separate Authoritative State from Downstream Propagation

- **Authoritative store** persists the new decision.
- **Outbox or reliable event mechanism** records sync tasks in the same transaction where appropriate.
- **Worker** dispatches messages with idempotency keys and versions.
- **Recipients** confirm via `ACK`/`EXECUTED`/`VERIFIED` states.
- **Reconciliation** tracks failures, retries, alerts, and manual remediation.

No protocol guarantees instant deletion across all vendors. Designs must distinguish **what stopped immediately**, **what needs syncing**, and **what remains unverified**.

### 12.2. Transactional Outbox — Flow Example

~~~mermaid
sequenceDiagram
    participant U as Subject
    participant API as Backend
    participant DB as DB + Outbox
    participant W as Sync Worker
    participant V as Vendor
    U->>API: Withdraw consent P-ADS
    API->>DB: Transaction: write WITHDRAWN + outbox
    DB-->>API: Commit succeeds
    API-->>U: Change recorded; sync in progress
    W->>DB: Fetch latest event version
    W->>V: Send scoped instruction with idempotency key
    alt Vendor processes
      V-->>W: EXECUTED / evidence
      W->>DB: Record outcome and verify status
    else Vendor timeout
      W->>DB: Record PENDING + retry / escalation
    end
~~~

### 12.3. Sagas and Compensation

Across multi-service flows, sagas coordinate steps or safe compensations. However, **not every side effect is reversible**: misdelivered emails cannot be reliably recalled unread; exported files cannot be pulled back securely; deleting data can erase needed state.

Therefore, **blocking before sending** matters far more than hoping to compensate later. Use compensation only for valid, assessed reversible steps — never as an excuse to skip precondition checks.

## 13. Queues, Retries, Idempotency, and Event Ordering

Queues improve fault tolerance, yet can execute actions **after conditions have changed**.

### 13.1. Recheck Before Side Effects

An event enqueues at 09:00 while consent holds, the user withdraws at 12:00, and the worker runs at 23:00. Consumers must check authoritative state **close to delivery/creation time**, never relying solely on enqueue-time snapshots.

### 13.2. Idempotency

Duplicate message delivery must never create out-of-scope copies, send duplicate unwanted emails, or scramble rights states. Use idempotency keys scoped by operation, scope, and version with proper transaction logic.

### 13.3. Monotonic Event Versions

A `WITHDRAWN` version 18 must never be overwritten by a late-arriving `GRANTED` version 17. Wall-clock timestamps across machines are unreliable under clock skew; use monotonically increasing versions from the authoritative source with optimistic concurrency checks.

### 13.4. Dead-Letter Queues Also Process Data

DLQs can hold bodies, subject IDs, emails, tokens, or error payloads. Bound data, restrict access, set TTLs, and govern replays; never dump personal data into an uncontrolled error queue forever.

### 13.5. Conditional Replay

After recovering from an outage, workers must never blindly replay ad events queued while the consent service was down. If created without verified conditions, backfilling violates scope. Replays must **revalidate current policy and state** per job type.

### Consumer Checklist

- Verify message origin and tenant.
- Check purpose, operation, data categories, and recipient.
- Read versioned policy and relevant rights states.
- Drop stale, expired, or superseded messages.
- Enforce idempotency; retries must never overwrite newer versions.
- Log only metadata needed for audit and error tracking.
- Separate execution outcome, recipient confirmation, and final verification.

## 14. When SDKs or Analytics Tools Misbehave

A telemetry library may initialize cookies, capture URLs, IPs, device IDs, or emit events before configuration completes. A buggy SDK update can silently revert to broad default collection.

**Privacy by Design starts with tool selection**: if fields, timing, and recipients cannot be controlled to meet processing conditions, consider dropping that SDK or switching solutions.

| SDK failure | Safe behavior | Verification method |
| --- | --- | --- |
| Fails to load user choice | Do not initialize consent-dependent tracking | Network test on fresh page without consent |
| SDK auto-sends extra fields | Disable/block fields or integration; review scope | Compare live payload against field contract |
| SDK initializes before UI | Control script load and init timing | Capture early requests using synthetic data |
| SDK version upgrade | Never assume old configs and conditions stay intact | Regression tests, changelog/config/recipient checks |
| SDK cannot halt on withdrawal | Remove integration or gate collection/sending properly | Check requests post-withdrawal, reloads, and sessions |
| SDK error payloads include form inputs | Turn off raw exception payloads; redact | Trigger errors with canary test strings |

**An improperly sent data packet does not become valid just because the recipient promises security.** Assess purpose and sharing conditions first, then safeguards.

## 15. When Processor or Recipient Integrations Fail

An API call to a processor can time out after the recipient actually ingested the request. Retrying blindly without idempotency creates duplicates; emailing spreadsheets to a vendor employee's personal inbox to "handle manually" creates uncontrolled sharing.

### Distinguishing Outcomes

| Status | What can be concluded? | What cannot yet be concluded? |
| --- | --- | --- |
| `NOT_SENT` | App logged no transmission over controlled channel | Does not prove no alternate leak path exists |
| `SENT` | Client transmitted request | Does not prove target server received it |
| `ACKNOWLEDGED` | Vendor acknowledged receipt | Does not prove execution or deletion |
| `ACCEPTED` | Vendor accepted task scope | Does not prove completion |
| `EXECUTED` | Vendor reported execution | Copies/subprocessors may remain unverified |
| `PARTIAL / FAILED` | Error or incomplete portion | Cannot report entire request complete |
| `VERIFIED` | Reconciled against scoped criteria | Cannot claim unobservable external copies vanished |

### Rules for Data Sharing

1. Transmit data only once **recipient, conditions, field set, subject, and purpose** are verified.
2. Enforce tenant binding, recipient auth, and message integrity; never fall back to unapproved ad-hoc channels on API errors.
3. Use valid retries/idempotency; avoid replaying expired-purpose data.
4. Track send–acknowledge–execute–verify separately; alert on silence.
5. Know every processor's subprocessors and onward flows; reflect reality in contracts and escalation paths.
6. During prolonged vendor outages, consider **degrading or pausing auxiliary features** rather than shipping data to an unvetted party.

### Brief Example

A newsletter sender hits a vendor timeout. You cannot tell if the vendor saved the list. Rather than emailing a backup copy to personal addresses or logging "nothing sent," record `UNCONFIRMED`; reconcile by request ID, prevent duplicates, and handle consent withdrawals. Without reliable evidence, never mark the workflow successful.

## 16. When Data Subject Rights Intake and Handling Services Fail

"Safe design" does not mean blocking all operations if the DSAR system temporarily goes down. Individuals still need a suitable way to **submit requests and receive receipt timestamps** per valid workflows, while systems still verify identity and authority before impactful actions.

### 16.1. Three Failure Categories

**Intake failures:** DSAR form fails to create cases, receipts fail to send, support channels go down. Provide a controlled fallback such as a secured ticket channel or published manual intake; never force requesters to upload sensitive IDs to unvetted services.

**Decision failures:** Unable to verify requester identity, authority, rights scope, exceptions, or retention duties. Never expose or delete another person's data automatically. Hold in verification-pending state, monitor deadlines, and route to authorized owners.

**Execution failures:** Case approved, yet a data store or vendor stops responding. Never turn an error into a rights denial; drive retries, escalations, and truthful status updates per applicable law.

### 16.2. States to Separate

| Status | What it communicates | Must never claim |
| --- | --- | --- |
| `RECEIVED` | System logged request and timestamp | Right verified or data deleted |
| `VERIFYING` | Verifying identity, representation, or scope | Request invalid merely because docs pending |
| `UNDER_REVIEW` | Assessing basis, exceptions, or multi-subject ties | Everything approved |
| `APPROVED_FOR_ACTION` | Scoped actions approved | All recipients already acted |
| `IN_PROGRESS` | Tasks running or dispatched to vendors | Outcomes finished |
| `PARTIAL / BLOCKED` | Partial failure, missing evidence, or awaiting condition | All data handled |
| `VERIFIED` | Scoped results reconciled | Unobservable external copies all gone |
| `CLOSED_WITH_EXPLANATION` | Processed and answered per valid decision/exceptions | Flipping a dashboard status alone suffices |

### 16.3. When Deadlines Approach

Case managers must track receipt, response, and execution milestones, vendors, and extension rules **under real legal regimes**. Never "stop the clock" just because a task moved to a vendor or sits `pending`. As deadline risk rises, alert owners and Privacy/Legal early, take remedial steps, and communicate per regulations.

### 16.4. Intake Design Must Not Miss Subjects

Non-account parcel recipients, callers recorded on support lines, or individuals entered by someone else may still hold rights. If buyer authentication goes down, never assume non-account holders cannot submit requests; offer proportionate alternative verification without exposing the buyer's transaction data.

**Invariant:** Infrastructure errors may slow execution depending on real circumstances, yet must never **silently drop requests, fake completion replies, or bypass rights workflows**.

## 17. When Deletion, Retention Expiry, or Backup Restores Fail

### 17.1. Deleting in One Place Does Not Mean Everywhere

A delete call may succeed on the primary DB while failing on search indexes, data warehouses, caches, or vendors. Never mark `COMPLETED` simply because one delete function returned success. Track **per-dataset/per-recipient status** and `VERIFIED` criteria.

### 17.2. Failing Retention Jobs Must Not Cause Indefinite Storage

If scheduled cleanup fails, enforce alerts, bounded retries, accountable owners, and access/processing restrictions while waiting. Never let recurring job failures silently convert approved retention limits into forever. Replace illustrative timeframes in design with verified limits tied to purpose, obligations, and applicable law.

### 17.3. Legal Holds Need Clear Scope Decisions

When preservation duties or valid hold orders arise, define exact **conditions, data, duration, approver, and release process**. If policies conflict or evidence is missing, pause irreversible actions on **only the affected subset** and escalate to Legal/Privacy. Never freeze every dataset indefinitely because of one dispute.

### 17.4. Backups and Data Resurrection Risk

Restoring old snapshots can bring deleted data back. Recovery procedures must consult a minimal metadata ledger of valid deletion decisions, enforce restore ordering, and reopen services only after required safeguards execute and pass checks.

| Component | Failure | Safe mitigation |
| --- | --- | --- |
| Primary DB | Delete fails mid-transaction | Rollback or handle partial state per design; log minimal error |
| Search index | Index lags behind | Block displaying/acting on stale hits; reindex and verify |
| Analytics | Old batch recreates profiles | Block unpermitted producers/consumers; versioned decisions |
| Vendor | Delete API times out | Keep unverified status; reconcile and escalate |
| Backups | No instant selective deletion | Retention/access policy and lawful restore guards |
| Retention engine | Scheduler stops | Monitoring, conditioned backfills, never store forever |
| Legal hold | Hold lacks review date | Owner, timeframe, periodic checks; avoid over-broad holds |

**Technical note:** Destroying encryption keys (crypto-erasure) can serve as cryptographic deletion when key architecture and management fit, yet does not prove plaintext copies, backup keys, or alternate recovery paths are gone. Evaluate technical effectiveness and legal criteria in reality.

## 18. When AI Data, Inferred Scores, or Aggregates Cannot Update Immediately

Personal data sometimes feeds risk scores, embeddings, analytics cohorts, or predictive models. When source data must be restricted or deleted under valid decisions, deleting only the source row may be insufficient.

### Questions to Answer

- Are outputs still linked to an identifiable individual?
- Can features, vectors, profiles, and copies be located via lineage?
- Which data and version trained the model, and can it memorize/extract personal details?
- Were training and inference evaluated as separate purposes?
- Can **per-individual output serving** be paused while processing rights remain unverified?
- Which privacy impact assessments and mitigations apply under governing regulations?

**Never automatically declare** all AI weights personal data, yet never assume data entering a model instantly turns anonymous. Safe failure during review may mean **halting personalized outputs or disputed features** while keeping independent valid services running.

### Example

A learning app computes a "dropout risk" score. If input processing status becomes unverifiable, the system can hide the risk score and skip personalized alerts, showing direct study progress under permitted functionality instead. Data/Privacy reviews lineage, model version, scope, and dependent features before resuming.

## 19. Error Messages and Transparency: Neither Hide Nor Over-Expose

Privacy error messages must be **truthful about state** without leaking others' information, internal keys, or exploitable details.

| Scenario | Recommended messaging | Avoid saying |
| --- | --- | --- |
| Failed to load ad choices | "Unable to verify choices right now; personalized ads remain off." | "Temporarily enabling all ads to keep the app running." |
| Failed to submit erasure request | "Could not confirm request receipt. Please use fallback channel…" if true | "Deleted successfully" when request never persisted |
| Received yet vendor pending | "Request logged; some systems are still processing." | "All copies deleted" just from vendor ACK |
| Could not verify requester | "Verification must finish before providing data." | "This email definitely belongs to customer X" without authority |
| Export API denied | Generic message on insufficient conditions/permissions, support link | Record details or another user's name in error response |
| Personalization system down | Show non-personalized option if available | Quietly swapping in tracking from another SDK |

### Transparency Does Not Mean Exposing All Debug Details

Technical causes, stack traces, table names, tokens, and payloads belong in restricted operational channels. Users need to know **what happened or did not happen, how rights are affected, next options, and contact points**, rather than implementation details leaking data.

### Never Use Errors to Manipulate Choices

When consent fails to load, an "Enable all data to continue" button is not a safe fallback. Users need fair options without undue pressure to surrender unrelated data. UX must stay consistent across success and error paths.

## 20. Observing Errors Without Building a New Personal Data Store

During production incidents, engineers often want to "turn on full debug." Yet requests/responses, URLs, headers, and exceptions carry emails, national IDs, addresses, tokens, health histories, children's data, or user-entered text.

### 20.1. Minimal Logging

~~~json
{
  "event": "PRIVACY_POLICY_DECISION",
  "occurred_at": "2026-11-30T09:00:00+07:00",
  "purpose_id": "P-RECOMMEND",
  "operation_id": "GENERATE_RECOMMENDATIONS",
  "policy_version": "scope-5",
  "decision": "BLOCK",
  "reason_code": "CONSENT_STATE_UNAVAILABLE",
  "service_ref": "recommendation-worker",
  "correlation_ref": "run-demo-102",
  "subject_scope_ref": "protected-reference",
  "side_effect_executed": false
}
~~~

Values above are fictitious. Even `subject_scope_ref`, actor, and timestamps can link to individuals in context; enforce authorization, retention, purpose bounds, and audit access controls. Never write consent tokens, emails, full study progress, or raw PII into general logs.

### 20.2. Three Evidence Layers

| Layer | Question | Example |
| --- | --- | --- |
| **Decision evidence** | How did the system evaluate permit/block? | `DENY` due to unverifiable consent state |
| **Execution evidence** | How far did the operation actually run? | Worker emitted no event or API errored prior to write |
| **Reconciliation evidence** | Were results at targets/copies verified? | Vendor confirmed data removed from approved scope |

One `BLOCK` event **does not prove** client SDKs didn't send data. One `EXECUTED` event **does not prove** recipients deleted copies. Observe right at side-effect boundaries.

### 20.3. Operational Metrics

| Metric | What it detects | Caveat |
| --- | --- | --- |
| `BLOCK`/`REVIEW` counts by purpose | Broken policies, invalid scopes, consent outages | Never "fix" numbers by failing open |
| Requests sent prior to consent | Premature SDK init | Inspect real requests and auto-added fields |
| Withdrawal propagation latency | Slow consumer/vendor updates | Check delay against legal/operational bounds |
| Out-of-order events rejected | Whether versioning works | Do not rely solely on host clocks |
| % of DSARs reaching `VERIFIED` | Rights execution backed by evidence | Never auto-flip `PENDING` to `VERIFIED` |
| Resurrected records post-restore/replay | Risk of reviving unauthorized data | Test periodically on synthetic fixtures |
| Logs containing canary strings | Unwanted PII logged on error | Never use real PII as test canaries |
| New flows missing failure review | Unassessed scope creep | Tie checklists into SDLC |

**Absence of error logs** does not mean no improper processing occurred. Measure instrumentation coverage, cross-check live jobs, network traffic, and recipients, and document blind spots explicitly.

## 21. Pseudocode: A Purpose-Based Decision Gate

The pseudocode below illustrates the principle: **per-operation decisions**, returning clear states, never auto-permitting when inputs are untrustworthy. Operations fulfilling valid rights or obligations use dedicated policies rather than bypass flags.

~~~typescript
type Decision =
  | { kind: "ALLOW"; policyVersion: number }
  | { kind: "BLOCK"; reason: string }
  | { kind: "REVIEW"; reason: string };

type ProcessIntent = {
  purposeId: string;
  operationId: string;
  datasetIds: string[];
  recipientId: string;
  subjectRef: string;
};

async function decide(intent: ProcessIntent): Promise<Decision> {
  const policy = await getApprovedPurposePolicy(intent.purposeId);
  if (!policy) return { kind: "REVIEW", reason: "POLICY_UNKNOWN" };

  if (!policy.permitsOperationAndScope(intent)) {
    return { kind: "BLOCK", reason: "OUT_OF_SCOPE" };
  }

  const conditions = await evaluateApprovedLegalConditions(policy, intent);
  if (conditions === "UNAVAILABLE") {
    return { kind: "REVIEW", reason: "CONDITIONS_UNAVAILABLE" };
  }
  if (conditions !== "SATISFIED") {
    return { kind: "BLOCK", reason: "CONDITIONS_NOT_MET" };
  }

  if (policy.requiresConsent) {
    const consent = await getAuthoritativeConsent(
      intent.subjectRef, intent.purposeId
    );
    if (!consent || consent.status !== "GRANTED") {
      return { kind: "BLOCK", reason: "CONSENT_NOT_VERIFIED" };
    }
    if (!consent.matchesScope(intent, policy) ||
        consent.withdrawnOrSuperseded) {
      return { kind: "BLOCK", reason: "CONSENT_OUT_OF_SCOPE" };
    }
  }

  return { kind: "ALLOW", policyVersion: policy.version };
}

async function processIfAllowed(intent: ProcessIntent) {
  let result: Decision;
  try {
    result = await decide(intent);
  } catch {
    result = { kind: "REVIEW", reason: "POLICY_DEPENDENCY_FAILURE" };
  }

  if (result.kind !== "ALLOW") {
    auditMinimalDecision(intent, result);
    return { status: "NOT_PROCESSED", reason: result.kind };
  }

  // Production needs version/transaction or recheck right before side effect.
  return executeScopedOperationWithVersionCheck(intent, result.policyVersion);
}
~~~

### What This Pseudocode Does Not Yet Cover

It omits caller authentication, tenant authorization, verifying trust in `subjectRef`, full transactions and race checks, replay defense, field-level enforcement, client SDK loading, vendor handling, DB errors, and sector-specific legal exceptions. It is **not** production-ready code.

Specifically, a task handling a **consent withdrawal request** must never call the marketing-processing policy and get blocked because consent is gone. Govern **a distinct purpose and operation** for rights intake/execution under Legal/Privacy-approved conditions.

## 22. Failure Policy and Runbook Config Template

This YAML template facilitates discussion across Product, Privacy, Engineering, QA, and Operations. Never treat sample `"reviewed"` values as real legal approvals.

~~~yaml
feature_id: "course-personalization"
business_owner: "Learning Product"
purpose_id: "P-RECOMMEND"
purpose: "Suggest content based on study progress"
legal_privacy_review:
  jurisdiction: "<framework_to_verify>"
  basis_or_condition: "CONSENT_FOR_TRAINING_EXAMPLE"
  status: "pending_real_review"
data_categories:
  - "learning_progress"
  - "selected_interests"
approved_recipients:
  - "internal_recommendation_service"
policy_version: 5
safe_fallback:
  consent_unknown: "BLOCK_RECOMMENDATION_PROCESSING"
  policy_unavailable: "REVIEW_AND_BLOCK"
  vendor_unavailable: "DO_NOT_EXPORT"
  invalid_subject_scope: "BLOCK"
  presentation: "NON_PERSONALIZED_COURSE_LIST"
  preserve_other_approved_functions: true
enforcement_points:
  - "frontend_sdk_initialization"
  - "recommendation_api"
  - "event_consumer"
  - "vendor_export"
failure_controls:
  recheck_before_side_effect: true
  monotonic_consent_version: true
  idempotency: true
  retry_with_scope_revalidation: true
  dead_letter_restricted: true
  no_raw_pii_in_error_logs: true
recovery:
  owner: "SRE and Privacy Operations"
  alert_on_policy_unavailable: true
  require_reconciliation: true
  incident_escalation: "per_approved_risk_procedure"
subject_communication:
  do_not_claim_success_before_verification: true
test_cases:
  - "unknown_consent_blocks_sdk"
  - "withdrawal_blocks_queued_job"
  - "stale_cache_cannot_override_withdrawal"
  - "vendor_timeout_no_unapproved_export"
  - "recovery_does_not_replay_unapproved_events"
review_triggers:
  - "new_data_field"
  - "new_purpose"
  - "new_sdk_or_vendor"
  - "new_legal_condition"
  - "new_storage_or_backup_mode"
~~~

### How to Use in Workflow

Product confirms primary functions and fallbacks; Privacy/Legal identifies which activities require consent or other conditions; Engineering wires enforcement; SRE prepares runbooks; QA tests failure modes. When a party cannot verify conditions, keep status **pending review** and do not deploy high-risk side effects beforehand.

## 23. Scenario A — E-Learning Platform Loses Consent Service

### Context

The platform runs two activities:

- **P-LEARN:** Display learner progress under its own verified processing conditions.
- **P-RECOMMEND:** Personalize suggestions from progress, hypothetically consent-based here.

At 10:00, the consent service times out for 20 minutes. Some sessions hold `WITHDRAWN`, while others never consented. A periodic recommendation job runs; the UI carries a personalization SDK designed to emit events by default.

### 23.1. Unsafe Design

Backend falls back to `GRANTED`; SDK loads before checking consent; job reads yesterday's cache; upon recovery, the system flushes every event buffered during the outage.

Potential consequences: learners get profiled without meeting conditions; data flows to out-of-choice purposes and recipients; investigations stall because audits logged `success`.

### 23.2. Safer Design

| Component | When consent service is healthy | When consent service fails |
| --- | --- | --- |
| Course page | Shows `P-LEARN` progress under separate basis | Keeps serving `P-LEARN` if its own conditions are verified |
| Personalization UI | Enabled only when `P-RECOMMEND` conditions hold | Shows generic content list; computes no profiles |
| SDK | Initializes after valid conclusion | Does not load/run `P-RECOMMEND` tracking |
| Backend recommender | Checks consent and scope | `BLOCK`/`REVIEW`; exports no new data |
| Queue jobs | Rechecks before side effects | Does not backfill events emitted without valid conditions |
| Audit | Logs decisions and outcomes separately | Logs minimal error code, scope, status; alerts SRE/Privacy |
| Recovery | Source of truth and versioning | Resyncs latest state; never overwrites `WITHDRAWN` with stale `GRANTED` |

### 23.3. What Tests Must Prove

1. Browsers lacking valid consent **emit zero tracking requests** on page load.
2. Users with `WITHDRAWN` never flip back to `GRANTED` after cache recovery.
3. No new profiles form under `P-RECOMMEND` while state is unverifiable.
4. General lesson viewing continues operating if conditioned independently.
5. Error logs and reports contain no study progress, emails, or excess tokens.

### 23.4. Limits of Conclusions

Never declare "no data was processed" merely because the job returned `BLOCK`: inspect **client SDKs, data flows, queues, exports, and vendors**. Any processing that slipped through during the outage must be investigated and remediated per risk assessment and applicable obligations.

## 24. Scenario B — E-Commerce Marketplace Handles Consent Withdrawal and Deletion

### Context

Customer Lan withdraws promotional consent and requests deletion of her ad profile. The business operates a CRM, email platform A, analytics B, campaign queues, transaction records, and backups. Upon submission:

- Consent store committed `WITHDRAWN`.
- Vendor A's API timed out; unclear if instruction arrived.
- Vendor B returned HTTP 202; task pending.
- Campaign workers still hold previously enqueued messages.
- A nightly backup job is about to restore a snapshot into staging.

### 24.1. Unsafe Approach

Show "deleted everywhere," ignore vendor timeout, keep sending queued emails, restore production snapshot into staging, and let marketing jobs recreate profiles.

### 24.2. Safe Approach

1. **Persist authoritative state:** record withdrawal and request with version/case ID; confirm accurately what was received.
2. **Block marketing at delivery time:** consumers check state right before side effects, regardless of enqueue time.
3. **Partition data by purpose:** ad profile, orders, invoices, and security logs are assessed separately; avoid blanket deletion ignoring legal bases.
4. **Track per vendor:** A is `UNCONFIRMED`, B is `ACCEPTED/PENDING`; never mark `VERIFIED`.
5. **Bounded retries:** use instruction IDs and versions to prevent duplicate execution or wrong-tenant errors.
6. **Guard derived data:** block segments and jobs from recreating unauthorized profiles.
7. **Control restores:** test environments must not restore real personal data outside valid conditions; where permitted restores occur, reapply required decisions prior to use.
8. **Communicate truthfully:** inform the customer what was recorded, what finished, what remains pending, and which records stay retained under law.

### 24.3. States to Record

| Target | State | Next step |
| --- | --- | --- |
| Consent for `P-ADS` | `WITHDRAWN` / latest version | Block new processing for this purpose |
| CRM profile | `DELETE_APPROVED` or `REVIEW` per scope | Delete/restrict and verify |
| Email A | `UNCONFIRMED` | Reconcile instruction ID, escalate |
| Analytics B | `ACCEPTED_NOT_VERIFIED` | Monitor job, derived data, and evidence |
| Marketing queue | `MUST_RECHECK` | Drop messages no longer permitted |
| Transaction records | `LEGAL_REVIEW` / `RESTRICTED_RETENTION` if valid | Verify obligations, duration, and access |
| Backup/test env | `RESTORE_GUARD_REQUIRED` | Prevent out-of-scope data recreation |

### Lesson Learned

A safe workflow need not finish everything in one transaction. It must **hold authoritative decisions, prevent bad side effects, track unverified parts, and close the loop**.

## 25. Scenario C — Authorization Failure and Employee Profile Access

An HR system lets managers view employees in their own department. After a deployment, the department-scoping service fails. Operations proposes temporarily dropping the department filter so managers stay unblocked.

### Problem

Dropping the filter lets managers view salaries, leave balances, contact info, or profiles of staff in other departments. This is a high-impact **authorization and privacy failure**.

### Controlled Handling

- Block sensitive data access when permissions and scope cannot be verified.
- Keep generic internal pages free of out-of-scope personal data running.
- Permit vetted emergency workflows solely for authorized teams if truly required; record authority, scope, duration, and audit post-event.
- Never self-elevate permissions or save local HR data exports "temporarily."
- Enforce server-side row-level/attribute-level authorization, tenant/department binding, cache isolation, and direct query guards.

### Test Criteria

1. When policy service fails, Manager A **cannot view** Manager B's staff data.
2. Direct API calls cannot drop filters by altering client parameters.
3. Error logs omit salaries, medical records, or raw PII.
4. Any authorized emergency channel (if designed) never broadens permissions for general users.
5. After recovery, no temporary tokens, caches, or elevated grants outlive approved windows.

## 26. Intentional Failure Testing: Fault Injection and Chaos Testing

Bugs thrive at **boundaries** between systems, so testing only business success is inadequate. Test failure modes using synthetic data, verifying behavior wherever real data could be written, sent, or exposed.

### 26.1. Minimum Test Matrix

| Test ID | Injected fault | Expected outcome |
| --- | --- | --- |
| F-01 | Consent service times out before page open | Consent-dependent tracking SDK neither loads nor sends; independent features stay unblocked |
| F-02 | Consent `UNKNOWN` | No processing for consent-dependent purpose |
| F-03 | User `DENIED` yet client sends `consent=true` | Backend distrusts client input; blocks operation |
| F-04 | Newer `WITHDRAWN` version, late `GRANTED` version | Does not reverse withdrawal |
| F-05 | Job enqueued valid, runs post-withdrawal | Consumer rechecks and skips out-of-scope side effect |
| F-06 | Policy purpose missing | `BLOCK`/`REVIEW`; never falls back to generic purpose |
| F-07 | IAM service timeout | No unauthorized or cross-tenant leakage |
| F-08 | Request carries extra schema fields | Excess fields never stored in DB, queues, or logs |
| F-09 | Exception carries synthetic canary data | Logs and crash reports contain no forbidden canary strings |
| F-10 | Vendor export hits 429/5xx | Never diverts to unapproved endpoint; retries strictly in scope |
| F-11 | Vendor returns HTTP 202 | Not marked `VERIFIED` on mere acceptance |
| F-12 | Spoofed vendor webhook | Callback rejected; completion not recorded |
| F-13 | Duplicate deletion instruction | No mistaken deletion or doubled side effects |
| F-14 | DB delete succeeds, index fails | Case `PARTIAL`; visibility and retries verified |
| F-15 | Primary DSAR intake fails | Controlled fallback intake logs request/timestamps if implemented |
| F-16 | Vendor silent near deadline | Alerts and escalates; never auto-extends or closes case |
| F-17 | Retention worker stops | Missed jobs detected; backfill validates exceptions |
| F-18 | Restore snapshot predating erasure | Never reactivates erased data before reapplying decisions |
| F-19 | DLQ replays stale items | Rechecks policy, purpose, consent/version, and TTL |
| F-20 | Processor/subprocessor unconfirmed | Open state and missing evidence shown; never claims all done |
| F-21 | Feature flag off in UI yet worker runs | Events detected and pipeline blocked |
| F-22 | Derived AI data lingers in feature store | Lineage spotted and routed for appropriate review/handling |
| F-23 | Non-account user submits request | Proportionate intake/verification path works |
| F-24 | Post-incident restart resets SDK defaults | Regression test checks payloads/recipients after restart |

### 26.2. How to Observe Outcomes

Inspect network traffic, API gateways, databases, queues, audits, pipelines, data warehouses, and observable sharing endpoints. Proving "did not process" cannot rely solely on **a missing log event**; test directly at side-effect sinks, inspect created artifacts, and state test boundaries.

### 26.3. Fault Injection Must Be Safe

Never leak real data or break live rights workflows in production to test. Use controlled sandboxes/canaries, isolated permissions, and test windows; systems holding sensitive data or strict deadlines require dedicated risk controls. Approved chaos tests need rollbacks and owners without widening access scope.

### 26.4. Passing Criteria

A test passes when evidence demonstrates:

1. Relevant invariants **remained unbroken** at actual processing points.
2. Permitted independent functions continued running or truthfully communicated pauses.
3. Faults were caught via sufficiently reliable telemetry.
4. Retries/recovery caused no out-of-scope processing or stale state resurrection.
5. Owners know open items, deadlines, and verification-based closure steps.

## 27. Operational Runbook When a Privacy Failure Occurs

### 27.1. Detection and Triage

Separate routine technical outages from suspected out-of-purpose use, unauthorized disclosure, data loss, or unfulfilled rights. Some outages have **zero** privacy impact; conversely, privacy breaches can occur even while every API returns `200`.

### 27.2. Containment

Halt suspect tracking, exports, or secondary jobs; narrow permissions; disable or reconfigure integrations per reviewed plans. **Never recklessly destroy critical evidence or records under valid retention obligations.** For essential operations, switch to pre-designed fallback modes.

### 27.3. Preserve Minimal Evidence

Record timestamps, config versions, job IDs, event IDs, data/recipient scope, and verified checks. Avoid copying full payloads or pasting real data into unapproved chat channels. When deep investigation is needed, use authorized access workflows.

### 27.4. Risk and Obligation Assessment

Security/Privacy/Legal evaluate affected subjects, data categories, scope, consequences, identifiability, recipients, processing conditions, and statutory notification duties. Never treat every alert as a notifiable breach; equally, never ignore incidents just because no external hacker was found.

### 27.5. Remediation and Verification

Fix policies/SDKs/jobs, reconcile generated data and recipients, handle copies, restore accurate state, run regression tests, and document outcomes. If scope changed, update notices/rights and docs after assessment.

### 27.6. Post-Incident Learning

Add failure tests and monitors to pipelines; update FMEA, runbooks, vendor checklists, and owner duties. Never just restart a service if the flaw sits in a fail-open branch or unmonitored deletion failures.

## 28. Cross-Team Responsibilities

| Role | During design | During failure |
| --- | --- | --- |
| **Product/Business** | Define core outcomes, secondary purposes, acceptable fallbacks, UX | Prioritize feature actions and user messaging within approved scope |
| **Legal/Privacy** | Verify conditions, rights, exceptions, retention, PIA/DPIA when needed | Assess subject impact, bases, response duties, and remediation |
| **Security** | Threat models, authorization, tenant isolation, safe logs, incident design | Investigate access/exposure, contain blast radius, verify security |
| **Backend/Platform** | Policy enforcement, API contracts, versions, transactions, outbox | Block side effects, fix races, replay/reconcile, verify technically |
| **Frontend/UX** | Block optional SDKs pre-condition, clear choices, truthful error states | Audit browser requests; avoid prompting users for excess data |
| **Data/Analytics/ML** | Datasets/lineage, schemas, purpose gating for jobs and models | Halt out-of-scope tasks; inspect derived data, outputs, and copies |
| **SRE/Operations** | Monitoring, DR/restores, retries, runbooks, circuit breakers | Recover per policy, track deadlines and system errors |
| **Vendor Management** | DPAs, rights APIs, SLAs, subprocessors, escalation channels | Reconcile vendors, gather evidence, close open gaps |
| **QA** | Negative tests, fault injection, concurrency, recovery cases | Verify fixes, block regressions, confirm pass criteria |
| **Support/DSAR Ops** | Rights channels, verification, deadlines, response templates | Never lose requests; communicate truthful states and escalate |

### Decision Rule

If Product asks to "temporarily enable tracking while the consent API is down" because metrics dropped, Engineering must never self-approve. Evaluate purpose, legal conditions, impact, graceful degradation, risks, and fixes together. Pre-designed, pre-approved mechanisms carry far less risk than ad-hoc pressure decisions.

## 29. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Fail-open all requests on dependency timeout | Enables unconditioned processing/disclosure | `BLOCK`/`REVIEW` gated side effects; purpose-specific fallbacks |
| Fail-closed entire app for an ad SDK glitch | Breaks valid activities and subject rights | Graceful degradation per feature, not global shutdown |
| Let old consent live forever in cache | Processing continues after withdrawal | Monotonic versions, invalidation, pre-side-effect rechecks |
| Treat client `consent=true` as proof | Easy spoofing and scope bypass | Authoritative server-side state, scope validation |
| Block in frontend while backend keeps sending | Tracking persists despite UI off | Enforce at both SDK init and server processing |
| Log raw payloads on error | Builds excess PII and token stores | Structured minimal logs, redaction, canary tests |
| Divert to personal email on vendor error | Leaks data outside approved channels | Protected, authorized fallback channels |
| Replay all events post-outage | Re-runs expired-purpose/consent data | Re-evaluate conditions, TTLs, versions, idempotency |
| Treat HTTP 200 as deleted | Copies and jobs may remain unfinished | Separate `ACK`/`EXECUTED`/`VERIFIED`, reconcile |
| Retention job stops silently | Over-retains data past limits | Monitoring, controlled backfills, accountable owners |
| Restore DB without restoring privacy state | Resurrects erased/withdrawn data | Restore guards, ledgers, version checks |
| Use blanket legal hold to skip deletion | Holds data forever out of scope | Review legal grounds, datasets, durations, owners |
| Skip wrong-tenant/wrong-subject tests | Exposes or deletes wrong records | Server authz, field/tenant binding, negative tests |
| Dashboard stays green when events drop | Hides blind spots | Emit `UNKNOWN`/`MISSING_EVIDENCE` and track coverage |
| Reply "completed" when only queued | Misrepresents rights and state | Per-system evidence; report exact truth |
| Patch code without updating runbooks/vendors | Bugs recur in auxiliary flows | Update docs, contracts, tests, and monitors |

## 30. Practice Exercises

### Exercise A — News App Loses Consent State

A news app asks readers if they want personalized ads. When the consent service goes down, the site must still serve public news. The ad SDK defaults to sending device IDs before showing the banner.

**Tasks:**

1. Separate news reading from personalized ads by purpose.
2. Pick fallbacks for each function when consent is `UNKNOWN`.
3. Diagram script loading, condition checks, and event allow/block order.
4. Write at least five tests covering browser Network and server-side.
5. Explain why buffering personal info pre-condition to send later is prohibited.

**Hint:** Content reading can proceed under its own verified basis; consent-based personalized ads must block tracking before conditions hold. Inspect SDK auto-generated properties.

### Exercise B — Withdrawal While Job Sits Queued

A user withdraws ad consent at 12:00. A segmentation job queued at 09:00 runs at 23:00. Region A cache holds `WITHDRAWN` v12; Region B holds `GRANTED` v11.

**Tasks:**

1. Design source of truth and versioning protocol.
2. Identify when consumers must recheck.
3. Pick behavior when the consent store times out.
4. Propose how to keep old jobs from recreating deleted profiles.
5. Write tests for out-of-order, duplicate, and recovery cases.

**Hint:** Never rely on stale caches for new tasks; newer versions cannot be overwritten; block side effects when conditions fail verification without disrupting independent-basis operations.

### Exercise C — Email Vendor Returns ACK Without Deleting

A company sends a contact-deletion instruction to its email processor. The API returns HTTP 202, yet execution fails at a subprocessor. Meanwhile, Support tells the user "your data is completely deleted."

**Tasks:** Design per-vendor states, correcting the false statement, owner escalation, required evidence, and case-closure criteria. List preventive controls.

**Hint:** `ACK` is not `VERIFIED`. Record `PARTIAL/OPEN`, correct the message per workflow, check copies and subprocessor confirmation, and test timeouts and inaccurate responses.

### Exercise D — Enterprise Retention and Backups

An HR system must purge certain end-of-purpose records per approved policy. The cleanup scheduler silently fails for two weeks; a narrow subset sits under a tight legal hold; SRE restores an old backup into staging.

**Tasks:**

1. Map data flows and where records reside.
2. Separate legal-hold records from due-to-expire records.
3. Propose alerts, retries, backfills, access limits, and restore guards.
4. Give at least three data-resurrection test cases.
5. Explain why "backups can't be edited" does not replace legal assessment.

**Hint:** Legal holds need scope, rationale, owner, and review dates. Out-of-scope records must never linger forever from scheduler bugs; restores must reapply updated rights and states.

### Exercise E — Tenant Mix-Up in Export API

Companies A and B share a multi-tenant SaaS. The export API uses numeric `recordId` without tenant binding. When auth times out, the system allows querying by `recordId` "not to interrupt reports."

**Tasks:** Describe the risk, tenant invariant, fail-closed design, functional fallback, and negative authorization tests. Design an error response concealing whether Company B's record exists.

**Hint:** `recordId` proves zero permission. Return no data without verified caller, tenant, and scope; offer safe notices or genuinely independent aggregate reports if approved.

### Exercise F — Learner Data Fed to AI During Pipeline Errors

A new recommender uses study progress, clicks, and support tickets. When the policy service fails, the Data team tags all records under "service improvement" to keep training. Some learners declined personalized processing.

**Tasks:** Separate purposes, sources, derived data, rights, and conditions; design fallbacks; list model/feature-store reviews needed; propose technical tests blocking out-of-scope profiles from training.

**Hint:** Never relabel existing data's legal basis to bypass controls. Defer conditioned training until verified; keep independent learning features running where appropriate.

### Self-Assessment Rubric

Score each criterion **0 = not done, 1 = needs help, 2 = explained and proven**:

| Criterion | Evidence for 2 points |
| --- | --- |
| Scope and basis | Separates purposes, data, subjects, recipients, and conditions |
| Failure model | Lists client, API, queue, DB, vendor, and recovery faults |
| Fallback behavior | Picks right block/degrade/review/retry per side effect |
| Consistency controls | Includes versions, rechecks, idempotency, anti-race measures |
| Evidence and UX | Avoids false completion claims; minimal logs and tracked rights |
| Testing & ops | Fault tests, alerts, owners, escalation, and verified recovery |

Recommended self-study target **10/12**, including at least two evidenced negative tests; this is **not** legal compliance certification.

## 31. Pre-Release Review Checklist

- [ ] Specific purposes and legal bases/conditions verified per activity.
- [ ] Data, subjects, recipients, irreversible tasks, and risks identified.
- [ ] Failure-mode inventory covers timeouts, stale caches, version mismatches, duplicates, races, partial failures, and restores.
- [ ] Fallbacks chosen per purpose/operation, avoiding one global policy for everything.
- [ ] Consent-dependent secondary activities stay off when consent is unconditioned or unverifiable.
- [ ] Frontend neither loads nor runs tracking SDKs prior to meeting conditions.
- [ ] Backend checks policies, permissions, and tenants at trusted enforcement points; distrusts client assertions.
- [ ] Independent valid functions degrade gracefully instead of breaking from marketing errors.
- [ ] Input/output schemas and error handlers neither collect nor leak out-of-contract fields.
- [ ] Queues/batches recheck conditions before side effects; monotonic versions, idempotency, and bounded TTLs/retries exist.
- [ ] DLQs, debug logs, crash reports, and telemetry do not become out-of-purpose raw PII stores.
- [ ] Exports/vendors enforce auth, field/recipient allowlists, and distinct `ACK`–`EXECUTED`–`VERIFIED` states.
- [ ] DSARs have intake, states, deadlines, and safe fallbacks when primary systems fail.
- [ ] Deletion, retention, and legal holds track per-dataset scope, owners, evidence, and partial-failure handling.
- [ ] Backups/restores do not accidentally reactivate validly deleted/restricted data.
- [ ] Derived/AI data reviewed for lineage and individual linkability.
- [ ] Users receive truthful statuses without coercion to share extra data to bypass errors.
- [ ] Decision, execution, and reconciliation evidence exist with clear observation bounds.
- [ ] Fault-injection tests include operations that **must not occur**.
- [ ] SRE/Privacy/Security runbooks cover priorities, owners, escalation, and post-fix verification.
- [ ] Adding SDKs, vendors, models, purposes, or laws triggers failure-policy and test re-review.

### Completion Criterion

An independent reviewer can pick any processing operation and trace:

**Purpose → processing conditions → data/subjects/recipients → failure modes → invariants → fallback → enforcement points → post-failure states → evidence → recovery plan → accountable owner**.

If any critical link cannot be verified, record an **open gap and owner** — never permit side effects merely due to missing info. Checklists are technical design and review tools, not standalone proof of full legal compliance.

## 32. Self-Check Questions

1. How do fail-open, fail-closed, graceful degradation, and fail-safe recovery differ?
2. Why is "shut down everything on error" not a complete Privacy by Design principle?
3. When the consent service times out, when must tracking stop and which features can continue?
4. Why isn't frontend consent checking enough to protect batches and APIs?
5. Why is a stale `GRANTED` cache dangerous after `WITHDRAWN`?
6. Why does data in a dead-letter queue still need purpose, permissions, and retention?
7. Does HTTP 200 or 202 prove a vendor deleted data?
8. If primary DB deletion succeeds while search index still holds data, what state should the case carry?
9. How do you stop backup restores from recreating validly deleted data?
10. Why does logging full request bodies on error raise privacy risk?
11. How must tenant authorization invariants be tested when IAM fails?
12. If a real legal exception exists, can it be used to turn on all tracking?
13. What does a transactional outbox solve, and what does it **not** guarantee?
14. Why is replaying all queued messages after an outage dangerous?
15. How should policy decision, execution, and reconciliation evidence be distinguished?
16. What must a fallback DSAR intake channel protect?
17. When a scheduled cleanup job fails, why must data never default to indefinite retention?
18. Why might an AI feature need to pause personalized outputs while policies are checked?
19. Which post-release events must trigger re-reviewing failure policies?
20. When must Security, Privacy/Legal, Product, and vendors coordinate during an incident?

**Suggested Answer Guide:** Safe design depends on operation and consequence; block unconditioned side effects while preserving independent valid functions via degraded mode. Use versioned policies, enforce at execution points, and recheck prior to side effects; never trust client assertions or stale snapshots. Track `ACK`–`EXECUTED`–`VERIFIED`, idempotent retries, guard against out-of-scope replays, keep minimal audit metadata, and maintain restore guards. Rights requests require intake, deadlines, and truthful responses. Exceptions must align with specific laws and purposes — never blanket bypasses.

## 33. References and Further Reading

1. **Regulation (EU) 2016/679 (GDPR)** — especially **Article 5** (principles), **Article 25** (data protection by design and by default), **Article 28** (processors), and **Article 32** (security of processing): [GDPR text at EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **NIST Privacy Framework** — privacy risk management framework linking processing activities, governance, and lifecycle controls: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
3. **OWASP Cheat Sheet Series** — practical guides on error handling, logging, and secure access control: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/). Pick the exact relevant guide and version.
4. **Vietnam's Law on Personal Data Protection No. 91/2025/QH15**, effective 01/01/2026, and **Decree 356/2025/NĐ-CP** on implementation measures: [Official Gazette](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm), [Government Legal Portal](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160). Verify primary texts, amendments, and sector rules during implementation.

These frameworks guide **design and evaluation**, without supplying a universal fail-open/fail-closed formula for all operations. When requirements touch sensitive data, children, cross-border transfers, subject rights, or retention duties, verify the specific case and applicable law.

## 34. Takeaways and Application

**Designing safe failure modes means technical failures never silently turn into broader collection, usage, or disclosure permissions — nor drop required rights and obligations.** Block unconditioned side effects, degrade gracefully where possible, hold authoritative state, recheck before acting, protect logs, and communicate truthfully as concrete manifestations of *Privacy by Design*.

In your next feature, pick **one personal-data flow and at least five possible failures**. For each failure, trace **processing conditions → consequence → invariant → fallback → evidence → recovery**; then run two negative tests and one recovery drill. Once you prove errors neither trigger out-of-scope processing nor lose rights requests and recover verifiably, safe failure design becomes real operational capability.
