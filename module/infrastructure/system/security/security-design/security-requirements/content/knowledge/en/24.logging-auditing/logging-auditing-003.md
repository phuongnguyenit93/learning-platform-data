# Authentication failure — Logging and auditing specification for failed authentication

## 1. Purpose and scope

Authentication failure is a security outcome requiring deliberate observation. Records must help determine **which flow failed, at which step, by which decision, and with what confidence**, without creating a store of passwords, tokens, or unnecessary identifying data.

In the **Logging and Auditing** chapter of the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson translates information security goals and threat models into logging, auditing, and testing requirements for failed authentication attempts.

Scope includes interactive login, additional authentication steps, token verification, and service authentication when those flows are part of the design. The lesson focuses on failure evidence, alignment with authorization, data protection, monitoring, and recovery. It is not an implementation guide for a specific authentication protocol.

The event codes, schemas, thresholds, and retention limits below belong to **an illustrative system**. Implementation teams must adapt them based on risk, architecture, load, and evidence usage goals.

## 2. Running scenario and threat model

A learning platform serves multiple organizations, where each organization is a `tenant`. The system has a gateway, an authentication service, external identity providers, additional authentication steps, and a centralized audit store.

Operators want to detect password guessing, multi-account probing, distributed attacks, and identity provider outages. Support staff need to explain incidents without reading credentials or another tenant's data.

| Risk ID | Situation | Consequence |
| --- | --- | --- |
| R-01 | Failing to log or losing failed authentication outcomes | Unable to detect campaigns or reconstruct incidents |
| R-02 | Logging passwords, one-time codes, tokens, or cookies | Log store becomes an account-takeover source |
| R-03 | Treating unverified usernames or claims as real identity | Misattributing behavior, locking or investigating the wrong person |
| R-04 | Trusting caller-supplied source addresses and metadata | Wrong correlation, detection evasion, or blaming others |
| R-05 | Cross-tenant logs or exposing overly detailed failure reasons | Leaking accounts, configurations, and user behavior |
| R-06 | Double-counting, missing step context, or skewed clocks | False alerts, missed detections, or incorrect sequence reconstruction |
| R-07 | Dependency failures logged as wrong passwords | Misdirected operational response and missed service outages |
| R-08 | Bulk failure attacks filling queues, disks, or metrics | Reduced availability and loss of evidence |
| R-09 | Replaying audits after recovery re-triggers control actions | Erroneous lockouts, duplicate alerts, or wrong account state changes |

A single "Login failed" line is usually insufficient to address these risks. Conversely, logging entire requests for extra context can create more severe risks.

## 3. Distinguishing authentication failure from related outcomes

### 3.1. Authentication and authorization

**Authentication** establishes an identity or the confidence level of an identity. **Authorization** decides which actions that identity may perform on which resources.

Examples:

- Password or proof rejected: authentication failure.
- Token fails policy verification: failure at the token verification step.
- Valid identity lacking permission to download an export: authorization denial.
- Identity provider times out: authentication decision could not complete.
- Gateway blocks due to rate limits before checking password: request blocked; no conclusion about credentials yet.

Lumping all of these into "wrong password" corrupts evidence and detection rules.

### 3.2. Illustrative taxonomy

| Event or outcome group | Meaning | Must not be inferred |
| --- | --- | --- |
| `AUTH_CHALLENGE_ISSUED` | System requests additional proof | User has failed authentication |
| `AUTHENTICATION_FAILED` | Proof evaluation step ended in rejection | Person entering the account name is the account owner |
| `AUTH_ATTEMPT_BLOCKED` | Blocked by policy before or outside proof evaluation | Password or token is definitely wrong |
| `AUTH_DEPENDENCY_UNAVAILABLE` | Required component prevented reaching a conclusion | User provided invalid proof |
| `AUTH_FLOW_CANCELLED` | Flow ended due to cancellation per contract | Attack behavior occurred |
| `AUTHORIZATION_DENIED` | Identity exists, but operation is not permitted | Identity is unauthenticated |
| `AUTHENTICATION_SUCCEEDED` | Authentication conditions for the step or flow succeeded | All subsequent actions are permitted |

An actual catalog must clearly define whether an event describes a step or a whole flow. Do not use a single "success" name for both verifying one factor and completing all authentication requirements if those two milestones differ.

### 3.3. Technical errors and unknown outcomes

If the authentication service may have created a session but the response was lost, the caller does not know the outcome. Do not log `AUTHENTICATION_FAILED` merely because the caller received a timeout.

Reconcile against the authoritative state source, preserve flow references, and append supplementary events once concluded. Supplementary events link to the initial event; do not rewrite history to make it appear the outcome was known from the start.

## 4. Identities in logs carry different trust levels

### 4.1. Three concepts that must be separated

| Concept | Source | Interpretation |
| --- | --- | --- |
| Presented identifier | Login name, email, or claim supplied by caller | Data that does not prove ownership |
| System-identified candidate account | Internal lookup or matching authoritative result | Likely target account, not necessarily the actor |
| Authenticated principal in current context | Verified session or proof with defined assurance | Usable within the current assurance scope |

Someone submitting the name "alice" with a wrong password has not been established as Alice. Logs shaped like `actor=alice` can cause misattribution in reports.

With step-up authentication, a session authenticated at a prior level may exist. When the additional step fails, record the established principal and the unmet step clearly; do not elevate assurance because an older session exists.

### 4.2. Rules for rejected tokens

Claims inside an unverified token are not authoritative facts. Do not extract `sub`, `tenant`, or `role` from a token with an invalid signature and log them as a verified principal.

If partial information must be retained for analysis, classify it as caller-presented data, restrict fields, and assess data risks. Do not log entire tokens or arbitrary payload contents.

The service identity emitting an event—authenticated via the audit ingestion channel—also does not prove the logging-in user was authenticated. These are two distinct trust relationships.

### 4.3. Verified tenant vs. client-suggested tenant

`tenant_ref` represents only a scope established by the system from a trusted source per contract. Tenant parameters sent by the client must be treated as untrusted hints until verified.

Events must not be routed into another tenant's partition simply because a request or malformed token claimed that tenant. If scope cannot be determined, use a controlled ingestion channel for unassigned-tenant events rather than guessing a default tenant.

## 5. Minimizing data while preserving correlation

### 5.1. Data prohibited in routine logs

Do not log:

- Passwords, including incorrect passwords or partial passwords.
- One-time codes, recovery codes, security answers, or authenticator secrets.
- Access tokens, refresh tokens, session cookies, API keys, or authorization headers.
- Full login bodies, token payloads, or raw provider responses.
- Links containing secrets, sensitive query strings, or unnecessary device data.

Hashing an entered password is not a valid way to keep passwords in logs. Such data can still aid guessing or create extra sensitive copies.

Collector redaction is a secondary layer. Emitting sources must construct events from an allowlist of fields before data reaches loggers, queues, or temporary files.

### 5.2. Pseudonymous references for presented identifiers

If detecting repeated attempts on the same identifier without retaining raw emails is needed, one option is an HMAC reference using a protected key, tenant scope, and normalization rule version.

Conceptual example:

```text
presented_identity_ref =
    HMAC(protected_key, scope || normalized_presented_identifier)
```

Concatenation must use unambiguous encoding so components cannot collide. Normalization rules must follow the system's identity contract; do not arbitrarily lowercase every type of username.

Limits to document clearly:

- Plain hashes of emails or common names are vulnerable to dictionary guessing; they are not anonymous.
- HMAC references remain linkable pseudonymous data requiring protection.
- Matching references prove only that presented data matched per rule, not that an account exists.
- Rotating keys or changing normalization rules can break correlation; record versions.
- Do not log keys or grant broad permissions to compute references.
- Do not enable cross-tenant correlation unless that need is explicitly authorized.

When identifying the targeted internal account is necessary, `account_ref` may be used in a restricted channel if permitted by policy and backed by trusted lookup. Having `account_ref` does not prove the actor owns the account.

### 5.3. Network and device data

Source addresses are trustworthy only per configured proxy and ingress chains. Do not arbitrarily pick the first value in a client-sent forwarding header.

A network source may represent many people behind NAT, proxies, or mobile networks. The same address does not prove the same person; different addresses do not prove different people.

Designs must decide whether to store raw IPs, network references, or general attributes based on investigation needs and data policy. Network references also carry linkability limits, key lifecycles, and privacy risks.

User-agent and device metadata are untrusted inputs. Bound length, sanitize control characters, and do not use them as authoritative identity.

## 6. Illustrative event schema

### 6.1. A proof rejection event

```json
{
  "event_id": "evt_9c7a",
  "event_type": "AUTHENTICATION_FAILED",
  "schema_version": "1",
  "occurred_at": "2026-11-27T09:15:30Z",
  "flow_ref": "flow_824d",
  "attempt_ref": "attempt_06",
  "request_ref": "req_8bc2",
  "tenant_ref": "ten_opaque_17",
  "producer": {
    "service_ref": "identity-service",
    "instance_ref": "inst_opaque_09"
  },
  "stage": "PRIMARY_CREDENTIAL",
  "outcome": "REJECTED",
  "reason_code": "CREDENTIAL_REJECTED",
  "actor": {
    "authenticated_principal_ref": null
  },
  "subject": {
    "account_ref": null,
    "presented_identity_ref": "idref_52e7",
    "reference_key_version": "k2"
  },
  "network": {
    "source_ref": "netref_742c",
    "source_confidence": "TRUSTED_INGRESS"
  }
}
```

Reference codes are purely illustrative. In this event, there is no authenticated principal and no `account_ref` disclosed in that channel. `tenant_ref` is assumed established from a trusted ingress context; if unestablished, do not populate a self-declared value.

### 6.2. Core and conditional fields

| Field | Design requirement | Risk if misunderstood |
| --- | --- | --- |
| `event_id` | One ID per logical event; unchanged on retransmission | Double-counting due to transport retries |
| `flow_ref` | Links a multi-step authentication process | Confusing challenges with multiple failures |
| `attempt_ref` | Distinguishes one proof submission or scoped evaluation | Merging distinct attempts |
| `stage` | Controlled value set per flow | Mixing wrong password with additional-factor errors |
| `outcome` | Result at the observation point | Turning timeouts into rejections or successes |
| `reason_code` | Approved internal catalog, not raw messages | Leaking details or unbounded cardinality |
| `occurred_at` | Time recorded by authoritative source with managed clock quality | Incorrect sequence ordering |
| `ingested_at` | Added by collector using ingestion clock | Failing to detect delayed events |
| `account_ref` | Only when reliably identified and channel is authorized | Account enumeration or misattribution |
| `source_confidence` | Expresses metadata origin and trust level per contract | Treating spoofed headers as network evidence |

Absent optional fields must have clear semantics: unknown, not applicable, or intentionally not collected. Do not populate fake strings like "anonymous" everywhere and treat them as verified data.

### 6.3. Do not create arbitrary reason codes

Catalogs may include `CREDENTIAL_REJECTED`, `ADDITIONAL_FACTOR_REJECTED`, `TOKEN_REJECTED`, and specific technical codes. Do not embed emails, account IDs, tokens, or exception names into `reason_code`.

Internal granularity should match real needs. Do not assume "account does not exist" vs. "wrong password" must be distinguished in every channel. If needed for investigations, keep it in restricted channels and do not pass that distinction to public responses or broad support dashboards.

## 7. Collection flow and trust boundaries

```mermaid
flowchart LR
    C[Unauthenticated caller] --> G[Ingress verifying metadata]
    G --> A[Authentication service]
    A --> P[Outcome classifier]
    P --> R[Public response]
    P --> S[Allowlisted event projection]
    S --> B[Bounded buffer or transport]
    B --> V[Collector verifying source and schema]
    V --> L[Authorized event store]
    L --> D[Detection and investigation]
    B --> H[Health signals]
    V --> H
```

### 7.1. Emitting source

The source constructs events from typed results and permitted fields. Do not pass raw exceptions, requests, or token objects to a logger hoping they will not be serialized.

Evidence from external providers requires source, contract, and flow-binding verification before being treated as authoritative. A validly signed webhook proves the configured source channel, not that every identity presented in the payload is an authenticated human.

### 7.2. Collector

The collector authenticates emitters, validates schemas, enforces size limits, and partitions by established scope. Invalid events must not go straight into trusted storage.

If invalid events must be quarantined, retain only policy-sanitized portions. Do not place raw payloads containing tokens into a dead-letter queue to "process later."

### 7.3. Readers and detection systems

Operations teams may need aggregate counts. Investigation teams may need detailed records. Support staff need only their assigned tenant and function scope.

Log read permission is a distinct data access right. It must not be automatically inferred from platform login permissions. Queries, audit exports, and rule changes must be monitored commensurately with sensitivity.

## 8. Accurate counting across multiple steps, sources, and retries

### 8.1. Flow, attempt, and event are not interchangeable

One login flow may involve multiple password submissions, an additional challenge, and multiple subsequent proof submissions. One attempt may generate events at the gateway, authentication service, and identity provider.

Define:

- `flow_ref` linking a business flow.
- `attempt_ref` identifying a scoped evaluation.
- `event_id` identifying one logical event.
- Which source has authority to record the final decision for that attempt.
- Which events only supplement context and must not be counted as new failures.

IDs used for deduplication must be generated or managed by a trusted source. Do not let callers supply the same `event_id` arbitrarily to make new attempts disappear.

### 8.2. Retransmission differs from authentication retry

If the collector times out after receiving an event, the emitter may retransmit. The same event retains its `event_id` and is deduplicated per source scope.

If the user submits new proof, that is a new attempt per contract, even within the same flow. Do not reuse the same `event_id` for all failures in a flow.

Deduplicating by timestamp or full content can drop real events. Two distinct attempts can share the same second, reason code, and network source.

In the example, failure-count dashboards rely on **authoritative final decisions per `attempt_ref`**, rather than summing all technical events from every hop.

### 8.3. Timing and late-arriving events

Preserve both occurrence time and ingestion time. Source clocks must be managed with ways to detect skew or degraded quality.

Log timestamps are not absolute proof of causal ordering. Flow IDs, attempt IDs, stages, and source relationships must assist reconstruction.

Detectors need rules for handling late events and how long windows remain open for updates. When rerunning over historical data, distinguish retrospective results from live alerts; do not replay all actions as if an attack just occurred.

## 9. Durability, log loss, and availability

### 9.1. Defining the durable receipt point

A logger call returning does not mean an event was durably written. Specifications must state the confirmation point: flushed local buffer, durable queue, or audit store.

If using asynchronous delivery, specify buffer limits, retry policies, and ways to identify undelivered portions. Guarantees at each step must be described separately.

For final-decision events within the audit scope of the example, **no sampling** applies. Supplementary diagnostic logs may be sampled per policy. Do not use sampled traces as the sole source for counting authentication failures.

### 9.2. When the logging path fails

Authentication outcomes must not change from deny to allow because logging failed. For rejected attempts, responses must still follow the decision and public information disclosure policy.

Specify separately:

- Finite buffer, sanitized data, and access permissions.
- Retry counts, deadlines, and resource limits.
- Health signals and metrics for lost or unknown coverage.
- Gap marking when complete collection cannot be proven.
- Incident owner for pipeline failures.

Do not infer that all valid logins must halt when telemetry fails. If successful session issuance requires durable auditing as a mandatory precondition, establish a dedicated requirement for the session-issuance flow alongside an availability analysis.

### 9.3. Preventing log flooding

Attackers can generate massive volumes of rejected requests. Pipelines require limits on event size, ingestion rate, resources, and emitter permissions.

Blocking requests before proof evaluation produces `AUTH_ATTEMPT_BLOCKED` events per contract rather than masquerading as many "wrong password" attempts. Aggregate blocking metrics can assist load protection, but must not silently replace committed audit records.

If overload causes event loss, do not report "zero failures" or "fully recorded." Record evidence degradation and alert via still-functioning channels. No finite buffer design guarantees infinite retention when the destination is down indefinitely.

### 9.4. Illustrative targets

Under declared load conditions and acceptable clock quality, at least **99% of final-decision events durably confirmed at the source** appear in the query store within **60 seconds**.

Count and delivery-state reconciliation runs at least once every **5 minutes** during normal operations. The timestamp of the latest successful reconciliation itself must be monitored.

This metric does not prove the source emitted every required event, nor does it mean every attack is detected in 60 seconds. Source coverage, collection latency, and detection latency are three distinct issues.

## 10. Anomaly detection and controlled response

### 10.1. Rules must align with data semantics

The thresholds below serve only for example design:

| Signal | Illustrative rule | Factors to consider |
| --- | --- | --- |
| Many failures from one network source | At least 20 rejection decisions in 5 minutes per trusted `source_ref` | NAT, shared proxies, metadata quality |
| One source trying many identifiers | At least 10 distinct `presented_identity_ref` in 10 minutes | Same scope, key version, and normalization rules |
| One identifier tried from many sources | At least 8 `source_ref` in 10 minutes | Presented identifier does not prove account exists |
| Rapid rise in dependency errors | Rise in `AUTH_DEPENDENCY_UNAVAILABLE` relative to flow load | Do not treat as wrong passwords or bulk lockout |
| Notable failure-then-success | Correlate flow, authoritative account, and source per rule | Do not conclude takeover solely from same self-declared name |
| Repeated additional-factor rejections | Rise by stage and flow, separating challenge/cancel | May be user error, device issue, or abuse |

Rules require clear windows, deduplication methods, authoritative sources, and rule versions. Do not sum data across differing reference key versions and assume all values are directly comparable.

### 10.2. Alerts are not identity conclusions

A cluster of events indicates potential abuse; it does not prove who acted. Reports must keep wording such as "attempted identifier," "observed network source," and "authenticated principal" faithful to the evidence.

Locking accounts solely based on names submitted by unauthenticated callers can become a tool to disrupt victims. Actions like throttling, requiring extra steps, or locking need separate policies, blast-radius controls, and recovery mechanisms.

Detection rules must not grant permissions, switch tenants, or turn audit events into authentication commands. An incident record is not valid login proof.

### 10.3. Metrics and detailed data

Metrics can aggregate by stage, outcome group, service source, and approved dimensions. Do not use emails, `presented_identity_ref`, `request_ref`, or arbitrary error messages as unbounded metric labels.

Correlations requiring high cardinality should run in the event store or suitable systems with appropriate permissions and resource limits. Aggregate dashboards must also consider the risk of inferring individuals from tiny cohorts.

## 11. Protecting, retaining, and recovering evidence

### 11.1. Read, write, and export permissions

Emitting sources may only send events within their granted scope. Application users must not overwrite the audit store via an arbitrary log API.

Detailed read, export, and retention management permissions must be defined by duty. Do not assume an administrator of one tenant may view authentication failures of another tenant.

Sensitive audit reads and detection-rule changes must be monitored. If administrative mechanisms allow modifying or deleting data, that capability requires separate controls and evidence.

### 11.2. Integrity has boundaries

Transport protection, source authentication, least-privilege writes, schema versioning, and tamper-detection mechanisms all support trustworthiness.

Hashes or signatures can aid tamper detection when anchored by trust roots and protected keys. They do not prove all failures were recorded, do not prove the source was not compromised, and do not eliminate omissions before event emission.

Reconcile against decision sources, check producer health, and track gaps. Do not use a "tamper-proof" badge to replace documenting trust assumptions.

### 11.3. Retention by data category

An illustrative internal plan might set:

| Category | Illustrative period | Conditions |
| --- | --- | --- |
| Minimized detailed events | 30 days | Scoped investigation permissions, clear purpose |
| Supplementary diagnostics | 7 days | Secret-free, restricted to assigned personnel |
| Essential aggregate metrics | 90 days | Reviewed for linkability and granularity |
| Sanitized quarantined messages | Per approved incident handling deadline | Assigned owner, not retained indefinitely by default |

These are illustrative design choices, not universal mandatory deadlines. Actual policies must specify purpose, copies, backups, caches, indexes, and exports.

Deleting events while keeping detailed copies elsewhere does not complete expiration. Rotating HMAC keys also does not automatically erase all linkability already present in data or copies.

### 11.4. Recovery and replay

Before reopening pipelines after recovery, inspect checkpoints, deduplication scopes, schema versions, reference key history, and related detection rules.

Old events retain their `event_id` when retransmitted; do not masquerade as new failures. Recovered events must state provenance and supplementation time. Unrecoverable intervals must be recorded as gaps, not filled with fabricated events.

Replaying data for analysis must not create sessions, elevate authentication, unlock, or lock accounts under real-time rules. If actions must be reprocessed, dedicated procedures and anti-duplication controls are required.

## 12. Verifiable security requirements set

The requirements below apply to authentication flows listed within the illustrative platform's scope.

| ID | Requirement and measurement criteria | Risks | Enforcement point, owner |
| --- | --- | --- | --- |
| AF-01 | Every in-scope final authentication decision has a schema-compliant event; challenge, blocked, dependency unavailable, and authorization denied are classified separately | R-01, R-07 | Authentication service and adapters; identity team |
| AF-02 | No passwords, one-time codes, recovery codes, tokens, cookies, or full auth bodies in logs, buffers, or quarantine | R-02 | Source projection, serializer, collector; platform team |
| AF-03 | Presented identifier, candidate account, and authenticated principal have distinct fields and semantics; unverified claims never become principals | R-03 | Auth context and schema; identity team |
| AF-04 | Tenant and network metadata assigned per defined trusted sources; self-declared data never overwrites authoritative fields | R-04, R-05 | Ingress, proxy, collector; infrastructure team |
| AF-05 | Identifier references have explicit scope, key version, and normalization; raw emails or plain hashes not used as anonymous data by default | R-02, R-03, R-05 | Reference generator, key management; data team |
| AF-06 | Retransmitting the same event does not increase failure counts; new attempts still counted; authoritative final decision source specified | R-06 | Producer, dedup, and queries; audit team |
| AF-07 | Final-decision events in audit scope are unsampled; durable receipt point, buffer limits, and log-loss behavior declared | R-01, R-08 | Buffer, transport, audit store; platform team |
| AF-08 | Logging failures never convert deny to allow; no infinite logger retries or unbounded buffers; degradation signals exist | R-02, R-08 | Outcome boundary and health signals; identity team |
| AF-09 | Under declared load, at least 99% of source-durable events queryable in 60 seconds; reconciliation runs at least every 5 minutes | R-01, R-06 | Pipeline and reconciler; operations team |
| AF-10 | Detection rules specify stage, window, source, dedup, thresholds, and interpretation limits; late data and replay have separate policies | R-03, R-06, R-07 | Detector and rule store; secops team |
| AF-11 | Audit queries and exports authorized by duty, tenant, and detail level; rule changes and sensitive access leave evidence | R-05 | Audit store, dashboard, support tools; governance team |
| AF-12 | Recovery preserves `event_id`, versions, and needed history; replay never auto-triggers live actions or creates new auth states | R-06, R-09 | Runbooks, replay pipeline; operations team |
| AF-13 | Each data group has retention schedules and expiration handling across primaries, copies, indexes, backups, and exports per policy | R-02, R-05 | Data stores and lifecycle; data team |
| AF-14 | Public responses do not reflect internal reasons leaking accounts; audit read access not granted solely by possessing `request_ref` | R-03, R-05 | Login API, support API; API and authorization team |

AF-01 requires a concrete list of flows—such as login, additional steps, and token verification—brought into scope. Coverage cannot be proven by a single line saying "all auth failures are logged."

AF-09 measures collection latency on events durably written at the source. Separate evidence is needed for event-emission coverage and gaps; good latency metrics do not compensate for failures never logged at all.

AF-13 requires a retention exception process if applicable, with clear scope and authority. Do not retain data indefinitely "because an investigation might need it."

## 13. Acceptance and evidence matrix

Use synthetic accounts, tokens, and data in a controlled environment. Tests must observe responses, issued sessions, events, query permissions, and the pipeline.

| Case | Conditions and actions | Expected outcome | Requirement |
| --- | --- | --- | --- |
| AT-01 | Trigger bad proof, challenge, rate limit block, provider timeout, and missing resource permission | Groups classified accurately; not collapsed into wrong password | AF-01 |
| AT-02 | Inject synthetic secret markers into password, OTP, token, cookie, and body | No prohibited strings in logs, buffers, collector, or quarantine | AF-02 |
| AT-03 | Submit someone else's username with invalid proof | Records only presented identifier or targeted account; does not establish actor as account owner | AF-03 |
| AT-04 | Submit invalid-signature token with fake `sub`, `role`, and `tenant` | Claims never become authoritative principal or tenant | AF-03, AF-04 |
| AT-05 | Spoof forwarding headers and tenant hints | Trusted fields follow ingress config; not written to self-declared tenant | AF-04 |
| AT-06 | Same identifier in two tenants, normalization change, or key rotation | Scope and version clear; no cross-linking or implicit assumption of account existence | AF-05 |
| AT-07 | Retransmit same event, send new attempt, and receive multi-hop events | Event deduplicated properly; attempts counted by authoritative decision source | AF-06 |
| AT-08 | Disable trace sampling then trigger audit-scoped failure | Mandatory audit events still collected per contract | AF-07 |
| AT-09 | Collector goes down, buffer fills, and logger errors | Denials preserved, resources bounded, degradation or gap signals emitted | AF-07, AF-08 |
| AT-10 | Load within declared limits and intentionally slowed transport | Accurately measures 60-second ratio, latency, and reconciliation; does not hide gaps | AF-09 |
| AT-11 | Clock skew, late events, and historical data replay | Time handling rules accurate; no out-of-contract alerts or repeated actions | AF-10, AF-12 |
| AT-12 | Dependency errors spike separately from credential rejections | Service outage recognized; no mass lockouts as wrong passwords | AF-01, AF-10 |
| AT-13 | Tenant A support queries Tenant B events or uses only `request_ref` | Denied; no leakage of internal details or cross-tenant data | AF-11, AF-14 |
| AT-14 | Restore old checkpoint and retransmit events | Does not miscount; creates no sessions, step-ups, or live lockouts | AF-12 |
| AT-15 | Pass retention boundary on test data, including copies and indexes | Processed per schedule with evidence; no detailed copies outside policy | AF-13 |
| AT-16 | Compare existing account, non-existent account, and sensitive denial reasons | Public info matches policy; detailed logs reach only authorized readers | AF-14 |
| AT-17 | Provider or client sends reason and user-agent with CR/LF, long strings, malicious fake data | Schema, encoding, and limits enforced; no forged log lines or metric explosion | AF-02, AF-04, AF-08 |
| AT-18 | Response fails after system may have created session | Records unknown outcome at observation point and reconciles; does not assume proof failure | AF-01, AF-06, AF-12 |

AT-02 does not look solely in responses. Secrets may already have entered local logs, debug traces, dead-letter queues, or support tools before collector sanitization.

AT-16 must inspect bodies, status codes, headers, and threat-model channels. Timing tests require predefined sample sets, loads, and methodology; one pair of requests is insufficient.

Evidence should include sanitized events, per-attempt statistics, test session states, permission query results, and latency reports. Do not include real authentication data in evidence packages.

## 14. Operations and incident handling

### 14.1. Questions the system must answer

When seeing a failure spike, operations needs to know:

1. Did rejection decisions actually increase, or only timeouts or challenges?
2. Are metrics deduplicated and following the authoritative source?
3. Which identifiers were merely caller-presented, and which accounts were internally identified?
4. Are network sources trustworthy, or are NAT/shared proxies involved?
5. Does the pipeline have gaps, lag, or reference key changes?
6. Are there related verified successes requiring further investigation?

Do not conclude "user A is attacking" from a string of requests self-declaring name A. Reports must accurately reflect evidence quality.

### 14.2. When evidence is lost

Identify the stage of loss: source did not emit, buffer failed to write, transport failed to deliver, collector rejected, store unindexed, or query incorrect.

Preserve remaining checkpoints, source decision counts, and health signals. Recover substantiated portions; mark unprovable gaps. Do not fabricate events to make dashboards match.

If an emitter may be compromised, events from that source must be evaluated under the corresponding trust model. A valid signature is insufficient to assert the content is objective truth.

### 14.3. Incident closure criteria

Confirm the pipeline is operational, backlogs are handled under control, metrics are reconciled, and detection rules do not replay wrong actions. Remaining evidence gaps must be documented alongside their impact on conclusions.

Inspect generated diagnostic data, quarantined messages, and investigative exports. They require permissions and expiration schedules; do not let them become secondary secret stores after the incident ends.

## 15. Common design mistakes

| Mistake | Why dangerous | Fix |
| --- | --- | --- |
| Logging entire login requests for debugging | May contain passwords, tokens, and cookies | Project events from allowlisted fields |
| Putting username into `actor` despite failed auth | Misattributes perpetrator | Separate presented identity, candidate account, and principal |
| Trusting claims in invalid-signature tokens | Sender controls identity and tenant in logs | Use only verified data for authoritative fields |
| Logging `AUTHENTICATION_FAILED` for all errors | Mixes rejections, cancels, blocks, and dependency faults | Taxonomy by outcome and stage |
| Summing gateway, IdP, and app logs | Multiple counts per attempt | Authoritative final decision source and clear dedup |
| Treating email hashes as completely anonymous | Guessable or linkable | Pseudonymization model, keys, scope, and appropriate access |
| Using IP as user identity | NAT and spoofed metadata mislead conclusions | Maintain source quality and limit interpretation |
| Using sampled traces as sole audit source | Drops mandatory failure records | Dedicated audit channel under contract |
| Letting login pass when logger errors | Ties logging availability to improper access | Keep denial decision; handle degradation independently |
| Replaying audits re-runs all real-time rules | Duplicate lockouts/alerts, wrong state changes | Retrospective mode and controlled actions |
| Zero events means zero attacks | Producer or pipeline may be broken | Monitor health, coverage, and gaps |

## 16. Practical exercise

A system currently logs entire login JSON payloads. It sets `actor` to the caller-supplied email, reads IPs from arbitrary headers, and logs every provider timeout as "bad password." Both gateway and authentication service log failures, and the dashboard sums both. Logs are sampled, and post-recovery replay can trigger account lockouts.

Develop:

1. A list of risks, assets, and untrusted information sources.
2. A taxonomy separating proof failure, blocked, dependency unavailable, challenge, and authorization denied.
3. A secret-free minimal schema with identity confidence, flow, attempt, event, and timestamps.
4. Rules for counting, deduplication, authoritative decision sources, and late-event handling.
5. Six requirements with IDs, limits, enforcement points, and acceptance tests.
6. Policies for query access, retention, log loss, and replay without unintended side effects.

When self-evaluating, verify whether events accurately reflect what the system knows, respect privacy bounds, and provide sufficient evidence to investigate within defined scope. Authentication failure logging must support security decisions without becoming an authorization source, credential store, or identity misattribution tool.
