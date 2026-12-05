# Preparing Incident Response Procedures and Operational Handovers

## 1. Why Does a Spring AI Application Need Dedicated Incident Procedures?

A Spring AI service spans many interdependent components: user-facing serving APIs, `ChatModel`, `EmbeddingModel`, `VectorStore`, retrieval pipelines, tool calling, evaluators, judge models, queues, telemetry exporters, OpenTelemetry Collector, and evaluation result stores. A failure in one component often manifests in another.

For example, users experience slow answers. The root cause could be rising generation provider latency, slow `VectorStore` queries, exhausted connection pools, evaluators running synchronously by mistake, or GC pauses caused by batch evaluation runs. A dashboard showing only API p95 cannot isolate the fault. Likewise, an evaluator may return verdicts while the result store fails to commit; quality dashboards then lack results even though model calls succeeded.

The lesson **“Preparing Incident Response Procedures and Operational Handovers”** belongs to the **Operations** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while tracking metrics, traces, cost, and latency to uncover regressions across prompt, model, and pipeline versions.

The objective is to build a repeatable response workflow: accurate detection, severity classification, evidence preservation, impact containment, safe recovery, data verification, and thorough handovers between on-call shifts.

## 2. Incident Response Principles

A sound procedure must protect users, data, and investigative clarity:

1. **Prioritize business impact:** restore serving and protect data before polishing dashboards.
2. **Separate symptoms from root causes:** an API timeout is a symptom; it is not enough to conclude the model provider failed.
3. **Controlled changes:** record who changed what, when, why, and how to roll it back.
4. **Preserve provenance:** never alter the rubric/model version of an already running job mid-flight.
5. **Never fabricate results:** an evaluator failure is `ERROR`/`UNKNOWN`, never turned into `PASS`.
6. **Preserve evidence:** capture timelines, trace IDs, config versions, error codes, and relevant queries.
7. **Bound retries:** prevent retry storms and unexpected model spend.
8. **Verified recovery:** close an incident only after verifying serving, evaluation, and data integrity.
9. **Clear handovers:** the incoming owner must know current status, open risks, and next actions.
10. **Learn from the system:** post-incident reviews focus on systemic causes and preventive measures, not blaming individuals.

Never apply multiple concurrent changes before understanding each change's effect. If urgent containment forces rapid action, record before/after states for analysis once the service stabilizes.

## 3. Incident Lifecycle

An incident typically moves through these stages:

```mermaid
flowchart TD
    D["Detect signal"] --> T["Triage and declare"]
    T --> C["Contain impact"]
    C --> R["Recover service"]
    R --> V["Verify data and SLO"]
    V --> H["Handover / close"]
    H --> P["Post-incident review"]
    P --> A["Preventive actions"]
    A -. "improve alerts/runbooks" .-> D
```

| Stage | Goal | Output |
| --- | --- | --- |
| Detect | Recognize abnormal signals | Alert or incident report |
| Triage | Determine scope and severity | Severity, owner, initial hypothesis |
| Contain | Reduce ongoing impact | Controlled mitigation |
| Recover | Restore failing components | Services and workers operational |
| Verify | Validate quality and data | Recovery evidence |
| Handover/close | Transfer or conclude | Timeline, unresolved risks, owner |
| Review | Identify systemic causes | Action items with owners/deadlines |

An unresolved incident can be handed over between on-call shifts. Handing over does not mean closing the incident.

## 4. Classifying Severity by Impact

Severity must reflect real impact, scope, and duration—not merely an exception type.

| Level | Description | Examples |
| --- | --- | --- |
| **SEV-1 Critical** | Widespread outage, serious data leak, or major integrity breach | Most RAG requests fail; sensitive prompts/contexts exposed; verdicts misrecorded at scale |
| **SEV-2 High** | Significant degradation of a core flow or customer segment | Generation p99 breaches SLO; widespread provider 429s; result store drops critical results |
| **SEV-3 Moderate** | Partial functionality affected, workaround available | Slow judge model grows evaluation backlog; trace export fails while serving stays healthy |
| **SEV-4 Low** | Minor impact or internal issue not yet affecting users | Dashboard panel missing labels; one canary cohort delayed |

These levels are sample policies. Organizations must calibrate them to their SLOs, data sensitivity, and service commitments.

When classifying, evaluate at minimum:

- error rate and latency relative to baseline/SLO;
- count of impacted users, tenants, operations, or regions;
- whether generation, retrieval, tool calling, or evaluation is failing;
- whether evaluation results are lost or duplicated;
- whether sensitive data is at risk of exposure;
- whether provider cost or token usage is spiking abnormally;
- whether a safe workaround exists.

If data is incomplete, assign a provisional severity and set a time to reassess.

## 5. Incident Roles

During major incidents, explicit role assignment prevents multiple people from making conflicting changes:

| Role | Responsibilities |
| --- | --- |
| Incident Commander (IC) | Coordinates response, sets priorities, decides escalation, and confirms closure |
| Operations Lead | Executes containment, rollbacks, scaling, and recovery |
| Technical Lead/SME | Investigates Spring AI, providers, retrieval, evaluators, or telemetry |
| Communications Lead | Drafts stakeholder updates over approved channels |
| Scribe | Records timeline, decisions, evidence, and actions |
| Service Owner | Confirms SLOs, business requirements, and accepts recovery |

Smaller incidents can combine roles, but one person must hold decision authority. Investigators should never send external or customer communications unilaterally without authorization under organizational policy.

## 6. Detection Signals and Symptom Grouping

Group signals by layer:

| Layer | Signals | First Question |
| --- | --- | --- |
| Serving API | Request rate, error ratio, p95/p99 | Are users impacted? |
| Generation | Model latency, 429/5xx, timeouts, token usage | Provider or adapter issue? |
| Retrieval | Embedding latency, vector query latency, empty results | Is context retrieved accurately? |
| Tool calling | Tool errors, timeouts, invalid arguments | Tool backend or orchestration issue? |
| Evaluation | Judge latency, verdict distribution, queue age | Quality drop or evaluator failure? |
| Result store | Write/commit errors, pool pending, replication lag | Are results persisted durably? |
| Telemetry | Queue/drop/export failures, collector refused | Are we losing observability? |
| Cost | Tokens, requests, spend, retry rate | Is spend threatening budget? |

Every alert needs a query, severity, owner, and runbook. An alert merely stating “AI service unhealthy” without metrics, thresholds, or linked dashboards slows triage.

## 7. Triage Workflow for the First 15 Minutes

A starting checklist:

1. Confirm whether the alert is still firing or self-recovered.
2. Identify start time and most recent deployment/config changes.
3. Check serving error rate, p95/p99, and request volume.
4. Classify impacted operations: chat, embedding, vector search, tool, or evaluation.
5. Slice by provider, model profile, environment, and region.
6. Check dependency status: providers, `VectorStore`, databases, brokers, Collector.
7. Check queue depth, oldest job age, retries, and drops.
8. Identify what data risks loss, duplication, or version mismatch.
9. Pick one evidence-backed hypothesis and the smallest containment action.
10. Record owner, severity, next update time, and rollback criteria.

Do not spend the entire first 15 minutes reading random logs. Start from symptoms and representative trace/correlation IDs, then broaden once a hypothesis forms.

## 8. Preserving Evidence Before Making Changes

Before rolling back or restarting, capture if conditions permit:

- incident ID, start time, and detection time;
- deployment version, config snapshot ID, and checksum;
- prompt/rubric/judge/dataset versions;
- sampling policy and exporter endpoint profile (without secrets);
- trace IDs and span links for representative requests;
- dashboard/query URLs or query expressions;
- error codes, provider request IDs, and status codes;
- queue depth, retry counts, and drop counts;
- job IDs, attempt IDs, and result store status;
- changes applied and timestamps.

Never paste raw prompts, completions, document contexts, API keys, or personal data into incident tickets without explicit authorization and clear necessity. Use controlled references, redacted samples, and trace IDs instead of sensitive payloads.

If an active incident is causing data loss or leakage, containment may take precedence over exhaustive evidence gathering. Document what evidence could not be captured and why.

## 9. Runbook: Generation Provider Slow or Returning Errors

**Symptoms:** API latency rises, `ChatModel` timeouts/429/5xx, rising token usage or retries.

Investigation:

1. Slice errors by provider, model ID/profile, and region.
2. Check official provider status/quota channels.
3. Compare generation latency against retrieval and tool spans.
4. Check connection pools, DNS/TLS, and timeouts.
5. Determine whether retries are amplifying request volume.
6. Check whether a model alias/deployment changed recently.

Containment may include reducing retries, lowering concurrency, switching to a pre-validated fallback model, or temporarily throttling impacted operations. Fallback models must be compatible on context window, output schema, safety, and quality; never fail over blindly to an arbitrary model just because its endpoint responds.

Once the provider recovers, ramp traffic up gradually while watching p95/p99, error ratio, token cost, and quality on a canary dataset.

## 10. Runbook: Retrieval or `VectorStore` Degradation

**Symptoms:** ungrounded answers, empty context, rising retrieval latency, or abnormal top-k results.

Checks:

- embedding model/version and vector dimension;
- which index/collection is being queried;
- chunking, filter, top-k, and reranker versions;
- vector store health, query latency, and connection pool;
- empty-result rate and document count;
- recent metadata/schema migrations;
- actual context snapshots supplied to generation.

Containment may revert to a known-good index/pipeline version or temporarily disable a newly added filter proven to cause errors. Never alter embedding dimensions or index mappings in place without a compatible migration.

Upon recovery, run golden retrieval cases and fact-checking/relevance evaluations against the same dataset. Verify both retrieval recall and groundedness—not just HTTP success.

## 11. Runbook: Tool Calling Failures

**Symptoms:** model selects wrong tools, invalid arguments, tool backend timeouts, or tool results missing from context.

Investigation:

1. Inspect traces covering tool selection, tool execution, and response handoff.
2. Determine whether the fault sits in model decision, schema validation, or the tool service.
3. Check tool names/versions and JSON schemas.
4. Check timeouts, retries, and idempotency for side-effecting tools.
5. Verify tool results are appended to the conversation in the right order.
6. Check for expired permissions/credentials.

For tools with side effects, never retry blindly without knowing whether the prior invocation executed. Use idempotency keys and reconcile business state before redriving.

If disabling a tool is necessary, turn off only the impacted tool via a defined feature flag; verify prompts/models degrade gracefully and communicate functional limits clearly.

## 12. Runbook: Evaluator or Judge Model Degradation

**Symptoms:** growing evaluation backlog, judge timeouts/429s, sudden pass rate shifts, or unstable verdicts.

Checks:

- rubric/prompt/judge model versions and checksums;
- dataset/context snapshots;
- sample rate and evaluators per request;
- judge concurrency, RPM/TPM quotas, and retries;
- evaluator timeouts, queue wait times, and oldest job age;
- raw criterion scores and aggregate scoring version;
- ratio of `ERROR`/`UNKNOWN`/`SKIPPED` vs. `PASS`/`FAIL`.

If the judge provider fails while evaluation is purely post-hoc monitoring, reduce sampling or pause workers per policy; generation serving continues unaffected if decoupled from the judge. Never turn timeouts into `PASS`.

If a new rubric has semantic bugs, point the active pointer back to a good version for new jobs. In-flight jobs should continue pinned, cancel/requeue, or quarantine under an audited decision. Preserve results created by the buggy version for analysis; never overwrite history.

## 13. Runbook: Telemetry Exporter or Collector Failure

**Symptoms:** metrics/traces fail to reach backends, queues grow, dropped spans, or exporter errors.

Distinguish:

- whether the app creates observations/spans;
- whether the SDK queue drops items;
- whether exporter endpoints/auth/TLS are valid;
- whether the Collector receiver accepts data;
- whether processors filter/drop items;
- whether the Collector's exporter delivers data;
- whether the backend ingests/indexes fresh data.

When telemetry serves observability only, never let a Collector outage fail API liveness or block request threads. Lower sampling, cap queues, and keep the business path running. Maintain an independent health channel so operators still know telemetry is dropping.

After recovery, verify fresh canary metrics/traces appear; never assume backlogs flushed cleanly solely because health endpoints look green.

## 14. Runbook: Result Store or Evaluation Queue Failure

**Symptoms:** stuck jobs, result write failures, duplicate attempts, growing DLQ, or oldest job age breaching thresholds.

Steps:

1. Check database availability, write latency, and connection pools.
2. Check broker/queue consumer lag and dead-letter counts.
3. Inspect job states, attempt history, lease owners, and lease expiry.
4. Check whether a result row already committed before calling the judge again.
5. Verify the job's config snapshot and checksum.
6. Retry only eligible jobs under the same snapshot within retry budgets.
7. Move poison inputs or ambiguous states to `NEEDS_REVIEW`/DLQ.
8. Reconcile batch item counts against result records.

Never mark a job `COMPLETED` before the result store commits. Never create a second result for a job that already has a committed result under the same identity. If database writes fail after receiving a judge response, resume persistence from a checkpoint rather than re-calling the judge if output was durably staged.

## 15. Containment: Reducing Impact Without Losing Recoverability

Common containment actions:

| Action | When Appropriate | What to Monitor |
| --- | --- | --- |
| Lower evaluation sample rate | Judge quota/queue overloaded | Coverage and skipped count |
| Pause evaluation consumers | Severe judge or result store failure | Queue age, backlog, and deadlines |
| Lower judge concurrency | Provider 429s or connection contention | Throughput and oldest job age |
| Disable non-essential evaluators | Evaluation is post-hoc | Job states and policy exceptions |
| Switch to fallback model | Generation provider failing | Quality, schema compatibility, cost |
| Lower trace sampling | Collector/backend overloaded | Trace coverage and drop rate |
| Disable specific tool | Tool backend failing | Fallback behavior and business restrictions |
| Roll back rubric/prompt | Confirmed regression | Version pinning and result provenance |

Keys like `app.evaluation.enabled` or `app.evaluation.sample-rate` are application-defined properties, not built-in Spring AI properties. Use only pre-implemented, tested feature flags; never edit production config files ad hoc outside change-management processes.

## 16. Safe Rollback

Before rolling back, pinpoint the exact component to revert:

- application image;
- prompt template;
- rubric artifact;
- judge model profile;
- retrieval/index version;
- instrumentation/telemetry schema;
- sampling policy;
- database schema or worker contract.

Procedure:

1. Freeze related rollouts.
2. Identify the last-known-good version and checksum.
3. Verify database/schema compatibility with older code.
4. Pin active pointers or deployments back to the good version.
5. Classify in-flight evaluation jobs.
6. Never mutate config snapshots on already-created jobs.
7. Run fixed canary requests/evaluations.
8. Re-open traffic/consumers incrementally.
9. Verify SLOs, result integrity, telemetry freshness, and cost.
10. Record a change log and rollback rationale.

Never roll back a database via backup restore when only an active config pointer needs reverting. Restores wipe valid data created after the backup. For schema migrations, favor expand-and-contract migrations compatible with both old and new workers.

## 17. Recovering Incomplete Evaluation Jobs

Job recovery must distinguish:

- `QUEUED`: not yet claimed by a worker;
- `RUNNING` with active lease: worker may still be processing;
- `RUNNING` with expired lease: needs reconciliation;
- `RETRY_WAIT`: awaiting retry time;
- `COMPLETED`: result committed;
- `FAILED`: permanent failure or retry budget exhausted;
- `EXPIRED`: deadline exceeded;
- `NEEDS_REVIEW`: ambiguous state requiring manual decision;
- `CANCELLED`: cancelled with an audit reason.

Before redriving:

1. Check the result store by job ID/idempotency key.
2. Verify snapshot/rubric/judge versions.
3. Inspect provider request IDs and checkpoints.
4. Check attempt counts, deadlines, and retry budgets.
5. Confirm old leases expired and stale fencing tokens/attempt numbers are rejected.
6. Retry the same job if continuing the original run.
7. Create a new rerun job if switching to a new version.
8. Log audit events for cancels, retries, redrives, and manual overrides.

Never promise exactly-once remote model inference. Combine at-least-once delivery, idempotent result writes, and reconciliation. Retrying after a timeout can incur extra model calls and charges if the provider already processed the earlier request.

## 18. Verifying Recovery After Containment or Rollback

Move an incident to recovering/resolved only with verified evidence:

| Area | Check | Evidence |
| --- | --- | --- |
| Serving | Request rate, error ratio, p95/p99 | SLOs back within thresholds |
| Generation | Model call success/latency | Canary requests succeed |
| Retrieval | Golden queries and contexts | Context/recall matches expectations |
| Tool calling | Tool execution and idempotency | Test cases create no duplicate side effects |
| Evaluation | Judge success, status distribution | Canary verdicts valid |
| Result store | Commit/readback | Result records queryable |
| Queue | Oldest age and backlog | Backlog shrinking smoothly |
| Telemetry | Metric/trace canary freshness | Backend returns fresh data |
| Quality | Golden dataset and rubric version | Zero critical regressions |
| Cost | Token usage/retries | Spend stabilized within budget |

Do not check a single successful request and declare victory. Watch a sufficiently long observation window to confirm errors do not return and backlogs keep draining.

## 19. Escalation and Required Information

Escalate when:

- severity increases or impact scope widens;
- sensitive data exposure is suspected;
- result integrity cannot be verified;
- provider outage/quota exceeds the service team's authority;
- database/broker intervention requires admin privileges;
- rollback risks breaking schemas or losing data;
- the incident exceeds target recovery times.

Minimum details for escalation:

- incident ID and severity;
- start/detection timestamps;
- impacted services/environments/regions;
- symptoms and business impact;
- hypotheses tested;
- redacted trace IDs/job IDs;
- config/model/rubric versions;
- actions already taken and outcomes;
- remaining open risks;
- decisions or permissions requested.

Never send secrets, raw prompts/contexts, or customer data over unapproved channels.

## 20. Incident Status Updates

Internal updates should be concise, timestamped, and state the next action. Sample template:

```text
[INCIDENT UPDATE]
Incident: INC-2026-0042
Severity: SEV-2
Status: INVESTIGATING
Impact: Evaluation jobs are running slow; serving API shows no SLO breach yet.
Since: 10:15 UTC
Evidence: Judge timeouts rising, evaluation queue oldest age 8 minutes.
Mitigation: Reduced judge concurrency; generation profile unchanged.
Next action: Reconcile job leases and verify provider quota.
Next update: 10:45 UTC
Owner: Evaluation Operations
```

This is a template for responders to share over approved internal channels. Never send customer-facing or external updates automatically without proper authorization.

Avoid saying “fixed” merely after restarting processes. Clearly separate verified facts, active hypotheses, and the next update time.

## 21. Shift Handovers

Handovers must give the incoming responder everything needed to continue without reconstructing history from scratch.

A solid handover includes:

1. Incident ID, severity, status, and current incident commander.
2. User impact and remaining affected scope.
3. Brief timeline and most recent changes.
4. Current hypothesis with supporting/refuting evidence.
5. Active mitigations and how to revert them.
6. Versions of application, prompts, rubrics, judges, retrieval, and telemetry.
7. Queue depth, oldest job age, retries, DLQs, and result reconciliation state.
8. Redacted trace/query/dashboard references.
9. Completed work and remaining work.
10. Next actions with owners and deadlines.
11. Pending escalations.
12. Next update timestamp and explicit confirmation from the incoming owner.

Never hand over with a vague “monitoring.” Specify which metrics are watched, at what thresholds, and who acts if breached.

## 22. Sample Handover Record

Use a template like this in incident tickets or shift-management tools:

```yaml
handover:
  incidentId: INC-2026-0042
  severity: SEV-2
  status: MITIGATING
  service: spring-ai-evaluation-observability
  environment: production
  currentOwner: evaluation-ops
  nextOwner: platform-on-call
  updatedAt: "2026-11-27T10:30:00Z"

  impact:
    serving: within_slo
    evaluation: backlog_increasing
    telemetry: traces_delayed
    resultIntegrity: not_confirmed

  versions:
    application: "2.8.1"
    rubric: "rag-rubric-v5"
    judgeProfile: "judge-small-stable"
    retrieval: "retrieval-v7"
    samplingPolicy: "sample-prod-4"

  evidence:
    dashboard: "internal-dashboard-reference"
    traceIds:
      - "redacted-trace-reference"
    jobIds:
      - "redacted-job-reference"

  mitigation:
    action: "judge concurrency reduced"
    enabledAt: "2026-11-27T10:20:00Z"
    rollback: "restore previous concurrency after quota recovery"

  openRisks:
    - "Some jobs have expired leases; reconciliation pending"
    - "Judge provider quota not yet confirmed"

  nextActions:
    - owner: platform-on-call
      action: "reconcile expired evaluation jobs"
      dueAt: "2026-11-27T11:00:00Z"
    - owner: evaluation-ops
      action: "verify result-store write/readback"
      dueAt: "2026-11-27T11:15:00Z"

  nextUpdateAt: "2026-11-27T11:30:00Z"
```

This is a sample schema. Real tooling should validate required fields, UTC timestamps, valid owners, and prohibit secrets. Mark states `unknown` or `not_confirmed` when evidence is missing rather than guessing.

### Handover Confirmation

The incoming responder should confirm:

- they read impact and open risks;
- they accepted coordination/ownership;
- they understand active mitigations and how to revert them;
- they agree to next actions and deadlines;
- they know relevant escalation contacts and runbooks.

Transfer ownership only after the incoming responder confirms per organizational shift procedure.

## 23. Post-Incident Review and Action Items

Once the incident stabilizes, hold a review to reduce recurrence risk:

- timeline from detection through containment/recovery;
- whether alerts fired early enough with sufficient context;
- which hypotheses proved true/false;
- which changes helped or worsened the incident;
- why queues, quotas, exporters, or result stores hit limits;
- what data was dropped, duplicated, or needs re-evaluation;
- whether runbooks missed steps or listed wrong owners;
- what SLOs, capacities, and sampling policies need adjustment.

A strong action item specifies:

- description of the systemic issue;
- concrete action;
- owner;
- deadline;
- priority;
- completion verification criteria;
- link to incident/evidence.

Example: “Add alert when evaluation queue oldest age exceeds 5 minutes for 10 consecutive minutes; owner Evaluation Platform; verify via staging load test.” Better than “improve monitoring.”

Never use postmortems to assign personal blame. Focus on conditions enabling the failure, why guardrails did not stop it, and what changes lower future risk.

## 24. Preparing Before Incidents Happen

A service readiness pack should include:

| Operational Asset | Required Contents |
| --- | --- |
| Service map | API, model providers, `VectorStore`, tools, queues, DB, Collector |
| SLO/SLI | Availability, latency, quality, freshness, and cost |
| Dashboards | Serving, retrieval, judge, queues, telemetry, and result store |
| Alerts | Thresholds, severities, owners, runbooks |
| Runbooks | Provider, retrieval, tool, evaluator, telemetry, storage |
| Rollback map | Last-known-good versions and compatibility |
| Recovery plan | Job states, idempotency, leases, DLQ, reconciliation |
| Access | Required permissions, break-glass, and auditing |
| Secrets | Storage location and rotation procedures |
| Backup/restore | RPO/RTO and restore drill evidence |
| Handover template | Incident owner, impact, evidence, risks, next actions |
| Contacts/escalation | Owning teams and escalation paths |

Test runbooks periodically. Documentation referencing stale endpoints, retired model aliases, or deleted dashboards slows down triage.

## 25. Hands-On Exercises

1. **Severity:** generation p99 exceeds SLO by 3×, affecting only one region. Classify severity and list facts to verify.
2. **Triage:** API latency climbs, generation spans look normal, while vector query spans climb. Outline the next 5 investigation steps.
3. **Evidence:** list metadata to capture before rollback without copying sensitive prompts/contexts.
4. **Provider outage:** the judge model returns 429 while generation stays healthy. Design containment and backlog handling.
5. **Retrieval regression:** empty results rise after an index rollout. Pick a rollback target and required canaries.
6. **Tool side effects:** a tool call times out and it is unclear whether the action ran. Why avoid blind retries?
7. **Telemetry outage:** Collector health is green while exporter send failures climb. What should dashboards and runbooks reveal?
8. **Result store:** judge response arrived, yet DB commit failed. How do you recover without re-calling the judge if a checkpoint exists?
9. **Job recovery:** a worker restart leaves expired leases. Design reconciliation and fencing.
10. **Rollback:** rubric v5 causes false passes. How do you handle completed jobs vs. queued jobs?
11. **Communication:** write an incident update distinguishing verified facts from active hypotheses.
12. **Handover:** hand over a SEV-2 incident with queue backlog and unconfirmed result integrity. Which fields are mandatory?
13. **Postmortem:** an alert fired 20 minutes late. Define measurable action items.
14. **Readiness:** design a service readiness pack for a Spring AI app with RAG and two evaluators.
15. **Recovery verification:** select the evidence required before closing an incident.

## References

- [Google SRE Book – Managing Incidents](https://sre.google/sre-book/managing-incidents/): incident command roles, coordination, communication, and incident control.
- [Google SRE Workbook – Incident Response](https://sre.google/workbook/incident-response/): response workflows and incident management practices.
- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics, traces, and model observations.
- [Spring AI 2.1.0 – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring Boot – Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html): health, metrics, and operational endpoints.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, memory limiters, and exporter failures.
- [PostgreSQL – Transaction Management](https://www.postgresql.org/docs/current/tutorial-transactions.html): transactions, commits, and rollbacks.
- [Prometheus – Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert configuration and `for` clause durations.

> **Implementation Note:** Severities, roles, states, metrics, incident IDs, and handover YAML in this lesson are templates for organizations to adapt. Property names, model profiles, queues, and evaluation states may be application conventions rather than Spring AI defaults. Bind runbooks to your organization's live dashboards, alerts, and access controls, and rehearse in staging. This article is an operational readiness guide and does not represent incident-drill or disaster-recovery test results on a live system.
