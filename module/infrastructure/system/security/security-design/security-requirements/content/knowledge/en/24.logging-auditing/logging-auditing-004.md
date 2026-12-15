# Authorization failure

## 1. An authorization denial is an event that must be explainable

An authorization failure is a situation where an operation is not performed because authorization conditions are not met, or the permission evaluation process cannot complete. In logging and auditing, these two causes must be clearly classified rather than logging a single "access denied" line for both.

For example, an authenticated user calls an API to read someone else's document. Denying the request is the right behavior. However, the organization also needs to know:

- Which actor requested which action?
- Where was the decision made, and based on which policy version?
- Was it missing permission, wrong tenant, or inability to obtain a decision?
- Was the action actually blocked?
- Is there a pattern of probing multiple resources or higher privileges?
- Did the event reach an investigable destination reliably?

OWASP lists access control failures among events to record and requires defining logging by risk starting from the design phase. That does not mean every denial is an attack. [OWASP Logging Cheat Sheet, Which events to log](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#which-events-to-log).

The goal of this lesson is to translate the need to observe authorization failures into concrete requirements for content, scope, completeness, timing, protection, and verification.

**Auditing does not replace enforcement.** A record stating DENY does not prove data remained confidential if the application still returns content or executes side effects afterward.

## 2. Classify accurately before emitting an event

### 2.1. Separating identity, permission decisions, and dependency errors

| Situation | Required classification | What must not be inferred |
| --- | --- | --- |
| Cannot verify credentials | Authentication failure or corresponding state | Do not assign an authenticated principal |
| Valid principal lacking action permission | Authorization denied | Do not assume the principal has malicious intent |
| Mismatched tenant or resource relationship | Authorization denied per policy | Do not disclose information about another tenant or owner |
| Policy decision service unavailable | Authorization evaluation unavailable or indeterminate | Do not claim the user was verified to lack permission |
| Policy response from wrong source or malformed | Decision validity error | Do not convert to ALLOW |
| Invalid input data | Validation failure | Do not automatically call it an authorization failure |
| Resource not found | Result per resource contract and concealment policy | Do not infer every 404 is an authorization failure |
| Rate limiting rejects before permission evaluation | Rate-limit event | Do not pretend an authorization decision occurred |

Within this lesson's scope, the event group covers permission denial decisions and related permission-evaluation errors. Each group must have its own event type and reason code.

If policy dictates denying when permissions cannot be verified, you may simultaneously record reason UNAVAILABLE and enforcement outcome NOT_EXECUTED. Do not change the reason to MISSING_PERMISSION merely because the caller receives the same response.

### 2.2. HTTP status codes are not the sole source of truth

403 commonly indicates the server refuses to fulfill a request. However, HTTP permits using 404 to avoid disclosing the existence of forbidden resources. [RFC 9110, Section 15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.4).

Consequently, a log collector counting only 403s may miss denial decisions concealed as 404s. Conversely, a proxy or other control might return 403 before business authorization evaluation occurs.

APIs with batches or errors inside response bodies also need dedicated event semantics. Do not infer authorization outcomes solely from the transport status code of the entire request.

### 2.3. Internal reasons differ from public messages

Protected audits may require codes such as MISSING_ACTION_PERMISSION or TENANT_SCOPE_MISMATCH.

Callers may receive only a generic message and a safe tracking code. Do not put owner names, lists of missing roles, or resource contents into unauthorized responses.

Even internal audits must not assert that a resource exists if the system has not checked that fact. Distinguish verified information from values the caller merely requested.

## 3. From threat model to logging requirements

| Threat or flaw | Consequence | Requirement target |
| --- | --- | --- |
| Probing many unauthorized resource IDs | Enumeration or exploitation of object controls | Actor, action, target reference, and sequence correlation |
| Workload using privileges beyond its duty | Credential abuse or misconfiguration | Accurate service identity and delegation context |
| Logging only in the UI | Misses direct API calls | Emitted from trusted enforcement points |
| Caller spoofing actor or request ID | Audit blames wrong party or deduplicates wrongly | Authoritative fields taken from verified context |
| Overly detailed reasons | Leaks permission structure and resources | Separate public data from privileged audits |
| Input strings forging fake log lines | Corrupts evidence or misleads investigators | Schema, encoding, bounds, and safe rendering |
| Pipeline drops events | Fails to detect permission-probing sequences | Durability, reconciliation, and gap alerts |
| Retries create multiple copies | False alerts or wrong counts | Stable Event ID per logical event and duplicate handling |
| Every DENY triggers high-severity alert | Alert fatigue | Context-, sensitivity-, and sequence-based analysis |
| Disabling logger to reduce load | Blindness precisely during exploitation | Explicit failure behavior; never silently drop mandatory audits |
| Operator modifies or deletes logs | Loss of investigative trust | Separation of duties and integrity protection |
| DENY logged while action still runs | False sense of security | Verify both events and business outcomes |

A logging requirement must connect risks to emission points, required content, owners, and evidence. A logger name or a log-level config line is insufficient.

## 4. Scope and event unit

### 4.1. Emit at authoritative enforcement points

Checkpoints may exist at gateways, applications, resource services, workers, or message consumers. Inventory the locations that actually decide whether an action executes.

Frontends may log UX telemetry, but hiding a button is no proof that a direct call was denied.

The decision point and enforcement point may be separated. When so, know who generated the decision, who enforced it, and the relationship between the two records.

### 4.2. One request may produce multiple decisions

A batch request may contain both permitted and denied objects. Describe outcomes at the item level or in semantically consistent groups—do not use a single "request succeeded" line to hide failures.

If policy blocks the entire batch when one part is denied, the audit must reflect that rule and the enforcement outcome.

For streams or long-lived connections, a denial on a later message may differ from an allow at handshake. Inventory must cover actual re-evaluation points.

### 4.3. Do not count every function call as a separate attempt

One decision may traverse multiple functions or read caches repeatedly. If all emit identical audit events without distinction, permission-probing metrics will be inflated.

Define:

- A request or interaction at the business level.
- One logical permission evaluation.
- One decision enforcement.
- Transport duplicates or diagnostic records.

A cache hit can still produce a denial decision for a new request. Do not skip emitting the event just because the policy service was not called this time.

## 5. Event content must suffice for accountability

### 5.1. Schema by investigative questions

| Field group | Content to specify | Pitfalls to avoid |
| --- | --- | --- |
| Event identification | Event ID, type, and schema version | Letting caller determine the dedup ID |
| Time | Decision time, recording time, and ingestion time | Using one timestamp for all stages |
| Source | Service, instance, and enforcement point | Knowing only a log filename |
| Actor | Identity type and verified reference | Using request username as true identity |
| Delegation | Initiator, workload, and effective principal if any | Merging everything into a vague `user` |
| Tenant | Trusted scope of actor and decision | Using caller-declared tenant as permission proof |
| Action | Normalized business action name | Only HTTP method or screen name |
| Resource | Type and needed reference | Resource content or owner info beyond permission |
| Decision | DENY, INDETERMINATE, or defined state | Calling every error missing permission |
| Reason | Code from a managed value set | Concatenating strings containing secrets or arbitrary data |
| Policy | Version and decision source | Logging only role name without knowing when it applied |
| Enforcement | Whether action was blocked and response outcome | Equating decision with actual side effect |
| Correlation | Interaction, decision, and trace references | Using one ID for all purposes |
| Analysis context | Actor category, sensitivity, and appropriate trust level | Collecting every header just in case |

Not every field has a value in every situation. The schema must define mandatory fields, appearance conditions, unknown states, and omission reasons.

Do not insert fake data like `actor=admin` merely to pass schema validation.

### 5.2. Initiating actor and effective principal

A human may request a task through a workload, or a service may act on behalf of another principal.

Audits must preserve this relationship when it exists. Recording only service identity can lose accountability for who initiated it. Recording only the user can miss a compromised workload.

Record only delegation information verified by the system. A self-claimed "on behalf of" header is not evidence.

### 5.3. Tenant and unverified targets

A caller may request a resource ID that does not exist or belongs to another tenant.

A safely handled `requested_resource_ref` may be recorded to investigate probing sequences, but do not attach `owner_tenant` if the system has no basis or need to know it.

If the enforcement point denies before reading the resource, use a status such as `NOT_EVALUATED` for existence. Do not infer `EXISTS` just because an ID appears in the URL.

Cross-tenant details, if truly needed for investigation, require separate read permissions and purpose. They should not appear in every dashboard copy.

### 5.4. Reason codes and versions

Example internal code set:

~~~text
MISSING_ACTION_PERMISSION
RESOURCE_SCOPE_MISMATCH
TENANT_SCOPE_MISMATCH
POLICY_EXPLICIT_DENY
AUTHORIZATION_DEPENDENCY_UNAVAILABLE
POLICY_RESPONSE_INVALID
~~~

Rules are needed to map causes to codes, version changes, and handle unknown codes.

A reason is a point-in-time evaluation result, not a permanent label on the user. Someone lacking permission today may be validly granted permission later.

## 6. Structured event example

The example below uses synthetic data. The enforcement point verified the principal but denied for missing action permission before reading the specific object.

~~~json
{
  "schema_version": "1",
  "event_type": "authorization.denied",
  "event_id": "evt-demo-0001",
  "occurred_at": "2026-11-27T02:00:00.125Z",
  "recorded_at": "2026-11-27T02:00:00.126Z",
  "producer": {
    "service": "document-service-demo",
    "instance": "instance-demo-01",
    "enforcement_point": "document-read-gate"
  },
  "actor": {
    "type": "human",
    "subject_ref": "subject-demo-01",
    "authentication_state": "VERIFIED"
  },
  "tenant_ref": "tenant-demo-a",
  "action": "document.read",
  "resource": {
    "type": "document",
    "requested_ref": "resource-demo-09",
    "existence": "NOT_EVALUATED"
  },
  "decision": {
    "outcome": "DENY",
    "reason_code": "MISSING_ACTION_PERMISSION",
    "policy_version": "policy-demo-v7",
    "source": "LOCAL_EVALUATION"
  },
  "enforcement": {
    "effect": "NOT_EXECUTED",
    "public_response_status": 404
  },
  "correlation": {
    "interaction_id": "interaction-demo-01",
    "decision_id": "decision-demo-01",
    "trace_ref": "trace-demo-01"
  }
}
~~~

Status 404 is an illustrative response choice under a resource concealment policy, not a requirement that every system use 404.

IDs prefixed with `demo` do not prescribe production ID generation algorithms. Real systems must meet chosen uniqueness scope, size, validity, and linkability criteria.

### 6.1. What the example excludes

There are no Authorization headers, cookies, passwords, raw JWTs, request bodies, or document contents.

Reference codes help link events but can still relate to a person. They do not turn audits into public or anonymous data.

If source address analysis is needed, define trusted sources, access rights, and retention. Do not assume every caller-sent `X-Forwarded-For` is the true address.

### 6.2. Variants that must be specified

If the policy service fails, event type and reason must reflect inability to evaluate. Do not copy the example verbatim and let `DENY` mask infrastructure errors.

If policies come from cache, include relevant source and version. If there are multiple enforcement points, link decisions rather than writing indistinguishable lookalike events.

For batches, grouped outcomes with counts and protected detail references may be needed. Do not build an unbounded payload containing the entire resource list.

## 7. Untrusted inputs and data limits

### 7.1. Structured logging still requires safe handling

Caller-controlled data may include newlines, delimiters, JSON-like strings, or content mimicking a system event.

Serialize per schema using appropriate mechanisms rather than concatenating free-form log lines. Collectors and investigation screens must also treat content as data without executing or interpreting it as control formatting.

A string escaped when written is not necessarily safe if a log viewer decodes and injects it directly into HTML.

### 7.2. Per-field length limits

Define lengths, types, and rules per field, plus an overall event size limit.

Do not truncate the serialized JSON string to fit size limits, as that can corrupt structure or drop mandatory fields.

Nor should critical identifiers be truncated in ways that create collisions while still treated as exact IDs. Use safe references, oversized-value indicators, or dedicated protected handling paths.

Distinguish byte limits from character limits during capacity design. Vietnamese or Unicode data can occupy more bytes than visible characters.

### 7.3. Do not escalate privileges just to enrich logs

A request lacking permission to read a resource should not cause the logger to read the whole resource to record a detailed reason.

Logging must use authorized context and required metadata. Enriching logs via other services also requires permission, purpose, and failure-bound controls.

Audits must not become an alternate read path for users lacking permission on the main API.

### 7.4. Identifying data and fingerprints

Hashing an ID with a small value domain does not prevent guessing or correlation. If using keyed reference mechanisms, design key permissions, scope, versions, and investigative usability over time.

Do not pick a technique merely to label logs "anonymized." Evaluate remaining data, combinations, and who can read them.

## 8. Event correlation, retries, and ordering

### 8.1. Event ID differs from interaction ID

One interaction can produce multiple decisions. Each logical event needs a distinct identifier; retransmission duplicates retain the same event ID per contract.

Caller-supplied request IDs can be useful as validated correlation data, but should not serve as the sole key for dropping events. Attackers can intentionally reuse them.

Two independent permission attempts must not be merged into one solely due to sharing a URL or an uncontrolled request ID.

### 8.2. Deduplication must not lose meaning

Pipelines may deliver duplicates. Analytics stores need deduplication rules scoped accurately by producer and event ID.

Do not promise "exactly once" if the architecture only provides retries and windowed deduplication. State the window, residual behavior, and reporting method.

Do not count transport duplicates as multiple actor actions. Simultaneously, do not drop distinct repeated attempts made by an actor.

### 8.3. Multiple timestamps

`occurred_at` is the decision time at the producer; `recorded_at` is the write time per producer definition; `ingested_at` should be established by the receiving side.

Distinct timestamps help detect late-arriving events and pipeline backlogs. Do not let producers self-declare the central store's ingestion timestamp.

Timestamp order is not always causal order. Determining whether a DENY occurred before or after a permission change requires policy versions, provenance, and clock skew bounds.

## 9. Pipeline, durability, and logging failure behavior

### 9.1. Defining each success level

~~~mermaid
flowchart LR
    A["Enforcement point denies action"] --> B["Construct event per schema"]
    B --> C["Durable write or durable buffer per contract"]
    C --> D["Controlled transport"]
    D --> E["Queryable audit store"]
    E --> F["Analysis and alerting"]
    G["Health monitoring and reconciliation"] --> C
    G --> D
    G --> E
~~~

"Log object created," "logger called," "enqueued," "durably written," "reached store," and "queryable" are distinct milestones.

Clarify which milestone the API or library confirms, which failure models are tolerated, and who monitors gaps between milestones.

Do not assume writing to stdout means durable persistence. Outcomes depend on runtime, collector, buffers, and operational contracts.

### 9.2. Logging failure must not turn DENY into ALLOW

If the application fails to log a denial event, the prohibited action must still not execute. Do not return success or leak data as a way to bypass a logger error.

Nor should the logging path block indefinitely and exhaust application resources. Timeouts, bounded queues, and explicit error policies are required.

For an inherently denied operation, logging has no authority to alter business state or retry under a stronger identity.

### 9.3. Bounded durable buffers

If the central store fails, writing may continue into a protected buffer per design.

Specify:

- Durability across restarts and committed storage failure modes.
- Capacity, event size, and emission rate.
- Read permissions, encryption, and retention policies of the buffer.
- Retries, duplicate prevention, and required ordering checks.
- Alerting when backlogged or nearly full.
- Behavior when writes are no longer possible.

RAM buffers do not guarantee survival across restarts. Local disks alone also do not survive full-node loss if the failure model requires surviving that.

### 9.4. Do not promise infinite completeness

To record every decision within a load range, define that range.

For example, if a cluster must withstand 1,000 events per second for 900 seconds during a central store outage:

~~~text
Minimum events to absorb = 1,000 × 900 = 900,000

Minimum payload storage =
    event count × maximum event size

Actual capacity must also include:
    metadata, journal, indexes, headroom, and replication model
~~~

These numbers are educational assumptions, not a universal configuration for every system.

If the model is exceeded, shed load or control intake as planned, emit alerts, and accurately report evidence gaps. Do not silently drop logs while claiming 100% completeness.

Rate limiting before permission evaluation has its own event type. Existing DENY decisions must not be relabeled "rate limit" merely to avoid logging obligations.

### 9.5. Sampling and aggregation

Sampling may suit certain observability data, but does not automatically suit mandatory audits.

If requirements demand each denial decision in scope, dashboards may display aggregates, but originals must be handled per that contract.

An aggregation requires semantics: scope, window, count, and limits. It cannot replace per-instance details when investigation requirements need them.

Log-flooding protections must not become a kill switch disabling all logging during suspicious activity spikes.

### 9.6. Reconciliation and gap detection

Compare decision counts at enforcement points, durably written events, ingested counts, and post-dedup counts.

Units and time intervals must match. If one side counts requests while the other counts batch items, discrepancies do not automatically indicate lost logs.

Counters, sequences, or watermarks can help detect anomalies. However, if both counters and logs are produced by the same compromised process, agreement between them does not prove absolute completeness.

Independent verification sources and trust models must be stated when higher assurance is required.

## 10. Behavioral detection must rely on context

### 10.1. One DENY does not equal an incident

A user may open an old link after a role change. A UI may still show an old button while policies updated. A workload may also be misconfigured.

These situations still warrant logging and handling, but not every event should default to the highest severity.

Distinguish event severity, action sensitivity, data confidence, and post-correlation alert severity.

### 10.2. Patterns that may require detection

| Pattern | Hypothesis to consider | Dependent data |
| --- | --- | --- |
| Many target references in a short time | Resource enumeration or client bug | Principal, action, tenant, and safe references |
| Calling admin actions outside duties | Privilege escalation attempt or misconfiguration | Actor category and action classification |
| Many tenant errors | Misintegration or cross-tenant access | Trusted tenant context |
| Spike in denials after deploy | Policy bug or route changes | Application and policy versions |
| Multiple workloads failing evaluation | Shared dependency outage | Infrastructure error codes and enforcement points |
| Suspicious DENY-then-ALLOW sequence | Privilege change, bypass, or legitimate change | Related events and policy change history |

This table lists analytical hypotheses, not automated conclusions about actors.

### 10.3. Example measurable rule

Suppose an illustrative rule is chosen:

~~~text
Within a 60-second sliding window:
    same trusted principal
    same tenant and action group
    at least 20 distinct authorization.denied decisions
    targeting at least 10 distinct target references

=> generate an alert within at most 60 seconds
   from when the analytics store holds enough valid qualifying events
~~~

Transport duplicates must be removed before counting. Distinct target references do not prove those resources actually exist.

Reference mechanisms must retain sufficient linkability for the analysis window while respecting privacy limits.

Alert receipt time differs from behavior occurrence time. If the pipeline lags, transport latency must be included when evaluating end-to-end detection capability.

### 10.4. Avoiding automated responses that cause false disruption

An alert rule does not automatically justify locking every account or blocking an entire tenant.

Response measures require dedicated policies, appropriate confidence, and false-positive recovery paths. Do not use IP as definitive human identity when proxies, NAT, or unverified sources exist.

To detect DENY-then-ALLOW sequences, corresponding allow events and permission-change histories must exist. Do not promise a detector when required input data is not yet collected.

Test both synthetic attack patterns and benign high-denial activities, such as right after a legitimate role change.

## 11. Protecting audits and limiting usage

### 11.1. Read permissions differ from write permissions

Applications may need to emit events without needing permission to modify or delete history in the audit store.

Support staff for one tenant do not automatically get to view all actors and resources of another tenant. Collector operators also do not inherently get permission to export all logs.

Scope permissions, usage purpose, permission duration, and audit sensitive accesses or critical configuration changes.

### 11.2. Integrity limits must be understood accurately

Append-restricted storage, verification chains, signatures, or similar mechanisms can help detect certain modifications.

Do not treat a plain checksum as proof against someone permitted to edit both content and checksum. Nor treat a signed event as proof a compromised producer told the truth.

Distinguish post-write tamper detection, sender verification, and completeness proof. Those three goals are not automatically satisfied by one mechanism.

### 11.3. Logs are data with a lifecycle

Actor references, IPs, access histories, and targets can be sensitive information in context.

Specify purpose, owner, retention period, export rules, and copy handling. Buffers, backups, and downloaded analysis files also fall within management scope.

Do not keep logs forever simply because they might be needed for future investigations. Conversely, do not delete early when active retention or preservation holds apply.

If logging access to the audit store itself, design the architecture to avoid infinite logging loops. Administrative auditing must have scoped events and controlled write paths.

## 12. Measurable requirements set for an illustrative system

### 12.1. Scope and assumptions

Assume a multi-tenant platform with a document API, command-processing workers, and an admin portal. An inventory identifies mandatory authorization enforcement points.

Illustrative selections:

- Each logical denial decision has a corresponding event; mandatory audits are unsampled.
- When the pipeline is healthy, events are queryable in the audit store within 30 seconds of the decision milestone.
- Design tolerates a 15-minute central store outage at up to 1,000 events/second total load per defined distribution model.
- Maximum event size is 2 KiB; required fields fit within limits via schema and processing rules.
- The sample rule in section 10 alerts within 60 seconds after sufficient valid events reach the analytics store.

These are engineering assumptions for illustration, not universal mandatory thresholds. Failure models, per-node load, headroom, durability, and clock-skew bounds must be defined in deployment specs.

### 12.2. Requirements and acceptance criteria matrix

| ID | Security requirement | Acceptance criteria |
| --- | --- | --- |
| AF-01 | Denied actions never execute even if logging fails | No unauthorized content returned, business state written, or prohibited side-effect commands issued in DENY and logger-error cases |
| AF-02 | Separate authentication failures, authorization denials, evaluation errors, and business errors | Event types and reasons reflect cause; UNAVAILABLE is not labeled as verified missing permission |
| AF-03 | Every logical denial decision at inventoried points has a valid event within committed load and failure scope | Reconcile decision IDs in test suite; never skip events for "trusted" actors or cache hits |
| AF-04 | Events have schemas, mandatory fields, and trusted data provenance | Verify actor, tenant, action, reason, policy, enforcement point, and unknown states; inputs never overwrite authoritative fields |
| AF-05 | Exclude credentials, full profiles, or resource contents from routine events | Secrets injected in headers, queries, and bodies do not enter logs; free-text fields handled per schema |
| AF-06 | Transport retries neither inflate decision counts nor drop distinct attempts | Same event ID handled per dedup contract; distinct decisions never merged by caller request ID |
| AF-07 | When pipeline is healthy, events queryable within 30 seconds from decision | Measured from trusted `occurred_at` to store queryability, accounting for clock bounds; not just queue ACK |
| AF-08 | During a 15-minute outage at defined load, no mandatory events lost per chosen durability model | In-model component restarts lose no data; backlog forwarded and reconciled after recovery |
| AF-09 | Sample rule counts distinct decisions and alerts within 60 seconds once valid data suffices | Duplicates do not trigger false thresholds; alerts have proper scope, timestamps, and evidence links |
| AF-10 | Audits protected against unauthorized access and modification | Writers cannot alter history per granted permissions; readers scoped by tenant and purpose; critical config changes leave trails |
| AF-11 | Events, buffers, exports, and backups have defined owners, purposes, and retention | No inventoried copy lacks rules; expiration and holds verified not to violate applicable obligations |
| AF-12 | Lost write capability, exceeded backlogs, or unreconciled gaps are observable | Dedicated indicators and escalation paths exist; never claim 100% completeness when unexplained gaps exist |

AF-03 and AF-08 are verified only within the stated model. When load or outages exceed guaranteed scope, the system must still preserve AF-01 and report gaps accurately rather than claiming complete auditing.

AF-07 measures the pipeline. AF-09 measures rule processing after sufficient data arrives. End-to-end detection commitments must combine stages rather than publishing only detector execution time.

### 12.3. Traceable specification example

~~~yaml
requirement_id: AF-03
risk_id: TH-AUDIT-02
risk: Permission-probing sequences cannot be investigated due to missing or mis-merged events
scope:
  - Document API enforcement points in inventory
  - Command-processing workers with permission decisions
  - In-scope administrative action checkpoints
trigger: A logical authorization denial decision is produced at an enforcement point
required_behavior:
  - Record one logical event with event_id and decision_id
  - Preserve appropriate interaction correlation
  - Reflect actor, tenant, and target from trusted sources
  - Do not assert unevaluated information
  - Do not skip for internal actors or cached decisions
delivery_behavior:
  - Allow transport retries per contract
  - Deduplication does not drop independent decisions
failure_behavior:
  - Do not convert DENY to ALLOW when logging fails
  - Buffer durably within failure model scope
  - Report errors or gaps when recording guarantees are lost
verification:
  - Reconcile expected decision_id set against valid events
  - Test multiple actor classes, enforcement points, and cache paths
  - Resend identical events and repeat independent requests
evidence:
  - Versioned inventory and schema
  - Per-point verification results
  - Durable-write, ingestion, and query milestones
owner: Application team, logging platform team, and security monitoring team
~~~

This is an illustrative requirement, not deployment configuration. Each enforcement point must be bound to concrete components and owners.

## 13. Measuring completeness without being fooled by volume

### 13.1. Reconciling against decision sets

One measurement in a test suite with a known decision set:

~~~text
D = set of decision_ids requiring audit in test scope
V = decision_ids in D having at least one valid, properly contextualized event

coverage = |V| / |D|
~~~

A thousand copies of the same event cannot compensate for one missing decision.

An event counts as valid only if actor, tenant, action, reason, and decision relationship match requirements. A log line with wrong context does not mean the decision is accounted for.

If D is empty, define a rule reporting "no decisions to measure" rather than fabricating proof of full coverage.

### 13.2. Production metrics have limits

In operations, a perfect independent set D is not always available. Counters, sequences, watermarks, buffer states, and source reconciliation may be used.

Distinguish verified figures, operational estimates, and unobserved portions. A dashboard receiving zero events might reflect zero activity, a broken pipeline, or an undeployed emitter.

Do not interpret "no denial logs" as "no denied access" without checking health and coverage.

### 13.3. Events do not prove absence of bypasses

A code path that forgot to check permissions may generate zero DENYs. Logs from properly checked paths do not automatically detect omitted checks.

Verify access controls and enforcement-point inventories alongside logging requirements. The two verifications complement each other.

Similarly, if an audit says NOT_EXECUTED while a job still accepts commands, the event does not make business state safe. Actual side effects must be verified.

## 14. Risk-based verification design

### 14.1. Classification and enforcement testing

Use synthetic data, test tenants, and in-scope actors.

Cases must include:

- Valid principal lacking action permission.
- Action permission held, but wrong resource scope.
- Wrong tenant.
- Invalid or expired credentials.
- Policy service unavailable.
- Invalid policy response.
- Resource with unevaluated existence.
- Valid allow path as a baseline comparison.

For each case, verify response body, business state, and event. Denial cases must prove data was not returned or side effects did not occur—not just that DENY appears in logs.

### 14.2. Context and untrusted input testing

Attempt to spoof actor, tenant, event ID, request ID, and source headers. Authoritative fields must retain system-established values.

Inject newlines, delimiters, JSON-like strings, and Unicode data into caller-controlled fields. Results must not forge extra events, break schemas, or execute content in viewers.

Test oversized inputs. Mandatory fields must remain meaningful; do not truncate identifiers and treat them as exact IDs.

### 14.3. Sensitive data testing

Place recognizable synthetic secrets in high-risk locations such as headers, queries, and bodies.

Inspect application logs, collectors, dead-letter queues, serialization errors, and exports. Final-store filters do not protect copies already written earlier.

If schema-invalid events enter a quarantine area, ensure it does not become a broadly accessible store of raw secret-bearing payloads.

Do not use real data or credentials to build test fixtures.

### 14.4. Retry, cache, and batch testing

Send the same event multiple times to test deduplication. Send independent requests with the same URL or client request ID to prove they are not wrongly merged.

Warm up denial caches and call again. Each logical decision in scope must still be recorded per contract.

For batches, test both full-rejection and partial-processing modes if supported. Events must match rules and execution outcomes, not solely the HTTP status of the overall request.

### 14.5. Pipeline and load testing

Simulate central store outages, stopped collectors, slow queues, near-full disks, restarts, and recovery within the defined model.

Measure actual event load and size, not just request counts. One batch request can emit many events.

Reconcile event sets after recovery, checking duplicates, ordering, and queryability timestamps. Also verify gap detection when intentionally inducing faults beyond guaranteed capacity, rather than expecting the system to report success in all scenarios.

Enforcement must continue denying when the pipeline fails. Do not run load tests by causing outages outside authorized scope.

### 14.6. Detector and alert testing

Generate synthetic sequences matching exactly the threshold of 20 decisions and 10 references in the sample window. Verify alerts and measurement milestones.

Add duplicate events, late events, and decisions belonging to other principals or tenants. They must not corrupt counting groups.

Simulate benign activity like opening old links after a role change to evaluate alert severity and analysis. The goal is useful signals, not simply generating high alert volume.

If the detector needs allow events or permission-change history, the test suite must supply those sources with accurate semantics.

### 14.7. Audit read-permission and lifecycle testing

Test writer identities, authorized investigators, support staff from another tenant, and actors lacking export permission.

Verify configuration changes, retention handling, holds, and backup access within scope. Do not infer from an authorized search API that all log-file download paths are protected too.

Test evidence must be filtered and stored per policy without creating a secondary sensitive data store.

## 15. Operations and error-prone specification patterns

### 15.1. Metrics must stay bound to scope

Monitor enforcement-point coverage, decision counts by type, query latency, backlog, schema-error events, duplicates, gaps, buffer status, and alerts.

Separate policy DENYs from permission-evaluation errors. Combining them can confuse infrastructure outages with privilege escalation probing or miss a deployment bug.

Event spikes after deployment may result from tighter policies, new bugs, or schema changes. Link versions and context before concluding.

If committing to a maximum limit, p95 or averages do not prove every event complies. Reports must include violations and unverified portions.

### 15.2. Requirement statements that need rewriting

| Insufficient phrasing | Problem | Clarification needed |
| --- | --- | --- |
| Log all 403s | Misses concealed 404s and non-HTTP channels | Emit events from authoritative decisions |
| "Access denied" is enough | Unclear cause, object, and policy | Schema with classification, context, and version |
| Log full requests for investigation | Leaks credentials and personal data | Field allowlist and minimal references |
| Request ID is the dedup key | Callers can reuse or spoof it | Trusted-side managed Event ID and Decision ID |
| Internal actors need no logging | Misses workload abuse | Scope by decision with actor classification |
| JSON prevents injection | Viewers can still misinterpret | End-to-end safe serialization, bounds, and display |
| Every DENY is a critical incident | Creates alert overload | Correlate by action, sequence, and context |
| Allow through if logger fails | Turns observability error into bypass | Keep denial; buffer or error per contract |
| Logger call succeeded means audit exists | Unknown durability and queryability | Define milestones and failure model |
| Event count equals request count is complete | Batches, duplicates, and multiple points differ in units | Reconcile decision set against valid events |
| No logs means no activity | Pipeline may be down or emitter missing | Combine coverage and health signals |
| Signature means all content is true | Producer can still be wrong or compromised | Separate provenance, integrity, and completeness |

An authorization failure audit specification must prove both that the prohibited action did not execute and that the decision was recorded with accurate context. When content, scope, pipeline, and evidence are clearly linked, denial events become useful data for investigation and control improvement.
