# Username recovery audit — Auditing the username recovery flow

## 1. Objectives and scope

In the **Username Recovery** chapter, auditing the username recovery flow is the process of gathering and evaluating evidence to determine whether the system disclosed identifying information only to the right subjects, enforced the right policies, and controlled abuse. Auditing is not merely finding a log line stating an email was sent successfully.

This lesson belongs to the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, focusing on secure account recovery design when users lose passwords, MFA, passkeys, or authentication devices. Within username recovery, the direct goal is helping users learn their username again. This solves only one step in the recovery journey; it does not by itself prove the user may set a new password, remove MFA, register a passkey, or open a sign-in session.

After this lesson, learners can:

- Identify security assertions requiring evidence in the username recovery flow.
- Design an audit event chain sufficient to reconstruct decisions and outcomes while minimizing identifying data.
- Assess account enumeration risks across APIs, notifications, support tools, and observability systems.
- Build metrics, alerts, and test scenarios tailored to recovery flow characteristics.
- Write evidence-backed audit findings clearly stating evidence limitations.

Event names, JSON schemas, and alert thresholds below are **illustrative designs for this lesson**, not standard protocols or configurations to apply verbatim to every system.

## 2. Understanding the audited subject

### 2.1. Four concepts to distinguish

| Concept | Question to answer | Evidence example |
| --- | --- | --- |
| Audit trail | Which steps happened and how do they relate? | Chain of events sharing a `recovery_id` |
| Security monitoring | Are signs of active abuse occurring? | Alert when one source sends many requests to many identifiers |
| Security audit | Are controls designed and operating properly? | Policies, configs, tests, and event samples reconciled |
| Incident investigation | What may have happened in a specific incident? | Timeline of username disclosures and related sign-ins |

A dashboard packed with charts is insufficient to conclude controls are effective. A complete log set also does not prove its contents are truthful if event emitters can be spoofed or events are written before transactions actually commit.

### 2.2. What are the risks of username recovery?

Usernames may be public information in one product, yet the linkage between username, recovery address, and having an account on a service can still be sensitive. Therefore, audits should rely on the product's data model and sensitivity rather than assuming every username is either secret or harmless.

For example, knowing someone uses the name `minh.study` on a public forum may not be sensitive. Knowing that person's email is tied to an account on a healthcare service can cause harm. Audits must examine both **the identifier value disclosed** and **the relationship confirmed**.

This lesson examines an illustrative flow: the user enters an email address, the system sends a link to a verified recovery channel, and it displays the username only after the link holder completes a confirmation step. If a product sends the username directly inside the email, completion definitions must adjust and the amount of information residing in inboxes must be evaluated separately.

### 2.3. Assertions that must be proven

| Assertion | Evidence to look for | Conclusions not to infer |
| --- | --- | --- |
| Public API curbs account enumeration | Tests across account groups; responses and timing | Identical messages mean every channel is safe |
| Info reaches only permitted channels | Links to verified channel records and policy version | The email submitter is the account owner |
| Username view permission has narrow scope | Token purpose, tenant checks, lifetime, usage state | A valid username-recovery token works to reset MFA |
| Decisions can be explained | Reason codes, rule versions, state at decision time | A high risk score proves an attack occurred |
| No sign-in privilege is created | Cross-checks of session events and authenticator changes | Displaying username means the user is fully authenticated |
| Audit data is protected | Access control, access logs, and integrity evidence | Having checksums means nobody can alter logs |

## 3. Threat model for the audit

Identify assets before choosing log fields: email–account links, usernames, recovery tokens, channel verification status, support staff permissions, and investigative evidence. Actors include legitimate users, bots, attackers controlling compromised mailboxes, abusive insiders, and compromised internal services.

| Scenario | Risk | What the audit must clarify |
| --- | --- | --- |
| Bot submits thousands of emails | Account enumeration, load | Can broad multi-target scans be distinguished from single user mistakes? |
| Many sources target one address | Inbox flooding, harassment | Are destination budgets and resend controls enforced? |
| Non-existent addresses return faster | Timing side channel | Were multiple samples and load states measured, or only message text checked? |
| Token appears in APM or access logs | Log readers can replay links | Was the entire path of URLs and request bodies inspected? |
| Support looks up emails in admin tools | Insider account enumeration | Are lookup permissions, purpose, and data exports logged? |
| One email links multiple accounts or tenants | Extra identity relationship exposure | Are account-selection rules and disclosure scopes clear? |
| Recovery email changed recently | Disclosing info to a potentially hijacked channel | Does the decision check channel trust per policy? |
| Audit sink goes down | Missing evidence or uncontrolled processing | Does the system detect lost logs and have recovery mechanisms? |

Controlling a single IP reduces some abuse, yet an IP is not equivalent to one person: corporate networks may share an IP, while attackers can distribute across many sources. Likewise, mailbox access proof shows only channel reachability at that moment; it does not rule out shared mailboxes, forwarding, or compromised accounts.

## 4. Designing the evidence chain across the business flow

### 4.1. Reference flow

```mermaid
sequenceDiagram
    participant U as Requester
    participant API as Recovery API
    participant W as Recovery Worker
    participant C as Verified channel
    participant A as Access-restricted audit store
    U->>API: Submit recovery identifier
    API->>A: request_received and decision_recorded
    API-->>U: Generic message
    opt Request permitted for processing
        API->>W: Job with recovery_id
        W->>W: Check account and channel bindings
        W->>A: resolution_recorded in restricted layer
        alt Valid channel and permitted to send
            W->>C: Send username-recovery-scoped link
            W->>A: notification_submitted
            C-->>U: Recovery notification
            U->>API: Confirm link usage
            API->>API: Atomically verify and consume token
            API->>A: identifier_release_authorized
            API-->>U: Display username within permitted scope
        else Ineligible
            W->>A: processing_closed with internal reason code
        end
    end
```

The diagram illustrates business relationships, not a requirement that the API block waiting on a centralized audit system at every step. How events are persisted durably and how audit write failures are handled must be designed separately.

Illustrative public message:

> If the information matches an eligible account, you will receive instructions through the registered channel.

This message must match product behavior. Never promise "email sent" when the system has only accepted the request or decided not to send.

### 4.2. Separating milestone outcomes

| Milestone | Meaning that can be asserted | Limitations |
| --- | --- | --- |
| `request_received` | System accepted the request | Does not state identifier matched an account |
| `decision_recorded` | Processing, throttling, or denial decision made | Does not state notification was sent |
| `notification_submitted` | Provider accepted the send request | Does not prove message reached the inbox |
| `notification_delivery_reported` | Delivery report received from provider | Does not prove rightful owner read it |
| `proof_accepted` | Channel proof accepted for intended purpose | Does not auto-upgrade to sufficient proof for all recovery actions |
| `identifier_release_authorized` | Server authorized returning username per policy | Does not prove a human saw or noted it |
| `processing_closed` | Internal workflow ended with defined result | May be expired, throttled, or ineligible |

In the reference flow, use `identifier_release_authorized` as the server-side business completion milestone. If the app measures page rendering, that remains a client-side signal with different trust. Never label a "delivered" callback as "user recovered successfully."

Email link scanners can fetch URLs before the user. Therefore, link opens do not by themselves prove intentional action. In this lesson's design, `GET` only opens an intermediate page; an appropriately protected confirmation step consumes the token. Audits must cover email scanners, prefetching, and replaying the same request.

## 5. Audit event catalog

There is no need to copy every debug line into the audit trail. Each event should represent a meaningful state transition or decision with a clear data contract.

| Illustrative event | When emitted | Specific content |
| --- | --- | --- |
| `username_recovery.request_received` | Structurally valid request received, or rejected requests recorded per design | Normalized route, actor type, input reference |
| `username_recovery.decision_recorded` | Rate limits and processing policy evaluated | `allow`, `throttle`, `challenge`, `deny`; policy version |
| `username_recovery.resolution_recorded` | Lookup finished inside worker | Match outcome and channel eligibility; restricted investigation layer only |
| `username_recovery.notification_submitted` | Provider accepted send job | Send job reference, channel type |
| `username_recovery.notification_failed` | Send failed after corresponding step | Normalized error category and attempt count |
| `username_recovery.proof_rejected` | Proof verification failed | Expired, already used, wrong purpose, or invalid |
| `username_recovery.proof_accepted` | Proof accepted and state durably persisted | Challenge reference, proof type, permission scope |
| `username_recovery.identifier_release_authorized` | Decision to return identifier recorded | Information type returned and account scope |
| `username_recovery.processing_closed` | Defined terminal state reached | Terminal outcome code; do not conflate failure and success |
| `username_recovery.support_action` | Staff acts on support record | Internal actor, action, ticket, and decision basis |
| `audit.accessed` / `audit.exported` | Reading or exporting audit data | Query scope, actor, purpose, and permitted destination |

For proofs so invalid that no challenge is found, `challenge_ref` may be null. Never turn user-entered token strings into reference IDs for "easy searching." Every call still gets a server-generated request ID.

`resolution_recorded` can hold sensitive data about account existence. If retained for investigation, isolate storage or enforce field- and API-level access controls; merely hiding a UI column is insufficient. Routine operational dashboards do not need per-address `NO_MATCH` reasons.

## 6. Data contract: explainable yet minimizing identifiers

### 6.1. Example of an event

```json
{
  "schema_version": "1.0",
  "event_id": "evt_7d519e",
  "event_type": "username_recovery.decision_recorded",
  "occurred_at": "2026-11-23T08:15:31.420Z",
  "ingested_at": "2026-11-23T08:15:31.512Z",
  "service": "SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY",
  "environment": "production",
  "producer": "recovery-api",
  "producer_version": "release-example-12",
  "tenant_ref": "tenant_demo_01",
  "request_id": "req_f14a6d",
  "recovery_id": "rec_24b5c8",
  "actor": {
    "type": "anonymous",
    "network_ref": "net_opaque_73"
  },
  "target": {
    "lookup_ref": "lr_opaque_b2",
    "lookup_key_version": "k3"
  },
  "decision": {
    "action": "throttle",
    "reason_code": "DESTINATION_SEND_BUDGET_EXCEEDED",
    "policy_version": "username-recovery-policy-example-4"
  },
  "public_response_class": "GENERIC_ACK",
  "data_classification": "restricted_security"
}
```

The IDs above are shortened for readability. In real systems, use ID generation with appropriate collision resistance; IDs linking events are not bearer tokens and grant no profile-read rights.

### 6.2. Field meanings and constraints

- `event_id` identifies one logical event; consumers use it to deduplicate replays. Distinct business attempts still get distinct `event_id` values.
- `request_id` links one call; `recovery_id` links a multi-call journey. The server generates and controls these IDs. Client-supplied trace IDs are untrusted data requiring validation before correlation.
- `occurred_at` is the business timestamp at the source; `ingested_at` is when the collector received the event. Having both helps detect delays and late-arriving data.
- `actor` is the person or service taking the action, while `target` is the referenced subject. On anonymous requests, never label the submitter as the account owner merely because the input matched.
- `lookup_ref` links submissions of the same identifier within a defined scope. It does not imply an account exists.
- `account_ref`, if truly needed, appears only in the restricted investigation layer after account resolution. Never include it in public responses.
- `reason_code` comes from a controlled catalog; `policy_version` points to an inspectable policy. A standalone risk score is hard to explain without its model version and accompanying reasons.
- `public_response_class` records the response category rather than copying an entire response body that might contain usernames.

Server clocks require synchronized sources and drift monitoring. In distributed systems, do not force global strict ordering solely by timestamp; use causal links, state versions, or per-aggregate sequence numbers where needed.

### 6.3. Data excluded from ordinary audit trails

Do not log recovery tokens, OTPs, passwords, recovery codes, secret keys, session cookies, `Authorization` headers, URLs containing bearer tokens, or identity-verification document contents. Minimize plaintext emails, phone numbers, and usernames; prefer references when the goal is event correlation.

Check reverse proxies, WAFs, APM, traces, message brokers, dead-letter queues, client-side error reports, ticketing systems, and CSV exports as well. Filters inside business code do not protect copies already recorded upstream by middleware. Principles for excluding secrets and handling personal data in logs are detailed in [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Partially masked email addresses can still be identifiable in small datasets. Evaluate linkability rather than treating `***` as proof of anonymity.

## 7. Correlating identifiers without storing plaintext emails

A reference design can derive codes via HMAC:

```text
lookup_ref = Base64Url(
    HMAC-SHA-256(
        K_version,
        EncodeLengthPrefixed(
            purpose = "username-recovery-audit",
            environment,
            tenant_scope,
            CanonicalizeByAccountPolicy(input_identifier)
        )
    )
)
```

`EncodeLengthPrefixed` represents components unambiguously; never concatenate strings arbitrarily such that two distinct tuples produce the same input message. The HMAC key resides inside a controlled key-management service or mechanism, separated from analytics stores and log readers.

Points to audit in this design:

1. **Never use plain hashes for emails.** The email space is guessable; anyone with a candidate list can hash and match. HMAC mitigates this while the key stays secret, yet does not protect if the key or computing service is abused.
2. **Never expose an open API to compute or look up codes.** A tool letting staff enter arbitrary emails and inspect matching history can still act as an identity-correlation oracle.
3. **Separate purposes and tenants.** Audit codes must not become shared keys across marketing, fraud, and external systems. Tenant scope must come from verified context; tenant IDs in requests never self-grant permission.
4. **Normalize per account policy.** Do not arbitrarily strip dots, remove `+` suffixes, or lowercase entire emails unless product identifier rules do so. Mismatched normalization drops or falsely merges evidence.
5. **Plan key rotation.** Record key versions; define windows where correlation spans rotations and how historical data is queried. Do not keep old keys indefinitely out of convenience.
6. **Limit correlation lifetimes.** Choose retention periods aligned with investigative goals and real requirements. Long-lived stable codes increase behavioral profiling risk.

HMAC codes and opaque IDs here are **pseudonymized data**. As long as ways exist to tie them back to users or infer personal behavior, they still require protection. Never use "fully anonymized" in reports merely because plaintext emails were removed.

## 8. Auditing public responses and disclosure permissions

### 8.1. Measuring differences observable to API callers

Select authorized test groups: existing accounts, non-existent accounts, unverified channels, disabled accounts, rate-limited cases, and inputs linked to multiple accounts. Compare messages, HTTP codes, response lengths, redirects, and latency distributions. Differential analysis to detect account enumeration is described in [OWASP WSTG: Testing for Account Enumeration and Guessable User Account](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/03-Identity_Management_Testing/04-Testing_for_Account_Enumeration_and_Guessable_User_Account/).

In this lesson's model, also test `Retry-After`, cookies, caches, status-polling endpoints, and frontend flows. Branches returning identical wording can still leak if one returns `404`, another returns `202`, or only existing accounts get a resend countdown API.

Measure repeatedly, interleaving test groups across cold cache, warm cache, low load, and high load. One close pair of latencies does not prove side channels are gone. Conversely, one anomalous slow sample does not prove a vulnerability.

Asynchronous processing can reduce differences on the response path, yet does not automatically make all branches identical. Per-destination limits can also leak state if their visible effect depends solely on whether an account exists. Examine the external behavior of the throttling mechanism too, not just account lookup code.

OWASP recommends consistent messages and response timing in forgot-password flows, alongside unguessable, expiring, single-use tokens. This lesson applies relevant principles to username recovery; password reset or MFA policies must still be evaluated for their own purposes. See [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### 8.2. Checking disclosure and authentication boundaries

In this lesson's link-based flow, tokens must bind to the exact purpose, tenant, challenge, and permitted disclosure scope. Enforce expiration and usage state server-side; consumption must be atomic so two concurrent requests cannot both consume a single-use grant.

Proof-acceptance events must be emitted as committed outcomes only once the corresponding state change is durable. If logging attempt starts, use a separate "attempt" event type to avoid reporting success prior to commit.

Critical boundary tests include:

- Using tenant A's token inside tenant B.
- Submitting a username recovery token to password reset or MFA removal endpoints.
- Changing account parameters after verifying the channel.
- Reusing a token after consumption, expiration, or policy revocation.
- Firing concurrent requests, retrying POST after timeouts, and handling duplicate callbacks.
- Opening the flow in a browser already signed into another account to check context confusion.

When merely reminding a username, never create an authenticated session, change passwords, remove MFA, or invalidate all sessions. Those actions require separate flows and grounds. When users report losing both mailbox and device, transition to a recovery mechanism suited to risk; audits record the transition and decision basis, never lowering proof standards just to complete username recovery.

## 9. Protecting audit reliability and access

### 9.1. Recording events alongside business transactions

For example, when a token transitions from `ACTIVE` to `CONSUMED`, the same transaction can write an outbox event. A worker forwards events from the outbox to the audit store, retries on failure, and preserves the event's `event_id`. Consumers deduplicate replays by `event_id`.

This pattern narrows the gap between state updates and evidence recording, yet does not produce system-wide "exactly once." Two distinct email delivery attempts need separate attempt references; two distinct business events must not be dropped just because they share a `recovery_id`.

If the provider accepted an email yet its response timed out, state may remain uncertain. Record the uncertain state, reconcile by job ID, and leverage provider idempotency if available. Never log `notification_failed` as though certain the message was not sent.

### 9.2. Handling collection outages

Audits need concrete answers to the following questions:

- How long are events retained in the outbox, and what is its maximum capacity?
- Who receives alerts when consumer lag rises or sources stop emitting events?
- Do retry mechanisms use backoff and bounds to avoid self-inflicted resource exhaustion?
- When queues fill up, are events dropped, sensitive operations halted, or restricted modes entered?
- After recovery, how do you prove backfills completed and distinguish missing data from late-arriving data?

Never let a logging exception accidentally dictate security behavior. Under the reference design, authorizing username disclosure requires durable evidence at the source before returning data; central analytics can ingest later. When the source cannot persist mandatory evidence, restricted behavior needs clear policy, responses that leak no extra info, and independent operational alerts.

### 9.3. Role-based access separation

| Role | Required permissions in illustrative model | Boundary |
| --- | --- | --- |
| Event emitter service | Write its own event types | Cannot modify or delete history in audit store |
| Operations | View aggregated errors, lag, traffic | Cannot look up arbitrary email–account links |
| Support staff | View records scoped to tickets and tasks | Cannot use audit view rights to bypass verification |
| Security investigator | Query details per authorized cases | Time-bound, purpose-bound access with separate auditing |
| Storage administrator | Operate infrastructure per duties | Avoid concentrating data-edit, key-management, and trace-deletion rights in one person |

Separate audit viewing permissions from authority to change recovery channels, unlock accounts, or reset MFA. Someone permitted to read history is not automatically permitted to modify accounts. Break-glass accounts must also be logged and reviewed.

### 9.4. Integrity, retention, and presentation

Ingestion pipelines need source authentication, transport protection, and schema validation. Use structured serialization, bound field lengths, and handle control characters; client data must never forge log lines or fake fields. Log viewers must encode output on display, and CSV exports must neutralize formula injection from untrusted data.

Append-only stores, storage locks, or independent replicas can help protect history. Hash chains detect tampering only when anchors and signing keys are protected; an attacker controlling both logs and anchors can rebuild the chain. Tamper-evidence does not guarantee the emitter told the truth.

Retention periods must match purpose, investigative needs, and organizational obligations. Policies must cover replicas, backups, exports, and investigation holds. Never set "retain forever" or one fixed day count as a blanket requirement for every product.

## 10. Abuse analysis and meaningful metrics

### 10.1. Signals and responses

| Signal | Possible interpretation | Appropriate response to evaluate |
| --- | --- | --- |
| One source touches many `lookup_ref` values | Email list scanning or users behind shared network | Combine velocity, automation indicators, and source history |
| Many sources target one `lookup_ref` | Harassment or user trying multiple networks | Enforce destination send budgets, coalesce notifications |
| Many `proof_rejected` events | Code guessing, replay, or stale links | Group by reason and challenge count, check alert thresholds |
| Repeated disclosures after channel changes | High-risk action sequence | Correlate with channel-change events within permitted scope |
| Support queries many records outside tickets | Out-of-purpose lookups | Review internal permissions and access history |
| Business operations rise while audit stays flat | Lost collection or emitter failure | Check producer, outbox, consumer, and lag |

An alert indicates something to review. Permanently blocking a user just because someone else repeatedly submits their address turns abuse controls into a denial-of-service tool. Response rules must distinguish throttling notifications from locking sign-in.

### 10.2. Illustrative query

Suppose an investigation store has a flattened view named `security_events`, with columns from the schema above: `tenant_ref`, `environment`, `event_id`, `event_type`, `occurred_at`, `recovery_id`, `actor_network_ref`, `target_lookup_ref`. The view is already deduplicated by `event_id`.

The following query finds sources with high request counts and many distinct identifiers within a window. `:window_start`, `:window_end`, and `:tenant_ref` are bound parameters; tenant access control must still be enforced at the data or service layer, rather than relying on the SQL author's goodwill.

```sql
SELECT
    actor_network_ref,
    COUNT(DISTINCT recovery_id) AS request_count,
    COUNT(DISTINCT target_lookup_ref) AS distinct_lookup_count
FROM security_events
WHERE tenant_ref = :tenant_ref
  AND environment = 'production'
  AND event_type = 'username_recovery.request_received'
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
  AND actor_network_ref IS NOT NULL
  AND target_lookup_ref IS NOT NULL
GROUP BY actor_network_ref
HAVING COUNT(DISTINCT recovery_id) >= 60
   AND COUNT(DISTINCT target_lookup_ref) >= 30;
```

The example uses a 10-minute window, 60 requests, and 30 identifiers to illustrate signal construction. These are not standard thresholds. Calibrate against baseline traffic, NAT, customer cohorts, error history, and false-positive rates; exclude valid test sources using managed labels rather than letting clients self-declare exemptions.

This query does not need to know whether inputs matched accounts. Records missing references are tracked in a separate metric to avoid blind spots. Source identifiers here are network codes within a defined scope, not definitive attacker identities.

### 10.3. Defining denominators before building dashboards

| Metric | Calculation in reference model | Caveat to publish |
| --- | --- | --- |
| Throttled processing rate | Journeys with `throttle` decision / journeys with a decision in window | Not the rate of accounts under attack |
| Delivery failure rate | Finally failed delivery jobs / delivery jobs reaching terminal state | Report pending jobs and uncertain states separately |
| Disclosure authorization rate | Journeys with `identifier_release_authorized` / eligible journeys issued challenges in cohort | Wait an adequate observation window; do not put all anonymous requests in denominator |
| Ingestion latency | Distribution of `ingested_at - occurred_at` | Check clock skew and late-arriving data |
| Mandatory event coverage | State transitions with matching events / state transitions from independent business source | Never use the audited logs themselves as both numerator and denominator |
| Purposeful audit access rate | Accesses linked to valid basis / total accesses requiring basis | An existing ticket does not prove access matched ticket scope |

A cohort is the group of journeys starting within the same interval and tracked through an appropriate window. Counting all challenges issued today while measuring only disclosures occurring before midnight skews results for users finishing the next day.

Broad dashboards should use aggregates resistant to reverse inference; limit small buckets, high-cardinality labels, and email-lookup endpoints. Avoid putting `lookup_ref` or `account_ref` into metric labels to reduce both data exposure and operational cost.

## 11. Test matrix for audits

The scenarios below form an evidence-collection plan for auditors. Execute against test accounts and controlled notification channels within authorized scope.

| Scenario | Behavior to reconcile | Evidence to retain |
| --- | --- | --- |
| Existing vs. non-existent address | Public response does not confirm existence | Sanitized response set, timing samples, and runtime config |
| Unverified or disabled account | Appropriate policy applied without unexpected state leak | Decision code in restricted layer and external response |
| Repeated sends to same target | Send budget engages; sign-in is not locked by anonymous requests | Send job count, throttle decisions, sign-in status |
| Multiple accounts or tenants sharing email | No relationships returned beyond permitted scope | Scope-selection policy and disclosed info |
| Expired, used, or wrong-purpose token | Username not disclosed outside authority | Attempt outcomes and normalized rejection events |
| Two concurrent confirmations | Single-use grant consumed atomically | Challenge state and post-commit events |
| Scanner fetches link via GET | Does not consume grant or create sign-in session | Before/after state and subsequent confirmation flow |
| Header or input field contains CR/LF | Does not forge events or break log format | Structured logs and safely rendered output |
| Provider timeout or duplicate callback | Does not miscount outcomes or assume delivered | Job ID, attempts, and reconciliation results |
| Audit consumer down or queue full | Defined alerting, recovery, and throttling behavior | Lag, outbox status, and post-recovery reconciliation |
| Support views another tenant or bulk exports | Data permissions enforced and accesses logged | Access decisions plus audit read/export events |
| Username recovered while MFA is lost | Does not remove MFA, create passkeys, or issue sign-in session | Cross-check authenticator, session, and handoff events |

Each piece of evidence should record environment, deployed version, timestamp, test ID, and expected outcome. Inspect design docs, live configs, and runtime behavior; a single unit test does not prove proxies, frontends, workers, and providers all operate correctly.

## 12. Investigation example: suspected username disclosure

A user reports receiving multiple recovery emails followed by failed sign-in alerts. Illustrative timeline:

| UTC Time | Evidence | What can be concluded |
| --- | --- | --- |
| 08:00–08:04 | 400 requests from multiple `network_ref` targeting one `lookup_ref` | Concentrated requests against one identifier; sender unknown |
| 08:00:10 | One notification job accepted by provider | Send requested; does not prove inbox delivery or reading |
| 08:01–08:04 | Additional sends throttled per policy | Send budget enforced on recorded attempts |
| 08:06:20 | `proof_accepted` then `identifier_release_authorized` | Server accepted proof and authorized returning username |
| 08:07–08:09 | Multiple failed sign-ins on the related account | Temporally adjacent activity; same actor not yet proven |

Investigators cross-check token scope, delivery channel at that time, channel-change history, session state, and audit completeness. They also check for unauthorized mailbox access or link exposure inside observability infrastructure.

Never conclude "the rightful owner recovered it" from `proof_accepted` alone. Nor conclude account takeover solely from failed sign-ins. When events are missing, explicitly note the gap and evaluate independent sources; missing logs do not mean an action never occurred.

Response actions depend on evidence: throttle abusive sources, curb duplicates, revoke suspected leaked challenges, advise securing the recovery channel, or escalate to suspected-compromise handling. Invalidating sessions or altering authenticators requires separate decisions under identified risk, avoiding letting anonymous requestors force disruption onto victims.

## 13. Executing and reporting an audit

### 13.1. Assessment sequence

1. **Lock scope:** web/mobile/API channels, tenants, support paths, account types, and relevant recovery routes.
2. **Map decisions:** inputs, channel eligibility, tokens if any, rate limits, terminal states, and session boundaries.
3. **Map data:** where identifiers and secrets traverse, where events emit, copies, and who has access.
4. **Collect design evidence:** policy versions, event contracts, access controls, and durability mechanisms.
5. **Test behavior:** sample success, failure, manual support, high-risk, and infrastructure-outage branches.
6. **Reconcile:** compare business state with events, inspect duplicates, lag, and gaps; distinguish missing evidence from control failures.
7. **Write findings and track fixes:** state impact, basis, owner, and re-test criteria.

Review on internal schedules and after impactful changes such as changing email providers, identifier policies, token mechanisms, support interfaces, or audit pipelines. Test samples must reflect those changes rather than repeating only the easiest happy path.

### 13.2. Audit finding template

```text
Finding ID: UR-AUD-EXAMPLE-01
Scope: Username recovery status endpoint, test tenant
Expected control:
  Callers who have not verified channel control must not infer account existence.
Observation:
  Requests are accepted with the same message, yet the status endpoint
  returns two distinct outcome groups for addresses with and without accounts.
Evidence:
  Test ID, deployed version, sanitized responses,
  recovery_id, and collection timestamp; no active tokens attached.
Impact:
  API callers can verify portions of a candidate identifier list.
Root cause to verify:
  Internal states are mapped directly to the public API.
Recommended remediation:
  Design status responses aligned with authorization and anti-enumeration
  policy; keep details strictly in the restricted investigation layer.
Re-test criteria:
  Repeat test groups, check endpoint permissions,
  responses, timing, and rate-limited cases.
Limitations:
  Testing covers only the recorded endpoint and version.
```

Severity depends on exploitability, sensitivity of identity relationships, blast radius, and remaining controls. Reports must separate observed facts from hypotheses; do not automatically assign maximum severity to every discrepancy.

## 14. Mistakes to avoid

| Mistake | Proper assessment approach |
| --- | --- |
| Checking only HTTP access logs | Also reconcile business decisions, challenge states, and support actions |
| Logging emails and tokens for easy debugging | Use controlled references; inspect for leaks across the entire pipeline |
| Treating email send as recovery success | Separate intake, submission, delivery report, proof acceptance, and disclosure authorization |
| Masking messages only in the UI | Check APIs, headers, timing, caches, and status endpoints |
| Treating IP or mailbox as absolute identity proof | Note trust levels and consider shared or compromised possibilities |
| Letting all staff view `NO_MATCH` by email | Restrict identity-relationship lookup rights and audit the lookups themselves |
| Counting retries as multiple successful journeys | Distinguish events, requests, recoveries, challenges, and delivery jobs |
| Using audits to auto-lock harassed victims | Assess response abuse risk and separate delivery limits from sign-in |
| Treating tamper-evident storage as proof logs are truthful | Assess emitters, commit timing, and event-loss possibilities |
| Using username recovery results to bypass MFA | Keep purpose boundaries and enforce proof requirements per recovery flow |

A satisfactory audit must demonstrate: what the system permitted to be disclosed, on what evidence, under which policy, whether any extra privileges were granted, and how trustworthy the data is to support that conclusion.
