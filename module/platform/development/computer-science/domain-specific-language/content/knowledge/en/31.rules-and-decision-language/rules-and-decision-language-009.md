# Decision Auditing

In a system using a rules and decision DSL, **decision auditing** is the ability to record and trace how a decision was made: what data the system received, which rule version was used, which rules were evaluated or activated, what data served as evidence, what the final outcome was, and which user or component requested processing.

For example, an order-review system can use a DSL:

~~~text
decision OrderApproval {
    input {
        amount: Money
        customerRisk: RiskLevel
        country: Country
    }

    rule HighValueReview {
        when amount > 10000
        then requireManualReview("high-value order")
    }

    rule BlockHighRisk {
        when customerRisk == HIGH
        then reject("high risk")
    }

    default approve()
}
~~~

When an order is rejected, operators need to answer: what was `customerRisk` at evaluation time, which version of `BlockHighRisk` applied, did it actually fire, was the decision overridden by a higher-priority rule, and to which systems was the outcome sent?

Storing only the final outcome such as `REJECTED` is insufficient to explain a decision. A good audit record preserves the context and provenance of the outcome while ensuring stored information can be verified without leaking sensitive data.

## 1. Why Is Decision Auditing Needed?

Rule engines automatically evaluate many conditions and combine results according to order, priority, or policy. As rule counts grow, operators cannot tell why a decision was made if the system only returns the final outcome.

Decision auditing serves multiple purposes:

- Explaining why the system accepted, rejected, classified, or routed a case.
- Investigating business errors and operational incidents.
- Proving a decision was produced using the exact policy version in effect.
- Detecting unintended changes after rules are updated.
- Supporting compliance checks and governance requirements.
- Reproducing or comparing decisions in testing environments.
- Identifying which rules are actively used and which are never triggered.
- Supporting user appeals or review requests.

### 1.1. Automated Decisions Need a Trail

Suppose a credit-scoring system returns:

~~~json
{
  "applicationId": "APP-1042",
  "decision": "DECLINED"
}
~~~

This record shows the outcome, not the cause. If policy changes later, support teams cannot determine whether the older decision was made under the current policy or a previous policy.

An auditable record needs decision ID, timestamp, policy version, input reference, rule execution trace, and reason codes.

### 1.2. Distinguishing Audits from Regular Logging

Operational logs typically help diagnose technical errors: request timeouts, exceptions, retries, or processing latency. Audit records capture events significant to decisions and accountability.

| Aspect | Operational log | Decision audit |
|---|---|---|
| Purpose | Investigate technical operations | Explain and trace decisions |
| Content | Stack traces, latency, request flow | Input, policy, rules, outcome |
| Identifiers | Process, request, trace ID | Decision ID, case ID, policy ID |
| Lifecycle | May rotate quickly | Follows business retention policy |
| Integrity | Depends on log system | Often requires tamper controls |
| Users | Developers, SREs | Operations, auditors, compliance, analysts |

The two data types can link via a correlation ID, but technical logs should not be assumed to replace audit records.

### 1.3. Auditing Does Not Mean Recording Everything

Recording every request, response, internal variable, and secret increases cost, creates privacy risks, and makes important information harder to find. The goal is recording sufficient data to explain decisions per policy, at an appropriate level of detail and retention period.

## 2. Components of a Decision Audit Record

An audit record typically contains multiple interrelated groups of information.

| Group | Content |
|---|---|
| Identity | Decision ID, case ID, request ID |
| Time | Request, start, and completion timestamps |
| Actor | Initiating user, service, or system |
| Context | Tenant, environment, business type |
| Input | Snapshot or reference to used inputs |
| Policy provenance | Decision model, policy version, artifact hash |
| Execution | Rules evaluated, matched, skipped, or failed |
| Evidence | Conditions and values relevant to outcome |
| Outcome | Decision, reason codes, status |
| Integrity | Sequence, checksum, signature, or hash chain |
| Correlation | Trace ID, event ID, downstream operation ID |

Not every system needs every field. Audit schemas must be designed around accountability requirements, retention regulations, and data processing capabilities.

### 2.1. Decision ID

Each evaluation should have a unique identifier. The decision ID distinguishes one execution from re-evaluations of the same case.

Example:

~~~text
decisionId = "dec-01J9K8..."
caseId = "APP-1042"
~~~

One case can have multiple decision records if data is updated, policies change, or users request reconsideration.

### 2.2. Timestamps

Distinguish when the request was received, when the engine started evaluation, when evaluation completed, when the decision was durably persisted, and when the decision takes business effect if different from processing time.

Timestamps must include an explicit timezone, usually stored in UTC. Distributed systems must also account for clock skew and event ordering.

### 2.3. Actor and Request Source

The actor may be a user, service account, workflow, or batch job. Do not store only a display name; store an identifier aligned with the identity and tenant system.

### 2.4. Correlation ID

A correlation ID links the decision to external requests, workflows, messages, or transactions. It allows querying the entire processing flow without relying on approximate timestamps.

## 3. Recording Decision Inputs

To explain a decision, we must first know what data the engine received. There are two common approaches:

1. Store an input snapshot directly in the audit record.
2. Store a reference to an immutable data copy stored elsewhere.

### 3.1. Input Snapshots

Snapshots record the exact values used during evaluation:

~~~json
{
  "applicationId": "APP-1042",
  "amount": 12500,
  "currency": "USD",
  "customerRisk": "HIGH",
  "country": "VN"
}
~~~

Snapshots allow explaining decisions even if the original record is updated later. However, they may contain personal data or secrets, so field selection, encryption, and access controls are required.

### 3.2. Input References

Instead of copying data, the audit record can store:

~~~json
{
  "inputReference": {
    "system": "application-store",
    "recordId": "APP-1042",
    "revision": 17
  }
}
~~~

References are useful only if the revision remains immutable and retrievable throughout the retention period. Pointing only to a mutable current record allows data to change and stop reflecting the input at decision time.

### 3.3. Snapshot or Reference?

| Criterion | Snapshot | Reference |
|---|---|---|
| Self-contained | High | Depends on external system |
| Audit storage size | Larger | Smaller |
| Sensitive data | May duplicate data | Can reduce duplication |
| Long-term retrievability | Good if durably stored | Depends on source retention |
| Historical consistency | Clear if snapshot is immutable | Requires immutable revisions |

A system can combine both: snapshot fields directly impacting rules and reference the full dossier.

### 3.4. Normalized Inputs

The engine may normalize inputs before evaluation, such as converting currency, normalizing country codes, or applying defaults. Audits should distinguish:

- Raw values received from source.
- Values after validation/normalization.
- Final values actually used by the rule engine.

Storing only raw inputs may prevent auditors from reproducing evaluated conditions. Storing only normalized inputs may lose source data context. Choose storage depth based on accountability needs.

### 3.5. Missing or Invalid Inputs

Audits must record missing fields, unparseable fields, or fields replaced by defaults. Never record a default value as if the user supplied it.

## 4. Recording Policy and Rule Provenance

A decision can only be explained accurately when the exact policy used is known.

Provenance metadata typically includes:

- Decision model or policy ID.
- Version or revision.
- Artifact hash.
- Module and dependency versions.
- Compiler/runtime version if it affects semantics.
- Deployment environment.
- Time when policy was published or activated.
- Business effective time if applicable.

### 4.1. Policy Version

Example:

~~~text
decisionModel = "OrderApproval"
policyVersion = "3.7.2"
~~~

Storing only the name `OrderApproval` is insufficient if rule content can change over time.

### 4.2. Artifact Hash

A hash of the compiled artifact precisely identifies the executed policy content. Two environments can declare the same version string yet hold different artifacts if builds or releases erred.

Hashes do not replace digital signatures or release controls. They serve as content identifiers for verification.

### 4.3. Dependency Provenance

A decision model may import rule modules or decision tables from other packages. Audits should record dependency versions affecting the outcome.

### 4.4. Compiler and Runtime Versions

If a compiler changes how expressions are interpreted or the runtime changes execution order, the same policy source can produce different results. When exact reconstruction is needed, record engine and artifact versions.

### 4.5. Effective Time

A policy may be published today yet take effect tomorrow. Audits must distinguish publish time, activation time, and the effective time used during evaluation.

## 5. Recording Rule Execution

In a rule engine, a single decision may evaluate many rules. The audit trace must show which rules were checked and their evaluation results.

Common statuses:

- Evaluated: rule was evaluated.
- Matched: rule condition held true.
- Not matched: condition evaluated to false.
- Skipped: rule was not evaluated due to control flow or short-circuiting.
- Failed: rule evaluation encountered an error.
- Suppressed: outcome or action was blocked by another policy.

Status names may differ across engines, but semantics must be clearly defined.

### 5.1. Matched and Not Matched

Example:

~~~text
rule HighValueReview {
    when amount > 10000
    then requireManualReview("high-value order")
}
~~~

If `amount` is 12500, the rule matched. If `amount` is 250, the rule did not match.

The audit record can record:

~~~json
{
  "ruleId": "HighValueReview",
  "ruleVersion": "3.7.2",
  "status": "MATCHED"
}
~~~

### 5.2. Skipped Differs from Not Matched

`Not matched` means the condition was evaluated and returned `false`. `Skipped` means the condition was never evaluated. These two statuses are not interchangeable in explanations.

For example, a rule located after a `stop` branch may be `skipped`. If the audit logs `not matched`, readers will mistakenly conclude the condition was checked.

### 5.3. Rule Evaluation Order

If the engine executes rules by priority or declaration order, audits should capture enough data to reconstruct order:

~~~text
1. ValidateCustomer
2. BlockHighRisk
3. HighValueReview
4. DefaultApproval
~~~

If the engine uses an agenda or conflict resolution strategy, record the actual execution order or enough data to reconstruct it.

### 5.4. Rule Priority

Priority can dictate which rule runs first or wins. Audits must record the priority effective at decision time, not merely the current priority in source.

### 5.5. Short-Circuiting and Early Exit

Some engines stop upon hitting a terminal rule. Subsequent rules may not run. Traces should record termination reasons, such as terminal rule matched, decision completed, or execution limit reached.

## 6. Recording Evidence and Decisive Conditions

Evidence is data or results used to support a conclusion. For rule engines, evidence typically consists of evaluated conditions and relevant values.

Example:

~~~text
rule BlockHighRisk {
    when customerRisk == HIGH
    then reject("high risk")
}
~~~

Evidence can contain:

~~~json
{
  "ruleId": "BlockHighRisk",
  "condition": "customerRisk == HIGH",
  "operands": {
    "customerRisk": "HIGH"
  },
  "result": true
}
~~~

### 6.1. Evidence Needs Sufficient Context

Recording only `result: true` is usually insufficient. It is necessary to know which condition was checked, which fields were involved, and which values or references were used.

### 6.2. Actual Values vs. Displayed Values

A system may mask data in audit UIs while still storing secure evidence for explanation. Distinguish protected raw data from redacted representations shown to lower-privilege viewers.

### 6.3. Derived Values

If a rule uses a computed value like `riskScore`, audits must know where it came from, under which model version, and which inputs influenced it.

### 6.4. External Evidence

Decisions may rely on results from external services such as fraud scores or identity verification. Record provider, response ID, timestamp, version, and verification status, rather than just a converted Boolean.

### 6.5. Evidence Need Not Be Entire Payloads

Store only fields truly needed for explanation. Recording entire objects leaks unrelated data and bloats audit records.

## 7. Decision Outcomes and Reason Codes

The outcome is the final result of the decision model. It can be approve/reject, allow/deny, routing to a queue or reviewer, selecting a price/limit/tier, requiring manual review, or returning multiple actions.

Example:

~~~json
{
  "decision": "REJECTED",
  "reasonCodes": [
    "CUSTOMER_HIGH_RISK"
  ]
}
~~~

### 7.1. Stable Reason Codes

Reason codes should be stable identifiers, not free-form prose. Explanatory text can change by language or phrasing; stable codes support reporting, analysis, and integration.

### 7.2. Multiple Concurrent Reasons

A decision can have multiple causes. Specify which reason is primary, which are supplementary, whether precedence applies, and whether a single reason can be generated by multiple rules.

### 7.3. Outcome and Action

Business outcomes may differ from technical actions. For instance, outcome is `APPROVED`, while action is issuing an order-creation command. Audits must link decisions to actions and action execution statuses.

### 7.4. Decision vs. Downstream Outcomes

The decision engine may succeed while downstream systems fail when executing actions. Do not mark the decision itself as failed if policy decided `approve`; record action status separately.

## 8. Decision Explanations

Decision explanation presents why the system reached an outcome. It can be built from execution traces, evidence, and rule metadata.

Example:

~~~text
Outcome: REJECTED

Primary reason:
- Application has HIGH risk level.

Activated rule:
- BlockHighRisk (policy 3.7.2)

Evidence:
- customerRisk = HIGH
- Condition customerRisk == HIGH evaluated to true
~~~

### 8.1. Explanation vs. Raw Trace

Raw traces hold step-by-step technical details. Explanations select key information so readers understand the outcome.

| Raw trace | Decision explanation |
|---|---|
| Node ID, expression ID, execution timestamp | Business reason |
| Every comparison operation | Key conditions that were true/false |
| Internal variables | Display-authorized fields or evidence |
| Engine scheduling details | Which rules influenced the outcome |

A system can store raw traces under restricted access and generate separate explanations for users or auditors.

### 8.2. Explanations Must Be Based on Evidence

Never fabricate explanations by guessing from the outcome. If an audit record says `REJECTED`, the system must not invent an invalid-address reason without evidence supporting it.

### 8.3. Explaining Non-Matching Rules

In some cases, knowing a rule did not match is also important. For instance, a discount rule did not apply because the order total was below threshold. However, not every non-matching rule needs to be shown to users; filter by purpose and permissions.

### 8.4. Multi-Level Explanations

There can be brief explanations for end users, business explanations for support staff, and detailed traces for developers/auditors. Each level displays differing detail while deriving from the same audit facts.

## 9. Designing Audit Events in a DSL

A rule DSL can declare audit metadata directly inside the decision model.

Example:

~~~text
decision OrderApproval {
    audit {
        enabled = true
        captureInputs = ["amount", "customerRisk", "country"]
        captureRuleResults = true
        captureEvidence = true
        reasonCodes = true
    }

    rule BlockHighRisk {
        @audit(label = "High customer risk")
        when customerRisk == HIGH
        then reject("CUSTOMER_HIGH_RISK")
    }
}
~~~

This is illustrative syntax. A real DSL must define which metadata is compile-time, which is runtime, and who has permission to change audit policies.

### 9.1. Audit Policy

Audit policy dictates which decision types require auditing, which input fields are saved, execution trace detail level, whether non-matching rules are saved, whether raw evidence or references are stored, retention period, and who can read or export.

### 9.2. Rule Annotations

Annotations can supply display labels, reason codes, sensitivity, or business categories:

~~~text
@audit(
    label = "Customer risk block",
    reasonCode = "CUSTOMER_HIGH_RISK",
    category = "ELIGIBILITY"
)
rule BlockHighRisk {
    when customerRisk == HIGH
    then reject()
}
~~~

### 9.3. Mandatory Auditing for Critical Decisions

A decision model can require that auditing cannot be disabled in production:

~~~text
policyAudit {
    required = true
    minimumDetail = RULE_AND_EVIDENCE
}
~~~

The compiler or deployment validator can reject production configurations if the audit policy fails requirements.

### 9.4. Do Not Let Rules Disable Their Own Audit

Executing rules must not have permission to arbitrarily suppress auditing for the decisions they produce. Modifying audit policies must require administrative permissions and be logged separately.

## 10. Decision Audit Schema

Audit records should follow a stable schema so multiple systems can write and read them.

A conceptual example:

~~~json
{
  "auditSchemaVersion": 1,
  "decisionId": "dec-1042-01",
  "caseId": "APP-1042",
  "decisionModel": {
    "id": "OrderApproval",
    "version": "3.7.2",
    "artifactHash": "sha256:..."
  },
  "engine": {
    "name": "rules-runtime",
    "version": "2.6.0"
  },
  "startedAt": "2026-11-15T03:00:00Z",
  "completedAt": "2026-11-15T03:00:00.018Z",
  "outcome": {
    "status": "REJECTED",
    "reasonCodes": ["CUSTOMER_HIGH_RISK"]
  },
  "ruleTrace": [
    {
      "ruleId": "BlockHighRisk",
      "status": "MATCHED"
    }
  ]
}
~~~

### 10.1. Audit Schema Versioning

Audit records may outlive engine versions. Therefore, audit schemas need independent versioning so newer readers know how to decode older records.

### 10.2. Required Fields

Fields essential to identifying a decision should be required, such as decision ID, timestamp, model identity, and outcome. Optional fields must be clearly documented.

### 10.3. Extension Fields

Namespaced extensions can allow modules to attach extra metadata. However, distinguish standard fields from extension fields and define handling for unknown fields.

### 10.4. Correlation with Event Schemas

If a decision emits events, the audit record should retain event IDs or correlation IDs to link with published messages.

## 11. Audit Trail Integrity

Audit records are valuable only if one can trust the data has not been tampered with or deleted without authorization.

### 11.1. Append-Only Storage

A common pattern is appending new records only, never updating old records. If corrections occur, write a new event referencing the original record and explaining why.

### 11.2. Hashes

A hash of an audit record's canonical representation can be computed:

~~~text
recordHash = HASH(canonicalRecord)
~~~

Hashes detect tampering if the reference value is protected. If an attacker can alter both the record and the hash, a standalone hash is insufficient.

### 11.3. Hash Chains

A sequence of records can chain prior hashes:

~~~text
H0 = initial value
H1 = HASH(record1 || H0)
H2 = HASH(record2 || H1)
H3 = HASH(record3 || H2)
~~~

Modifying an older record invalidates all subsequent hashes. To prevent rewriting the entire chain, protect checkpoints or root hashes using signatures, an independent store, or a trusted timestamping service.

### 11.4. Digital Signatures

Records or batches can be signed with the audit service's private key. Auditors verify signatures using a trusted public key. Manage key rotation, revocation, and validity windows.

### 11.5. Access Control

Read, export, archive, and administration permissions for the audit store must be separated. Decision creators should not implicitly have permission to alter audit history.

### 11.6. Immutable Backups

Backups or object locks help protect historical records. Regularly test restore capabilities and backup integrity.

## 12. Security and Privacy

Audits may contain personal, financial, health, credential, or sensitive business data. Recording data does not mean everyone is authorized to view it.

### 12.1. Data Minimization

Store only fields necessary to meet audit purposes. If knowing a risk score falls in the `HIGH` band suffices, avoid copying the entire customer profile into the audit store.

### 12.2. Masking and Redaction

Example:

~~~json
{
  "account": "****4821",
  "customerRisk": "HIGH",
  "apiKey": "[REDACTED]"
}
~~~

Redaction must apply consistently across all output paths, including logs, APIs, reports, and export files.

### 12.3. Pseudonymization

Pseudonymous identifiers can be used for trend analysis without directly exposing identities. Mappings between pseudonymous IDs and real identities must be protected separately.

### 12.4. Encryption

Audit records can be encrypted in transit and at rest. Key management must be decoupled from data, with rotation and access controls.

### 12.5. Role-Based Access

Permissions can be partitioned:

- End users view explanations for decisions concerning them.
- Support staff view reason codes and redacted evidence.
- Auditors view detailed traces within granted scope.
- Administrators manage retention and exports.

### 12.6. Never Write Secrets into Evidence

If a rule checks a secret, audits usually only need to record the check status or a protected reference. Never write plaintext secrets into conditions or traces.

## 13. Audit Retention and Lifecycle

Audit records may require longer retention than operational logs. Retention periods depend on business type, regulations, and intended use.

### 13.1. Retention Policy

Retention policies can vary by decision type, risk level, tenant or jurisdiction, dispute status, legal obligations, and analytical/investigative needs.

Do not pick a single retention period for all data if storage requirements differ.

### 13.2. Archival

Older records can be moved to lower-cost storage tiers. Archives must retain the ability to verify integrity and decode older schema versions.

### 13.3. Legal Hold

When a case involves a dispute or investigation, normal retention deletion may need to pause. Legal hold workflows must be logged and tightly scoped.

### 13.4. Deletion and Privacy

Some data must be deleted or anonymized once its retention purpose expires. Audit design must balance historical integrity against data protection duties. PII can be separated from audit facts, using tokenized references or crypto-shredding per policy.

### 13.5. Old Schemas Must Remain Readable

If audit records are kept for many years, systems must maintain readers or migrations for older schemas. Never assume every record uses the latest schema.

## 14. Decision Reconstruction and Replay

**Decision reconstruction** is re-running logic with historical data and policies to verify outcomes. Replay is re-executing one or more events or inputs following a deterministic process.

### 14.1. Conditions for Reconstruction

Accurate reconstruction typically requires:

- Immutable input snapshot or revision.
- Exact decision model version.
- Dependency versions.
- Relevant compiler/runtime versions.
- Configuration and environment context.
- External evidence or response snapshots.
- Deterministic execution semantics.

Missing any factor can cause replay to produce a different outcome.

### 14.2. Replaying with Current Policy

A different question is: "What would the result be if the current policy were applied to old inputs?" This is re-evaluation, not historical decision reconstruction.

Store both the historical decision (real outcome at that time) and the re-evaluated decision (simulated outcome under new policy). Never overwrite historical decisions with re-evaluation results.

### 14.3. External Services

If a rule calls a fraud service or pricing API, replaying by calling the live service now may yield a different result. Historical reconstruction requires saving response snapshots or immutable response references.

### 14.4. Side Effects

Replay must never automatically re-send emails, re-charge payments, or re-create resources. Provide a simulation/no-side-effects mode where the decision engine computes only outcomes and traces.

### 14.5. Determinism

Current time, random numbers, map ordering, network responses, and mutable global state can make decisions non-deterministic. The DSL should make these dependencies explicit, and the audit context must record them when they affect outcomes.

## 15. Auditing in Distributed Systems

A single decision may span multiple services:

~~~text
API Gateway
    |
    v
Decision Service
    |
    +----> Customer Profile
    |
    +----> Risk Service
    |
    v
Audit Store
    |
    v
Event Bus
    |
    v
Order Service
~~~

### 15.1. Correlation and Tracing

Every request should carry a correlation ID across services. Decision ID identifies one evaluation; trace ID identifies the broader technical flow.

### 15.2. Event Ordering

Event buses may deliver messages late or duplicated. Audits need meaningful event IDs, sequences, or timestamps to establish order. Timestamps alone do not always guarantee causal ordering.

### 15.3. Exactly-Once Should Not Be Assumed

In distributed systems, an event may be redelivered. Audit consumers need idempotency keys or deduplication to avoid creating multiple records for the same logical event.

### 15.4. Recording Audits and Decisions in One Transaction

If a decision is committed without saving the audit record, the system has an untraceable decision. Conversely, saving an audit record when the decision rolls back creates misleading records.

Use a shared transaction if sharing a datastore, or a transactional outbox when publishing to another system.

### 15.5. Transactional Outbox

A service writes the decision and an outbox event in the same database transaction. A worker then delivers the event to the audit store or message broker. Events need idempotency keys so consumers handle redelivery safely.

### 15.6. Audit Store Unavailable

Systems need explicit policies if the audit store is temporarily unavailable:

- Fail closed: prevent critical decisions from completing if auditing cannot be recorded.
- Durable local buffer: write to a durable local spool and forward later.
- Bounded retries: retry with alerts.

Choose the policy based on decision criticality. Never silently drop audits while reporting success if auditing is mandatory.

## 16. Auditing Rule Execution Strategies

Engines orchestrate rules differently, so audit traces must accurately reflect semantics.

### 16.1. Sequential Rules

Rules are evaluated in sequence. Traces can record index, rule ID, status, and duration.

### 16.2. Priority-Based Rules

Rules have priorities. Record effective priorities and how the engine resolves cases where multiple rules match together.

### 16.3. First-Match Decision Tables

In a decision table, the engine may pick the first matching row. Audits should record table ID and version, selected row ID, preceding rows evaluated and their results, subsequent rows skipped after a match, relevant input columns, outcome, and reason codes.

### 16.4. Unique-Hit and Collect

Under a unique-hit policy, multiple matching rules can indicate a configuration error or unexpected state. Under `collect`, multiple rules contribute outcomes. Audits must record the hit strategy and result set.

### 16.5. Agenda-Based Engines

Agenda-based engines activate rules via conflict resolution strategies. Traces must store activation identities or sufficient metadata to show why each rule was selected next.

### 16.6. Rule Chains and Sub-Decisions

A decision may invoke sub-decisions. Audits should build parent-child links or trace spans so readers can follow the decision tree.

## 17. Auditing Rule and Policy Changes

Individual decision audits must connect to policy change history.

### 17.1. Policy Change Events

A policy change event can record:

- Policy ID and new version.
- Author and approver.
- Content or artifact hash.
- Reason for change.
- Publish and activation timestamps.
- Target deployment environment.
- Validation or approval workflow results.

### 17.2. Separating Change Audits from Decision Audits

Decision audits answer "how was a decision made?". Change audits answer "who changed the policy, what changed, and when?". Both streams link via policy ID/version while serving distinct questions.

### 17.3. Approval Workflows

High-impact policies may require different authors and approvers. Audits should store approval records and approved artifact hashes to ensure deployed artifacts match reviewed artifacts.

### 17.4. Policy Rollback

On rollback, never erase new version history. Log a deployment event showing which version the environment reverted to, who performed it, and why.

### 17.5. Comparing Outcomes Across Two Versions

Shadow evaluation can be run: identical inputs are evaluated by both the active policy and the candidate policy. Only one result drives actions; the other serves comparison and must be marked as simulation.

## 18. Querying and Audit Reporting

Audit records must be queryable by identifiers and business criteria.

Common queries:

- Find decisions by decision ID or case ID.
- Find decisions within a time range.
- Filter by outcome or reason code.
- Find decisions by policy version.
- Find decisions where a specific rule matched.
- Find decisions with failed rule evaluations.
- Compare outcome rates across two policy versions.
- Find decisions initiated by an actor.

### 18.1. Indexes

Indexes can be placed on decision ID, case ID, timestamp, policy ID/version, outcome, and reason code. Avoid indexing every field, as it increases write and storage costs.

### 18.2. Partitioning

Partitioning by time or tenant helps retention and queries. Avoid partitioning strategies where one large tenant creates a hot partition.

### 18.3. Aggregate Reports

Aggregate reports can show approve/reject rates by policy version or reason code. Aggregates must keep stable metric definitions for valid comparisons over time.

### 18.4. Audit Exports

Exports must log who requested them, data scope, timestamp, and format. Exported files also need protection and separate retention.

### 18.5. Do Not Use the Audit Store as the Sole Analytics Warehouse

Audit stores prioritize reliability, integrity, and traceability. Analytics warehouses prioritize analysis and aggregation. Controlled copies can flow to a warehouse while preserving provenance and links to original audit records.

## 19. Observability and Alerting

Audit data can help detect anomalous shifts in decision engine behavior.

Example metrics:

- Decisions per minute.
- Approve/reject rates.
- Rate of each reason code.
- Rule match counts.
- Failed rule evaluation counts.
- Decisions missing audit events.
- Audit write latency.
- Retried or dead-lettered event rates.

### 19.1. Baselines

A policy change may cause rejection rates to spike. Comparing against baselines helps spot unusual shifts.

### 19.2. Alerts

Alerts can trigger when error rates, specific reason code rates, or audit latency cross thresholds. Thresholds should align with business impact and store alert configs separately.

### 19.3. Audit Gaps

If decision count exceeds audit record count, decisions may lack trails. Reconciliation metrics are needed to catch gaps rather than relying solely on write-success logs.

### 19.4. Do Not Substitute Metrics for Records

Aggregate metrics cannot replace per-decision audit records. They cannot explain a specific individual case.

## 20. Error Handling in Audit Pipelines

Audit pipelines can also fail: invalid schemas, storage timeouts, full queues, permission denials, or checksum mismatches.

### 20.1. Retries

Retries need caps, backoff, and jitter to prevent traffic spikes. Retried events must preserve the same logical event ID.

### 20.2. Dead-Letter Queues

Events that remain unprocessable after retry limits can move to a dead-letter queue. Records must preserve the payload or safe reference, error details, attempt count, and timestamp.

### 20.3. Reconciliation

Periodically compare the decision ledger against the audit ledger or outbox to detect missing, duplicate, or undelivered records.

### 20.4. Corrupt Records

If a checksum or signature is invalid, do not auto-repair the record. Flag an integrity failure, quarantine it, and investigate per procedure.

### 20.5. Backpressure

When audit consumers slow down, queues can back up. Systems need capacity limits, alerts, and threshold policies. For decisions requiring mandatory auditing, specify whether to halt accepting new decisions or spill to a durable buffer.

## 21. Testing Auditability

Audit testing focuses on whether records are complete and semantically accurate, not just checking decision outcomes.

### 21.1. Trace Completeness

For every decision, verify decision ID, model version, outcome, and trace fields required by audit policy.

### 21.2. Matched and Not-Matched Rules

Provide inputs causing rules to match and inputs causing rules not to match. Verify statuses in traces accurately reflect outcomes.

### 21.3. Skipped Rules

Create early-exit or short-circuit scenarios. Verify unevaluated rules are recorded as `skipped` instead of `not matched`.

### 21.4. Version Provenance

Run the same input against two different policy versions. Verify audit records store the exact version and artifact hash.

### 21.5. Input Immutability

After a decision completes, update the original dossier. Check that the snapshot or revision reference still reproduces historical inputs.

### 21.6. Replay

Run replay in no-side-effect mode with identical inputs, policy, and dependency snapshots. Compare outcomes and traces per published deterministic rules.

### 21.7. Integrity

Attempt to alter a record or reorder records. Verify checksum, hash chain, or signature verification detects the tampering.

### 21.8. Privacy

Check that sensitive fields do not appear in logs, explanations, or exports for unauthorized roles.

### 21.9. Failure Handling

Simulate audit store timeouts, full queues, consumer retries, and duplicate events. Verify decision/audit consistency per policy.

## 22. End-to-End Example: Order Approval Decision

Suppose the decision model is:

~~~text
decision OrderApproval version "3.7.2" {
    input {
        amount: Money
        customerRisk: RiskLevel
        country: Country
        customerAgeDays: Integer
    }

    rule BlockHighRisk priority 100 {
        when customerRisk == HIGH
        then reject("CUSTOMER_HIGH_RISK")
    }

    rule ReviewNewCustomer priority 80 {
        when customerAgeDays < 30
        then requireManualReview("NEW_CUSTOMER")
    }

    rule ReviewHighValue priority 60 {
        when amount > 10000
        then requireManualReview("HIGH_VALUE")
    }

    default approve("STANDARD_APPROVAL")
}
~~~

Input:

~~~json
{
  "amount": 12500,
  "customerRisk": "HIGH",
  "country": "VN",
  "customerAgeDays": 12
}
~~~

Suppose the engine halts when terminal rule `BlockHighRisk` matches. The trace can be:

~~~json
{
  "decisionId": "dec-1042",
  "policy": {
    "id": "OrderApproval",
    "version": "3.7.2",
    "artifactHash": "sha256:abc..."
  },
  "ruleTrace": [
    {
      "ruleId": "BlockHighRisk",
      "priority": 100,
      "status": "MATCHED",
      "evidence": {
        "customerRisk": "HIGH",
        "expected": "HIGH"
      }
    },
    {
      "ruleId": "ReviewNewCustomer",
      "priority": 80,
      "status": "SKIPPED",
      "skipReason": "TERMINAL_DECISION"
    },
    {
      "ruleId": "ReviewHighValue",
      "priority": 60,
      "status": "SKIPPED",
      "skipReason": "TERMINAL_DECISION"
    }
  ],
  "outcome": {
    "status": "REJECTED",
    "reasonCodes": ["CUSTOMER_HIGH_RISK"]
  }
}
~~~

Explanation for support staff:

~~~text
Order APP-1042 was rejected.

Reason:
The application was classified as HIGH risk.

Policy:
OrderApproval version 3.7.2

Deciding rule:
BlockHighRisk

Subsequent manual review rules were not evaluated because
the engine terminated on a terminal decision.
~~~

The key point is that `ReviewNewCustomer` and `ReviewHighValue` are recorded as `skipped`. One cannot conclude they did not match because the engine stopped before evaluating them.

## 23. Audit Example for a Decision Table

A decision table can classify applications:

| Row ID | Risk | Amount | Outcome |
|---|---|---:|---|
| R-01 | HIGH | Any | REJECT |
| R-02 | MEDIUM | Greater than 10000 | REVIEW |
| R-03 | LOW | Any | APPROVE |

If the strategy is first-match, the audit should record table ID and version, selected row ID, preceding rows evaluated and their results, subsequent rows skipped after a match, relevant input columns, outcome, and reason codes.

Example:

~~~json
{
  "decisionTable": "CreditRouting",
  "version": "5",
  "hitPolicy": "FIRST",
  "matchedRow": "R-02",
  "evaluations": [
    {"row": "R-01", "status": "NOT_MATCHED"},
    {"row": "R-02", "status": "MATCHED"},
    {"row": "R-03", "status": "SKIPPED"}
  ],
  "outcome": "REVIEW"
}
~~~

If the engine evaluates all rows and then applies another hit policy, the trace must reflect those exact semantics.

## 24. Governance and Accountability

Decision auditing is not purely a technical problem. It ties directly into policy governance processes and organizational accountability.

### 24.1. Ownership

Every decision model should have an owner responsible for semantics, documentation, tests, and policy changes.

### 24.2. Change Approval

High-impact policies may require review and approval before activation. Audits must link approvals to exact artifact hashes.

### 24.3. Separation of Duties

Rule authors and approvers may need to be separate roles. Policy deployment permissions should also be controlled.

### 24.4. Explainability Reviews

When designing rules, verify whether outcomes include sufficient reason codes and evidence for explanation. Rules returning only a Boolean do not always provide enough context for auditing.

### 24.5. Appeal Workflows

If users request a decision review, the system must locate the historical decision, explain it from the original record, and log the review as a new event. Never mutate history directly.

## 25. Design Principles

A reliable decision audit system typically follows these principles:

1. Every evaluation has a unique decision ID.
2. Record exact executed policy and dependency versions.
3. Preserve an input snapshot or immutable reference sufficient for explanation.
4. Distinguish matched, not matched, skipped, and failed.
5. Record evidence for rules influencing the outcome.
6. Store stable outcomes and reason codes.
7. Separate decision audits from operational logs and policy change audits.
8. Protect records with access controls and tamper-detection mechanisms.
9. Minimize sensitive data and define retention.
10. Support side-effect-free replay when required.
11. Handle duplicates, retries, and failures in distributed systems.
12. Maintain readability of older audit schemas.

## 26. Common Mistakes

**Storing only the outcome.** An approve/reject value is insufficient to explain why the decision was made.

**Not storing policy versions.** When rules change, it becomes impossible to tell which policy historical decisions used.

**Using current inputs to explain old decisions.** Dossiers may have been updated post-decision; snapshots or immutable revisions are needed.

**Merging skipped with not matched.** An unevaluated rule cannot be treated as evaluated and returning false.

**Not storing dependency provenance.** The same decision model can change behavior when imported packages or decision tables update.

**Generating explanations by guessing.** Reasons must derive from actual execution traces and evidence.

**Recording all sensitive data.** Audits can become unnecessary copies of personal data or secrets.

**Allowing edits to historical records.** Corrections should be written as new linked events with reasons.

**Replaying with side effects.** Re-running decisions must never automatically re-send commands or re-execute transactions.

**Assuming events are delivered once.** Retries and duplicates are normal in distributed systems.

**Ignoring audit write failures.** Critical decisions may complete without a trail if failure-handling policies are missing.

**Using metrics instead of audit records.** Approve/reject rates cannot explain an individual case.

## 27. Key Takeaways

- Decision auditing records how a decision was produced, not merely the final outcome.
- Audit records typically include identity, timestamps, actor, inputs, policy provenance, rule trace, evidence, outcome, and correlation data.
- Input snapshots or immutable references enable explaining decisions after source data changes.
- Policy versions, artifact hashes, and dependency versions pinpoint exact executed logic.
- Matched, not matched, skipped, and failed are distinct states.
- Evidence and reason codes support grounded explanations.
- Decision audits, operational logging, and policy change audits serve distinct goals yet can be linked.
- Append-only storage, hash chains, signatures, and access controls support integrity.
- Data minimization, masking, encryption, role-based access, and retention protect audit data.
- Historical replay differs from re-evaluation under current policy; replay needs proper input and dependency history.
- Distributed systems require correlation IDs, idempotency, outboxes, retries, and reconciliation.
- Audit schemas need versioning so older records remain readable long-term.

## 28. Self-Check Questions

1. What is decision auditing and how does it differ from operational logging?
2. Why is storing only an `approve` or `reject` outcome insufficient?
3. Which information groups should a decision audit record contain?
4. Compare input snapshots and input references. When should they be combined?
5. Why record policy version, artifact hash, and dependency versions?
6. Distinguish `matched`, `not matched`, `skipped`, and `failed` in a rule trace.
7. How does evidence differ from a reason code?
8. How do you generate explanations from actual data rather than guesswork?
9. Which question distinguishes decision audits from policy change audits?
10. How do append-only storage, hash chains, and digital signatures support integrity?
11. What principles protect personal data and secrets in audits?
12. How does historical decision replay differ from re-evaluation under new policy?
13. Why does replay require a no-side-effect mode?
14. How do you handle duplicate events when recording audits in distributed systems?
15. How does the transactional outbox solve consistency between decisions and audits?
16. What must an audit record when a rule engine stops early after a terminal rule?
17. Design a trace for a decision table using a first-match hit policy.
18. If the audit store is unavailable, what are the pros and cons of fail-closed vs. durable-buffer policies?
