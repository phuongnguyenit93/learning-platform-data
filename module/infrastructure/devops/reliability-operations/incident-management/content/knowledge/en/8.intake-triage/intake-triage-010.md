# Clearly Recording Confirmed Facts, Hypotheses, and Unknowns

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Intake and Triage

In the opening minutes of an incident, information arrives from many places with varying levels of certainty. A dashboard shows the error rate climbing; an engineer notices a deployment just finished; support reports customers cannot check out; traces point to timeouts on a downstream call. The signals may be related, yet they do not carry equal weight and are not enough to justify a single conclusion.

To keep the whole team aligned on reality, the intake responder must clearly separate three groups of information:

- **Confirmed information (facts):** what has been observed or verified, accompanied by source, timestamp, and scope.
- **Hypotheses:** plausible explanations inferred from facts that still require verification.
- **Unknowns:** important questions lacking enough evidence to answer yet.

This separation helps the coordinator choose appropriate actions, helps engineers know what to check next, and prevents outgoing updates from turning speculation into fact. It is a foundational capability in service incident management: detection, impact assessment, Incident Command organization, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and drills.

## 1. Learning Outcomes

After completing this lesson, learners can:

1. Distinguish facts, hypotheses, unknowns, assumptions, and decisions in incident records.
2. Write a fact with clear source, timestamp, scope, unit, and observation limitations.
3. Formulate grounded, testable hypotheses with criteria that could refute them.
4. Phrase unknowns as concrete questions with an accountable owner and a path to answers.
5. Handle conflicting evidence, missing data, stale telemetry, and correlation-based inferences.
6. Maintain a traceable evidence log and timeline when multiple responders investigate concurrently.
7. Update confidence levels without erasing history or turning old hypotheses into facts.
8. Communicate situation status to the Incident Commander, engineers, support, and stakeholders using precise language.

## 2. Three Core Information Categories

### 2.1. Fact — What Has Been Confirmed

A fact is a statement verifiable against concrete evidence. A strong fact answers: **what was observed, where, when, from which source, and within what scope?**

Examples:

- "Between 10:02–10:07 UTC, metric **checkout_http_requests_total** recorded 184 5xx responses in region **ap-southeast-1**."
- "Trace ID **abc...** has a span calling **payment-adapter** lasting 8.2 seconds and ending in timeout."
- "Deployment **checkout-api** version **2026.12.01-3** completed at 09:58 UTC per deployment events."
- "Synthetic checks using the test account in Singapore failed 3 consecutive times within the recorded window."

These statements do not assert causation. They describe observed evidence. A fact also states limitations: the metric covers only one region; traces are sampled; synthetics use one test account; deployment events confirm only rollout timestamp.

### 2.2. Hypothesis — An Explanation Under Test

A hypothesis is a candidate explanation accounting for one or more facts. It must have a basis and a way to test it.

Examples:

- "The **payment-adapter** connection pool may have exhausted following traffic growth."
- "The new **checkout-api** release may have altered downstream call timeouts."
- "Login failures may affect only tenants using a specific authentication policy."

A good hypothesis does not merely name a suspected component. It describes the mechanism that could produce the symptom and predicts what signs to look for. For instance, if the pool exhausted, we expect active connections to hit the limit, pool acquisition wait times to rise, and requests to time out before reaching the provider.

A hypothesis is not a conclusion. Even if several people agree or it sounds plausible, a hypothesis still needs evidence. Explicitly record confidence and the next verification test.

### 2.3. Unknown — What Is Not Yet Known

An unknown is an unanswered question or missing piece of data. Explicitly documenting unknowns stops the team from filling gaps with guesses.

Examples:

- "Checkout failure rate by tenant is unknown."
- "Unclear whether timeouts begin in the adapter, network, or provider."
- "No synthetic data is available yet from the third region."
- "Not yet verified whether any transactions were recorded twice."

An unknown should be written as an actionable question assignable to a person or team. "Cause unknown" is too broad; "Are requests timing out before the adapter sends them to the provider?" can be tested using traces, logs, and network telemetry.

### 2.4. Related Concepts

| Category | Meaning | Example |
|---|---|---|
| **Fact** | Observable/verifiable within a stated scope | "Endpoint p95 rose to 2.4 s over a 5-minute window" |
| **Hypothesis** | Explanation currently being tested | "A downstream dependency is increasing latency" |
| **Unknown** | Question without a reliable answer yet | "Unknown whether enterprise tenants are affected" |
| **Assumption** | Temporarily treated as true for planning, unverified | "Assuming all requests on the dashboard share the same latency definition" |
| **Decision** | Action choice made by an accountable authority | "Pause rollout per runbook" |
| **Action** | Specific task assigned for execution | "Compare latency by version and region" |

Do not mix assumptions into facts. If an assumption must be used to make a decision, record who accepted it, why it is needed, and when it must be re-verified. Decisions and actions are likewise not evidence proving a hypothesis.

## 3. Principles for Classifying Information

### Principle 1 — Record Observations Before Interpretations

Write what was seen before writing what you think it means. Example:

- Fact: "Timeouts calling **payment-adapter** rose from 2 to 96 in 5 minutes."
- Hypothesis: "The adapter may be running out of available connections."
- Unknown: "Unclear whether connections are held by the adapter or by slow provider responses."

Avoid writing "payment-adapter failed due to connection exhaustion" until pool metrics or direct evidence confirm that mechanism.

### Principle 2 — Every Fact Must Have Boundaries

A statement true in one time window or segment is not automatically true system-wide. Specify:

- Environment, cluster, region, tenant, or endpoint.
- Start/end times and timezone.
- Query window, sampling, and sample count if available.
- Relevant application version or configuration.
- Observation source and its limitations.

For instance, "no errors" should be replaced with "for 5 minutes starting 10:00 UTC, synthetic checks in region A recorded zero errors." That scope says nothing about region B or real users.

### Principle 3 — Temporal Correlation Does Not Prove Causation

A deploy occurring before errors rose is a fact about time ordering. "The deploy caused the errors" is a hypothesis to test. Look for differences between new and old versions, affected segments, concurrent changes, and evidence of the fault mechanism.

### Principle 4 — Do Not Turn Absence of Evidence into Evidence of Absence

Missing logs may stem from sampling, ingest lag, wrong timezone, or broken collectors. Missing alerts may mean rules do not cover that segment. State which sources were checked, which queries ran, and whether the source had sufficient data.

### Principle 5 — Record Both Supporting and Contradicting Evidence

A credible hypothesis must withstand scrutiny. If traces show timeouts at the adapter while adapter metrics look normal, record both. Never ignore contradicting data just because it makes the current hypothesis less neat.

### Principle 6 — Conclusion Changes Preserve History

When a hypothesis is refuted or confirmed, update its status and log the reason, timestamp, and updater. Never delete old hypotheses from the timeline; history helps the team see why earlier decisions were reasonable given the facts available at the time.

## 4. Workflow from Signal to Structured Record

### Step 1 — Capture the Initial Signal

Save alert IDs, ticket/report IDs, received timestamp, source data timestamp, environment, region, and links to dashboards/logs/traces. If signals arrive verbally, record the reporter by role, timestamp, and essential verbatim details; avoid storing unnecessary personal data.

Never edit original queries or dashboards without recording the change. When creating new queries, save filter conditions and time ranges so others can reproduce them.

### Step 2 — Break Every Statement into Separate Entries

Split compound statements into independent observations. "Deploy just finished and checkout failed because the adapter timed out" contains at least three claims:

1. A deployment event occurred at a timestamp.
2. Checkout exhibited a specific symptom.
3. Adapter timeouts may be a related mechanism.

Only the first two can be facts if backed by corresponding evidence. The causal "because" must stay in hypotheses until verified.

### Step 3 — Attach Sources and Evidence Identifiers

Each fact should link to an evidence item: query, log search, trace ID, deployment event, synthetic result, support case, or relevant document. Record retrieval paths and access controls. If evidence lives in a short-retention system, preserve IDs and required details per policy to avoid losing the trail.

### Step 4 — Write Testable Hypotheses

For each hypothesis, document:

- Which facts prompted the hypothesis.
- Which mechanism could explain the symptom.
- What signs are expected if the hypothesis holds.
- What data could refute or lower confidence in it.
- Next verification check, owner, and update time.

A hypothesis without a verification test is usually just a guess. If no test is clear yet, record it as an open question or investigation track rather than presenting it as a conclusion.

### Step 5 — Prioritize Unknowns

You do not need to list every trivial unknown. Prioritize unknowns capable of changing decisions around severity, scope, mitigation, data preservation, or communications. Each unknown needs a clear question, why it matters, an owner, and a plan to find the answer.

### Step 6 — Record Confidence and Evidence Quality

Use the team's consistent descriptive scale, e.g., low / medium / high. Confidence reflects support for a specific hypothesis, not the incident's severity.

- **Low:** only an indirect signal or correlation; multiple alternative explanations exist.
- **Medium:** multiple consistent pieces of evidence or one direct source, yet key gaps remain.
- **High:** direct, reproducible evidence consistent across independent sources with competing explanations checked.

Never mechanically sum points or assign "high" just because several dashboards agree. Multiple dashboards can share one collector or query. State the rationale for confidence so others understand the rating.

### Step 7 — Review and Update on the Incident Cadence

As new data arrives, determine which facts, hypotheses, unknowns, or decisions it changes. Record updater and timestamp. If new details alter active decisions or outgoing messages, notify the Incident Commander and relevant roles via official channels.

## 5. Quality of a Fact and Evidence

A reliable fact typically exhibits these attributes:

| Attribute | Verification Question |
|---|---|
| **Source** | Which system or person supplied the data, and is it traceable? |
| **Timestamp** | Event time or ingestion time? Which timezone? |
| **Scope** | Which services, regions, tenants, endpoints, or versions are included? |
| **Method** | Which query, filters, synthetic script, or verification method was used? |
| **Freshness** | How recent is the data? Any scrape/ingest gaps? |
| **Completeness** | Any sampling, dropped events, missing labels, or retention limits? |
| **Integrity** | Could data have been altered, duplicated, or affected by clock skew? |
| **Reproducibility** | Can someone else rerun the query or open the same evidence? |

### Common Evidence Sources

| Source | Facts It Can Support | Limitations to Record |
|---|---|---|
| Metrics | Rates, counts, latency, saturation over time | Aggregation, labels, scrape gaps, resets, low sample counts |
| Logs | Specific events, exceptions, request IDs, processing outcomes | Sampling, ingest lag, missing correlation IDs, log levels |
| Traces | Request paths, span durations, downstream errors | Sampling, missing spans, incomplete propagation |
| Deployment/config events | Versions, changes, and release timestamps | Does not prove the change caused errors |
| Synthetic checks | Behavior for scripted scenarios and test locations | Represents only configured accounts, runners, locations, and flows |
| RUM/client telemetry | User experience by client/version | Sampling, consent, SDK coverage, user networks |
| Support reports | Symptoms described by customers | May lack timestamps, request IDs, and denominators |
| Database/queue telemetry | Connections, locks, lag, backlogs, throughput | Requires understanding metric semantics and workloads |
| Human observation | Direct operation results or owner confirmation | Must record observer, method, and timestamp |

One source may suffice to confirm a narrow fact yet fail to justify a broad conclusion. For example, one specific trace confirms that request timed out on a certain span; it does not prove the entire service is failing.

## 6. Separating Observation, Interpretation, and Causality

In incident notes, certain verbs can accidentally turn interpretation into fact. Choose precise wording:

| Misleading Phrasing | Verifiable Phrasing |
|---|---|
| "The database broke checkout" | "Traces of failing requests show prolonged database query spans; database is a hypothesis under check" |
| "The deploy caused 5xxs" | "5xxs began rising after deployment; comparing versions and related changes" |
| "The provider is down" | "Requests from adapter to provider are timing out; no independent confirmation of provider status yet" |
| "No users are affected" | "No support reports seen in checked channels; complete user data not yet available" |
| "Recovered" | "Error rate returned to baseline for 10 minutes and synthetic checkout passes; other regions still need verification" |

Avoid words like "definitely," "obviously," "caused by," "due to," or "completely" when evidence shows only correlation or a narrow scope. When a mechanism is proven, cite the direct evidence and the exact scope where the conclusion holds.

## 7. Handling Conflicting Evidence

Conflicting evidence is not a reason to cherry-pick whichever source you prefer. Determine why sources disagree:

1. **Different scope:** a global dashboard and one tenant's traces can both be accurate.
2. **Different time windows:** 5-minute metrics and instantaneous log events do not describe the exact same requests.
3. **Different semantics:** HTTP 200 at the gateway may confirm only that the gateway received the request, not that business work finished.
4. **Different sampling:** traces may retain only a fraction of requests; logs may drop under high load.
5. **Different latency:** delayed ingestion can make event ordering look wrong.
6. **Clock skew:** timestamps across nodes are unsynchronized.
7. **Wrong query or labels:** filters exclude certain versions or regions.

While conflicts remain unexplained, keep both pieces of evidence, lower hypothesis confidence, and create a concrete unknown. Do not force data into a single tidy narrative.

### Example

- Fact A: overall dashboard shows a 0.3% error rate.
- Fact B: logs for **tenant-42** show 40 failed login requests in 5 minutes.
- Hypothesis: errors affect only a tenant cohort or authentication policy.
- Unknown: how many total requests did that tenant send, and are tenants sharing the same policy also affected?

These two facts do not conflict if the aggregate dashboard hides a small segment. The next step is segmenting metrics by tenant/policy or running a query with appropriate cardinality.

## 8. Organizing Evidence Logs and Timelines

An evidence log stores referenceable evidence items; a timeline records the sequence of events, observations, decisions, and actions. Both link together yet serve distinct purposes.

| ID | Event Time | Type | Content | Source | Recorder |
|---|---|---|---|---|---|
| E-01 | 10:02 UTC | Fact | Checkout 5xx alert transitioned to firing | Alert link | On-call |
| E-02 | 10:04 UTC | Fact | Synthetics in region A failed | Probe result | On-call |
| H-01 | 10:05 UTC | Hypothesis | Payment dependency may be timing out | E-01, E-02 | Technical lead |
| U-01 | 10:06 UTC | Unknown | Scope by tenant unknown | No data yet | Service owner |

Timelines must distinguish:

- **Event time:** when the event occurred.
- **Observed time:** when the responder or system noticed it.
- **Recorded time:** when the entry was logged in the record.
- **Decision time:** when an accountable authority made a decision.

If only one timestamp is recorded, specify which time type it represents. For late-arriving information, retain both event time and observed/recorded time whenever possible.

Never rewrite historical timestamps to make a timeline look tidy. If an error is found, add a correction note and the reason.

## 9. Managing Hypotheses Through a Lifecycle

A hypothesis should carry an explicit status:

- **Proposed:** newly raised, no verification test run yet.
- **Testing:** assigned to an owner and actively under inspection.
- **Supported:** backed by supporting evidence, though insufficient to claim confirmed cause.
- **Rejected:** contradicting evidence strong enough to stop pursuing this hypothesis.
- **Confirmed within scope:** mechanism verified within a stated scope.
- **Superseded:** replaced by another hypothesis or a better explanation.

Never mark "confirmed" without stating scope. A connection pool exhausting on one instance may be confirmed, yet that does not prove it caused every failing request.

### How to Test a Hypothesis

For each hypothesis, ask:

1. If the hypothesis is true, what signs do we predict we will see?
2. If the hypothesis is false, what signs would likely be absent?
3. Is there direct evidence or only correlation?
4. Do competing hypotheses explain the same facts?
5. Which test carries the lowest risk while distinguishing between hypotheses?
6. Who has authority and expertise to run the test?
7. Which decision will change based on the outcome?

Prioritize tests that differentiate multiple hypotheses with minimal impact. Never run tests likely to elevate errors or modify production data without proper authority, approval, and runbooks.

## 10. Walkthrough Example: Checkout Timeouts

Suppose an e-commerce system comprises **edge-gateway**, **checkout-api**, **payment-adapter**, and an external payment provider. The figures below are illustrative only.

### Confirmed Facts

| ID | Fact | Source and Scope |
|---|---|---|
| F-01 | **Checkout5xx** alert fired at 10:02 UTC | Alert rule; production |
| F-02 | In 10:00–10:05 UTC, checkout 5xx rate rose from 0.4% baseline to 11% | Metrics; region A; request count recorded |
| F-03 | Synthetic checkout failed 3 times in region A | Probes; test account |
| F-04 | 12 failing traces show downstream spans to **payment-adapter** ending in timeout | Trace store; error sample, not all requests |
| F-05 | **checkout-api** deployment completed at 09:58 UTC | Deployment event |

### Hypotheses Under Test

| ID | Hypothesis | Basis | Verification Test |
|---|---|---|---|
| H-01 | **payment-adapter** may have exhausted its connection pool | F-04 shows timeouts on downstream calls | Check active/waiting pool counts, logs, and connection metrics |
| H-02 | Changes in **checkout-api** may have altered timeouts or retries | F-05 preceded F-02 | Compare config and request behavior across versions |
| H-03 | External provider may be responding slowly | Adapter calls timing out | Cross-check provider status and outbound request durations |

### Unknowns to Resolve

| ID | Question | Why It Matters | Suggested Owner |
|---|---|---|---|
| U-01 | What are error rates by tenant and in other regions? | Defines user scope | Service owner |
| U-02 | Do timeouts happen before leaving the adapter or after sending to the provider? | Separates pool/network/provider | Payment-adapter owner |
| U-03 | Did the provider process any transactions that checkout recorded as failed? | Risk of inconsistent order states | Payment/data owner |
| U-04 | Did the new release alter retries or timeouts? | Evaluates H-02 | Checkout owner |

### What Must Not Be Recorded Right Now

Do not write "provider caused the outage" or "new deploy is the root cause." Current facts establish only checkout failures, trace timeouts on the adapter call, and a preceding deployment. Multiple mechanisms can still explain the data.

### Updating After New Evidence Arrives

Suppose further checks show:

- Adapter pool metrics have not hit limits.
- Logs record requests leaving for the provider and responses arriving after timeout.
- The provider's status page notes degraded performance over the same window.

H-01 can be updated to **Rejected** or lowered in confidence; H-03 moves to **Supported** with higher confidence. Even then, confirming the provider as the cause within incident scope requires cross-checking request IDs, outbound timings, provider service scope, and error types. Record the new findings, sources, updater, and time; keep H-01's history intact.

## 11. Facts, Hypotheses, and Unknowns Record Template

This template can be used in incident tickets or coordination docs. Replace example values with real data:

~~~yaml
incident_id: INC-EXAMPLE-001
last_updated: "2026-12-01T10:15:00Z"
updated_by: "Incident scribe"
scope:
  environment: production
  services:
    - checkout-api
    - payment-adapter
  regions:
    - ap-southeast-1
facts:
  - id: F-01
    statement: "Checkout 5xx rate rose to 11% in 5-minute window"
    event_time: "2026-12-01T10:00:00Z/2026-12-01T10:05:00Z"
    source: "Metrics dashboard URL"
    limitations: "Region ap-southeast-1 only"
hypotheses:
  - id: H-01
    statement: "Payment adapter may have exhausted connection pool"
    status: testing
    confidence: medium
    supported_by:
      - F-04
    contradicting_evidence: []
    next_test: "Inspect active/waiting connections and timeout logs"
    owner: "Payment-adapter on-call"
unknowns:
  - id: U-01
    question: "Did the provider process any transactions where checkout reported timeout?"
    impact: "Could create inconsistent order states"
    owner: "Payment/data owner"
    next_step: "Reconcile transaction IDs against provider report"
decisions:
  - id: D-01
    statement: "Declare incident per internal criteria"
    decided_at: "2026-12-01T10:08:00Z"
    owner: "Incident Commander"
~~~

Never put secrets, access tokens, card details, personal data, or sensitive payloads into the record. Use IDs and access-controlled links back to source systems. Where details must be protected, record the reference location and authorized access groups per policy.

## 12. Tailoring Communication by Audience

The same set of facts may require different framing for different audiences, yet certainty levels must never be altered.

### For the Incident Commander

State impact, key facts, top hypotheses, decision-affecting unknowns, and coordination asks:

> "Confirmed production checkout in region A has 11% 5xx over a 5-minute window with 3 synthetic failures. 12 failing traces show timeouts on downstream adapter calls. Pool exhaustion and provider latency are two hypotheses; tenant scope and transaction states are unknown. Need payment owner to check outbound timing while data owner reconciles transaction state."

### For Engineering Teams

Provide evidence IDs, queries, trace IDs, timestamps, versions, steps tried, and assigned verification tests. Distinguish what needs checking from what has been concluded.

### For Support or Users

Share only confirmed impact, support actions, and expected update times per communications policy. Never present internal hypotheses as official causes. Never share sensitive technical internals or customer data.

### For Leadership

State business impact, known scope, certainty level, decisions, and risks. Avoid listing deep technical trivia without stripping away the data's boundaries.

## 13. Using Facts and Unknowns in Decisions

Not every unknown blocks action. Classify unknowns by how they impact decisions:

| Unknown Type | Example | How to Handle |
|---|---|---|
| **Decision-critical** | Are transactions being double-processed? | Prioritize checking immediately; consider authorized data-protection actions |
| **Scope-critical** | How many tenants/regions are affected? | Assign owner to segment and update severity |
| **Cause-related** | Are timeouts in the adapter or provider? | Continue investigating; do not wait to mobilize if impact is already high |
| **Recovery-related** | Have synthetics verified all regions? | Include in recovery verification criteria |
| **Low-priority detail** | Which extra stack frame appeared in a secondary log? | Note it, but never let it delay major decisions |

When facts establish severe impact, declare an incident or escalate even while cause-related unknowns remain. When an unknown involves data loss or security, use dedicated procedures and authorized decision-makers.

## 14. Common Pitfalls

| Pitfall | Consequence | Better Practice |
|---|---|---|
| Recording hypotheses as facts | Misleads investigation and comms | Label clearly and cite evidence |
| Recording facts without timestamps/scope | Readers assume broader scope than data supports | Include window, timezone, and scope |
| Treating multiple dashboards as independent sources | Inflates confidence | Trace pipelines back to underlying queries |
| Recording only supporting evidence | Ignores contradicting data | Maintain a contradicting-evidence section |
| Omitting unknowns | Gaps get filled with guesses | Phrase as owned questions |
| Using "not seen" to conclude "does not exist" | Misses faults outside observed scope | Note test limitations |
| Deleting refuted hypotheses | Loses decision history | Retain rejected status and rationale |
| Conflating confidence with severity | Confuses certainty with impact size | Track as two separate fields |
| Updating the record without telling the IC | Decisions rely on stale context | Report updates that affect decisions |
| Putting sensitive data in incident channels | Increases exposure risk | Use access-controlled references |

## 15. Self-Check Exercises

**Question 1.** Deployment finished at 10:00, and error rate jumped at 10:03. Is "the deployment caused the errors" a fact?

**Suggested answer:** No. The two timestamps are facts if backed by sources. Causation is a hypothesis to test by comparing versions, affected scope, and fault mechanisms.

**Question 2.** Overall dashboard shows zero errors, yet one tenant sees many login timeouts. How should you record this?

**Suggested answer:** Record the global dashboard fact and the per-tenant fact separately, each with its scope and query. Create a hypothesis that errors are scoped by tenant or masked by aggregate dashboards; unknowns include that tenant's total requests and whether tenants with similar traits are affected.

**Question 3.** No traces were found for failing requests. Can you conclude requests never reached that service?

**Suggested answer:** No, unless tracing coverage and sampling are verified sufficient to support that conclusion. Record "no traces found in the queried dataset," and check propagation, sampling, and other logs.

**Question 4.** Three engineers agree on a hypothesis without direct evidence. Does confidence automatically become high?

**Suggested answer:** No. Consensus never substitutes for evidence. Record the hypothesis, its rationale, verification method, and competing explanations.

**Question 5.** An unknown about transaction state could alter mitigation decisions. Should it wait until after root-cause investigation finishes?

**Suggested answer:** No. Prioritize unknowns capable of changing decisions about data or customers. Assign an owner to verify in parallel with root-cause investigation.

## 16. Record Quality Checklist

- [ ] Facts are written as verifiable statements.
- [ ] Every fact includes source, timestamp, timezone, scope, and data limitations.
- [ ] Hypotheses are clearly marked, with supporting facts and contradicting evidence.
- [ ] Every hypothesis has a verification method, owner, and status.
- [ ] Unknowns are concrete questions prioritized by decision impact.
- [ ] Assumptions are separated with re-verification conditions.
- [ ] Decisions and actions have accountable owners and timestamps.
- [ ] Hypothesis confidence is never confused with severity.
- [ ] Conflicts across data sources are documented rather than forced into one story.
- [ ] Timelines distinguish event time, observed time, and decision time.
- [ ] Conclusion changes preserve history and rationale.
- [ ] Records contain no secrets or unnecessary sensitive data.
- [ ] Incident Commander and coordinating roles received decision-affecting updates.

**The output of proper documentation** is a transparent picture of the situation: what is known, what is suspected, what is unknown, where the evidence sits, and who will check next. When everyone works from those same boundaries, the team investigates faster, makes grounded decisions, and communicates truthfully even before the incident is resolved.
