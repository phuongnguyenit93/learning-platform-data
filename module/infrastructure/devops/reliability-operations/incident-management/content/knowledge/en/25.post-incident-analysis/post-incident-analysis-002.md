# Preparing an Incident Dossier and Gathering Participant Perspectives

**Preparing an incident dossier** is the process of collecting, preserving, organizing, and evaluating evidence from relevant sources. **Gathering participant perspectives** is the process of understanding what people observed, understood, decided, and did in real-world context. The two parts complement each other: evidence helps verify what happened; human perspectives help explain why a choice seemed reasonable at the time, what was difficult, and what signals were missing.

The lesson **"Preparing an Incident Dossier and Gathering Participant Perspectives"** belongs to the **Post-Incident Analysis** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. This lesson guides you through scoping the dossier, preserving logs/metrics/traces/audits, reconstructing timelines and impact, conducting role-based interviews, handling discrepancies between recollections and telemetry, managing sensitive data, preparing review sessions, and turning evidence into a verifiable report.

> **Principle:** Collect enough evidence to answer key questions, preserve provenance, and restrict access; listen to participants to understand context rather than using accounts to assign blame. Clearly distinguish facts, recollections, inferences, and unknowns.

The examples, timestamps, and roles in this lesson are illustrative. Actual storage, retention, access permissions, and evidence handling must follow organizational policies, especially for security incidents, PII, payment data, and legal obligations.

## 1. Learning Outcomes

After completing this lesson, you can:
- Define the goals, scope, and components of an incident evidence dossier.
- Inventory data sources to collect based on investigative questions.
- Properly preserve logs, metrics, traces, audits, deployment records, chats, and customer evidence.
- Record provenance, timestamps, time zones, queries, scope, freshness, and confidence.
- Reconstruct timelines from multiple sources while preserving uncertainty intervals.
- Quantify customer, business, and data impact with clear denominators and limitations.
- Map participants and gather perspectives by role.
- Prepare open-ended, non-leading, blameless interview questions.
- Distinguish what participants remember, what they infer, and what evidence confirms.
- Handle disagreements, incomplete memories, and conflicting information.
- Facilitate effective review sessions, protect sensitive data, and maintain psychological safety.
- Create a traceable, updatable dossier that supports post-incident action items.

## 2. What Is an Incident Dossier?

An incident dossier is an organized collection of records and evidence links needed to understand an incident. It is not a dump of all logs or entire chat transcripts. A good dossier has structure, provenance, scope, timeframes, and a clear purpose for each item.

### 2.1. Information Layers

| Layer | Content | Questions Supported |
|---|---|---|
| **Incident context** | ID, service, severity, scope, owner, status | Which event is being reviewed? |
| **Impact evidence** | SLIs, traffic, users/tenants, transactions, support | Who or what was affected? |
| **Event evidence** | Logs, metrics, traces, alerts, audits | What did the system do and when? |
| **Change evidence** | Commits, artifacts, configs, deploys, flags, routing | What changed in the incident window? |
| **Decision evidence** | Decision log, approvals, bridge notes | What did the team know and decide then? |
| **Human perspectives** | Interviews with responders, support, owners, vendors | What context and constraints shaped decisions? |
| **Recovery evidence** | Rollback, failover, reconciliation, validation | What confirms service/data recovery? |
| **Residual work** | Pending transactions, customer cases, follow-ups | What remains open and who owns it? |

### 2.2. A Dossier Must Answer Questions, Not Hoard Data

Before downloading massive log volumes, ask:
- Which question needs answering?
- Which source can verify it?
- What time range and scope are required?
- Who is authorized to access it?
- Might the data expire or rotate out?
- Is a snapshot/export needed before loss?
- How will the result be linked in the report?

Without a clear purpose, excess data increases costs, privacy risks, and difficulty finding critical evidence.

## 3. Dossier Goals and Scope

### 3.1. Start with Incident Scope

Record:
- Incident ID and title.
- Service, environment, region, tenant/cohort.
- Severity and severity changes.
- Estimated impact window.
- Detection, mitigation, restoration, and resolution timestamps.
- Incident Commander, technical lead, scribe, and workstreams.
- Related changes, deployments, dependencies, and external providers.
- Residual work at the time the dossier is compiled.

### 3.2. Choose a Justified Time Window

Do not only capture from alert fired to incident closed. You may need:
- Baseline before changes or before symptoms.
- Last known good.
- Propagation, cache, or retry windows.
- Batch or queue cycles.
- Customer reports appearing before alerts.
- Data reconciliation window after service restoration.

Expand the window based on failure mode and retention. Document why the range was chosen.

### 3.3. Scope Must Follow User Journeys and Dependencies

A checkout incident may involve identity, payment providers, databases, queues, routing, and clients. The dossier must reflect components related to the impact. However, do not pull unrelated systems into scope without a relevant question or evidence.

### 3.4. Explicitly Record What Is Out of Scope

For example:
- Security investigation is in a restricted repository.
- Provider has not yet supplied audit details.
- Tenant-level customer impact is not yet quantified.
- Some logs expired past retention before snapshotting.

State limitations so readers do not mistakenly assume the dossier covers everything.

## 4. Building an Evidence Collection Plan

An evidence collection plan prevents ad-hoc gathering and ensures critical sources are not missed.

### 4.1. Question – Source – Owner Matrix

| Question | Potential Sources | Collection Owner |
|---|---|---|
| When did impact start? | Business SLI, synthetics, access logs, support tickets | SRE/Support |
| Which deploy was running? | CI/CD, registry, orchestrator, audit | Release/Platform |
| Which config was effective? | Config service, runtime inventory, process telemetry | Platform/Service |
| Did a dependency degrade? | Provider status, traces, network metrics | Dependency owner |
| Which transactions are unknown? | Ledger, provider reconciliation, queue/event store | Data/Domain |
| Did alerts work? | Alert history, paging, silence/route config | Observability |
| What did the team decide? | Incident timeline, bridge notes, decision log | IC/Scribe |
| What did customers report? | Support/CRM/customer communications | Support/Business |
| Was mitigation effective? | Change ledger and post-action metrics | Technical Lead |
| What risks remain? | Residual register, security/data follow-ups | Service/Security/Data |

### 4.2. Prioritize Authoritative Sources

For example:
- Deployment audit is strong for when the pipeline recorded a deploy.
- Runtime inventory helps verify the actual running artifact.
- Git commits show desired source state, not proof of effective state.
- Ledger/provider records may be more authoritative than HTTP logs for payment outcomes.
- Paging history shows alerts sent/acknowledged, not necessarily that the on-call understood the symptom.

No single source is the truth for every question.

### 4.3. Collect in Order of Priority

1. Ephemeral evidence: short-retention logs, trace samples, in-memory state, chat/bridge notes subject to retention.
2. Traceable audit and change records.
3. Metrics, SLIs, dashboard snapshots, and query definitions.
4. Data/customer impact and reconciliation.
5. Interviews and recollections.
6. External/provider evidence.
7. Background documentation needed to explain the system.

Exact ordering depends on retention and security requirements. Never delay response to collect evidence.

## 5. Preserving Evidence and Provenance

A record is only useful when you know where it came from, when it was taken, how it was transformed, and how reliable it is.

### 5.1. Minimum Metadata

Each evidence item should record:
- Evidence ID.
- Short name/description.
- Source system or provider.
- Collection owner.
- Event time and collection time.
- Time zone / clock source.
- Query / filter / scope.
- Environment / service / region / cohort.
- Freshness / retention.
- Original location or secure reference.
- Transformations / redactions applied.
- Confidence / known limitations.

### 5.2. Event Time and Collection Time

These two timestamps differ:
- **Event time:** when the event occurred according to the source clock.
- **Collection time:** when the evidence was retrieved or exported.

A log may arrive late due to ingestion lag. A person may recount an event from 10:00 while being interviewed two days later. Record these timestamps separately to avoid confusing order.

### 5.3. Clock Skew and Time Zones

- Clearly note time zones; prefer UTC in consolidated timelines.
- Keep original timestamps when exporting.
- Record clock source and known accuracy.
- Consider clock skew across hosts, providers, browsers, and clients.
- Do not overwrite original timestamps; if normalizing, preserve the raw value and conversion method.

### 5.4. Do Not Alter Original Evidence

- Keep originals in controlled storage.
- Create separate redacted/normalized copies for analysis.
- Record queries and transforms.
- Never alter audit records.
- If adding annotations, store them separately and link to the original.
- Use hashes/checksums if evidence integrity processes require them.
- Control read/download/export permissions.

### 5.5. Chain of Custody When Needed

For security, legal, or forensic investigations, strict chain of custody may be required:
- Who collected it?
- From which device/system was it collected?
- When and with what tool?
- Who accessed or transferred it?
- Where is the original stored?
- Hashes/checksums and audit trail?
- Were any redactions or transforms performed?

## 6. Technical Evidence Source Inventory

### 6.1. Logs

May collect:
- Application/service logs.
- Access/error logs.
- Database audit/slow query logs.
- Worker/queue/consumer logs.
- Load balancer/API gateway logs.
- Authentication/authorization logs.
- Provider/client SDK logs.
- Deployment/controller logs.

Record sampling, retention, redaction, clock source, and queries. Sampled logs do not represent all traffic.

### 6.2. Metrics and SLIs

- Request/transaction volume.
- Good events, failed events, and eligible events.
- Error rates by error type.
- Latency p50/p95/p99.
- Saturation, CPU/memory/connection pools.
- Queue age, backlog, retries, DLQ.
- Provider latency/errors.
- Data invariant, duplicate, and missing counts.
- SLIs by region, tenant, client version, and release.

Record metric definitions, denominators, labels, aggregation windows, and missing data.

### 6.3. Traces and Dependency Maps

- Trace ID / span ID.
- Parent/child dependencies.
- Timing and retries.
- Provider responses.
- Sampling rates and dropped spans.
- Correlation IDs linkable to masked transaction IDs.

Trace sampling can miss rare failing requests. Do not conclude an error did not happen solely because no trace was found.

### 6.4. Deployment and Configuration

- Commit/build/artifact digests.
- Pipeline stages and approvals.
- Deployment start/finish/partial apply.
- Runtime versions by instance.
- Config revisions and effective values.
- Feature flag targeting and effective exposure.
- Routing/DNS/WAF/IAM changes.
- GitOps/IaC controller status and drift.

### 6.5. Data and Messaging

- Transaction states and ledgers.
- Database audits/checkpoints.
- Queue offsets, message IDs, DLQs.
- Retry/replay history.
- Masked idempotency keys.
- Replication lag/failover.
- Schema versions and migration status.
- Reconciliation results and business invariants.

Do not copy raw payment details or PII into general dossiers. Use aggregates, masked identifiers, and secure references.

### 6.6. Alerting and Communication

- Alert rules/versions, thresholds, silences.
- Fired/acknowledged/resolved events.
- Paging delivery and escalation.
- Incident bridge/chat timestamps.
- Status page/customer updates.
- Internal stakeholder updates.
- Vendor/provider ticket references.

Chat is not a perfect audit source; users can edit/delete messages, and clocks or thread context may vary. Record links and metadata rather than merely pasting excerpts.

## 7. Gathering Customer and Business Impact

Impact evidence must show what happened to users and business operations, not just server health.

### 7.1. Quantify Properly

Record:
- Eligible requests/transactions.
- Good events.
- Failed/abandoned events.
- Unknown/pending outcomes.
- Affected users/tenants/cohorts.
- Regions/client versions.
- Duration and uncertainty ranges.
- Support tickets/customer reports.
- Refunds/compensation or remediation.

For example, 10,000 errors is insufficient without knowing total requests, whether duplicates occurred, and whether one user can generate multiple requests.

### 7.2. Distinguish Symptoms from Business Outcomes

HTTP 200 does not guarantee a payment was only charged once. HTTP 500 does not prove a transaction failed to commit. Cross-check business sources of truth, transaction states, and external side effects.

### 7.3. Record Impact by Cohort

A healthy global SLI can mask an entire tenant or region failing. Use appropriate segmentation while avoiding putting customer identities in general reports.

### 7.4. Record Residual Impact

A service may be restored for new transactions while still having:
- Pending/UNKNOWN transactions.
- Duplicate/missing records.
- Queue backlogs.
- Customer support cases.
- Security follow-ups.
- Data repair or reconciliation.

Each residual item needs an owner, status, source of truth, and checkpoint.

## 8. Mapping Participants and Perspectives to Gather

Not everyone sees the same incident. Build a stakeholder map to know whom to ask about what.

| Group/Role | Key Perspective |
|---|---|
| Incident Commander | Severity, decision points, coordination, escalation |
| Scribe | Timeline, decision/change log, captured information |
| Primary on-call | Alerts, symptoms, initial tools and choices |
| Technical responders | Logs/traces, hypotheses, mitigations, side effects |
| Service owner | Architecture, dependencies, SLOs, and residual risks |
| Platform/release | Deploys, config, pipelines, runtime state |
| SRE/Observability | Alert quality, SLIs, telemetry, and detection |
| Data/domain owner | Transactions, ledgers, migrations, queues, invariants |
| Security/privacy | Access, exposure, evidence restrictions |
| Support/customer success | User reports, affected cohorts, communication |
| Business/product | Business processes, priorities, and customer impact |
| Vendor/provider | External service events, status, and evidence |

### 8.1. Invite by Knowledge Gap

If the question is when config actually became effective, you need the platform/config owner. If the question is whether transactions committed, you need the data/domain owner. Do not invite everyone to every interview.

### 8.2. Include Direct Operators and Those Experiencing Impact

Managers may know which decisions were approved; direct operators know what the UI displayed. Support may know customer experiences that differ from SLIs. Gather all perspectives rather than listening only to senior titles.

### 8.3. Identify Who Should Not Join General Sessions

For security investigations, HR matters, or restricted information, separate interviews, small groups, and special permissions may be needed. Do not force unauthorized content into a general postmortem session.

## 9. Classifying Information from Participants

When taking interview notes, classify statements:

| Type | Meaning | Example |
|---|---|---|
| **Observation** | What the person directly saw/heard | Dashboard showed retry count rising |
| **Action** | What the person did | I paused promotion at 09:18 |
| **Expectation** | What they predicted would happen | I expected traffic to stop hitting canary |
| **Interpretation** | How they understood the event | I thought the provider was failing |
| **Recollection** | What they recalled afterward | I recall the alert arriving before the support call |
| **Inference** | Conclusion deduced from multiple facts | Config might not have propagated yet |
| **Unknown** | What is unknown or forgotten | I don't know if the transaction committed |

Do not record an inference as a fact. If a participant says a provider outage caused the incident, ask what evidence they had then and mark it as an interpretation until verified.

## 10. Preparing and Conducting Interviews

### 10.1. Choose the Format

- **1:1 interview:** useful for understanding personal context or sensitive topics.
- **Small-group walkthrough:** suitable for reconstructing a multi-person workstream.
- **Timeline workshop:** everyone cross-checks milestones and evidence together.
- **Written reflection:** helps participants across time zones prepare in advance.
- **Domain review:** clarifies data, security, provider, or platform-specific details.

Formats can be combined. Avoid letting senior leaders shape the narrative before direct operators share theirs.

### 10.2. Send Interview Invitations

State:
- Learning purpose.
- Incident and relevant time window.
- Why their perspective is needed.
- Duration and format.
- How notes/recordings will be used.
- Access permissions and sharing limits.
- Contact person if sensitive topics arise.
- No need to prepare "perfect" answers.

### 10.3. Start with Open-Ended Questions

- Can you walk through the part of the event you were directly involved in?
- What was the first signal you noticed?
- Which tools or information were you looking at?
- What state did you believe the system was in at that time?
- Which options did you consider?
- What led you to choose that action?
- What did you expect to happen?
- What result did you observe?
- What was hardest or missing?
- Is there anything we haven't asked that we should understand?

### 10.4. Avoid Leading Questions

Instead of asking "You knew rollback would cause data loss, right?", ask:
- How did you understand the schema/data state at that time?
- What information did you have about rollback compatibility?
- Which options were available?
- What led rollback to be considered or ruled out?

Instead of asking "Why didn't you call Security?", ask:
- When did you notice the issue might involve security?
- Which escalation channels were known and accessible to you?
- What hindered or prompted reaching out?

### 10.5. Ask Anchored in Time

Ask "what did you know then?" before sharing post-incident discoveries. This reduces hindsight bias and helps understand decisions in real context.

## 11. Role-Based Interviews

### 11.1. Incident Commander

- When did you realize this was an incident?
- What signals was severity based on?
- Who was assigned as technical lead, scribe, and workstream owners?
- What were the most critical decisions?
- Were there points where information conflicted across groups?
- What did you know about impact and residual risk at each checkpoint?
- Were any decisions delayed due to lacking authority or evidence?
- How was handoff/closure confirmed?

### 11.2. On-Call and Technical Responders

- Where did the first alert appear and what did it show?
- Which dashboards/logs/traces were opened first?
- What was your initial hypothesis and why?
- Which actions were taken, and in what order?
- Did any command or change apply partially?
- After each action, which signal did you check?
- What changed your hypothesis?
- Which tools/runbooks helped or caused friction?

### 11.3. Platform and Release Owner

- Which artifacts/configs were deployed and in what scope?
- Did desired, observed, and effective states differ?
- Did the pipeline have queued or partial jobs?
- What do approvals and the change ledger show?
- What risks did rollback or GitOps reconciliation carry?
- Were there manual overrides, feature flags, or routing changes?
- How was it verified that all instances received the desired state?

### 11.4. SRE and Observability

- Which alerts fired and which did not?
- Did metrics have appropriate sampling, denominators, and labels?
- Did dashboards have stale or missing telemetry?
- Did synthetic checks cover real journeys?
- How was detection delay estimated?
- Were any silences or thresholds changed during the incident?
- What helped distinguish technical symptoms from business impact?

### 11.5. Data/Domain Owner

- Which transactions committed, were pending, or were UNKNOWN?
- What is the source of truth for each state?
- Could queues, replays, or retries create duplicate side effects?
- Were there migrations, checkpoints, or partial writes?
- Which business invariants were violated?
- How was data repair verified?
- Who owns remaining residual records?

### 11.6. Support and Business Liaison

- What symptoms did customers report and when?
- Were certain user/tenant cohorts affected differently?
- Were internal and customer notices clear?
- Which questions could support not answer?
- Did workaround guidance cause side effects?
- Which cases still require follow-up?

### 11.7. Security and Privacy

- What first signaled that the incident might be security-related?
- Were access permissions and audits sufficient?
- Were there exceptions or break-glass access?
- Which evidence is restricted from sharing?
- Are there notification or retention obligations?
- Which controls need restoration or verification?

## 12. Recording Interviews and Verifying Accounts

### 12.1. Interview Note Template

| Field | Content |
|---|---|
| Interview ID | Reference ID |
| Person/Role | Participant and their incident role |
| Interviewer | Facilitator / note-taker |
| Time | Date, time, time zone |
| Scope | Workstream and time window |
| Observation | What the person directly saw |
| Action | What the person did |
| Expectation | What they anticipated |
| Interpretation | How they understood it then |
| Evidence links | Verifiable sources |
| Unknowns | What is forgotten/unknown |
| Follow-up | Questions, owner, and verification due date |
| Sharing level | Access rights / usage limits |

### 12.2. Record Accounts in Neutral Language

Example notes:
- Responder reported the dashboard showed retry count rising when they received the alert.
- Responder recalls pausing promotion after consulting the Release Owner; timestamp to be cross-checked with pipeline audit.
- Participant speculated provider latency was a contributing factor; no evidence yet confirms causation.

Avoid writing "the responder misunderstood" if evidence only shows they held a different hypothesis.

### 12.3. Do Not Record by Default

If recording is desired:
- State the purpose and obtain consent per policy.
- Define who has access.
- Record retention period and deletion method.
- Do not record restricted content without authorization.
- Allow participants to request notes instead of recording where policy permits.

### 12.4. Verifying Notes

Summaries can be sent to participants to check factual accuracy of their contributions. The purpose is to correct errors in facts/recollections, not grant veto power over conclusions backed by other evidence. Record disagreements rather than quietly editing them out.

## 13. Handling Conflicting Information and Disagreements

### 13.1. Sources Can Differ Without Anyone Intentionally Lying

- Dashboards aggregate by event time; logs by ingestion time.
- On-call remembers when they saw the alert; paging logs when it was sent.
- Git records desired state; runtime inventory records observed state.
- Customer reports describe symptoms; ledgers record transaction outcomes.
- Two responders were looking at different regions or cohorts.

Before concluding, check the scope, clock, aggregation, and semantics of each source.

### 13.2. Disagreement Reconciliation Table

| Question | Source A | Source B | How to Verify |
|---|---|---|---|
| When did the alert happen? | On-call recalls 09:05 | Paging audit 09:07 | Distinguish fired, delivered, and acknowledged |
| Did config change? | New Git commit | Runtime still on old revision | Check controller and effective value |
| Did transaction succeed? | HTTP 200 | Ledger UNKNOWN | Verify provider/ledger source of truth |
| Did traffic shift? | Bridge note says complete | Router audit shows 70% | Inspect routes by region/instance |

### 13.3. Record Disagreements Structurally

Record:
- The question in dispute.
- Each source and its scope.
- Reliability/limitations.
- Additional evidence needed.
- Person responsible for verifying.
- Update timestamp.

### 13.4. Do Not Force Consensus

If unresolved:
- Record both hypotheses.
- State conditions that could distinguish them.
- Assess impact on conclusions/actions.
- Assign an owner for further investigation.
- Update the report when new evidence arrives.

The facilitator does not need to pick one account simply because the speaker holds a higher title.

## 14. Mitigating Bias When Gathering Perspectives

### 14.1. Hindsight Bias

Once outcomes are known, an earlier decision can look obviously wrong. Ask what participants knew at that moment, and do not inject later discoveries into initial questions.

### 14.2. Availability Bias

Salient events or vocal individuals easily dominate. Use timelines, audits, and role-based interviews for balance.

### 14.3. Authority Bias

Senior titles can deter others from pushing back. Facilitators should invite direct responders to share first, document disagreements, and ask for evidence.

### 14.4. Confirmation Bias

Once an initial hypothesis forms, groups tend to seek only supporting data. For every hypothesis, ask:
- What evidence supports it?
- What evidence refutes it?
- What would prove this hypothesis wrong?
- Is there an alternative explanation?

### 14.5. Memory Reconstruction

Memories shift when participants read chat logs, hear others' stories, or view dashboards post-incident. Note whether an account was given before or after viewing shared evidence.

## 15. Security, Privacy, and Dossier Access

- Never put secrets, passwords, tokens, session cookies, or private keys in reports.
- Do not copy PII/payment details if aggregates or masked identifiers suffice.
- Use access-controlled secure links instead of attaching raw exports.
- Separate security-restricted evidence from the general dossier.
- Record who is allowed to access, download, or redact.
- Retain per retention/legal hold policy.
- Do not share recordings/interview notes beyond the stated purpose.
- If exposed secrets are found in evidence, follow security procedures and evaluate rotation/revocation.
- Never unilaterally delete evidence needing preservation; coordinate with owners/security/legal per policy.

### 15.1. Document Tiering

| Tier | Content | Access Permissions |
|---|---|---|
| **General learning** | Redacted summary, lessons, actions | Relevant engineering groups |
| **Incident working dossier** | Timeline, queries, technical evidence links | Responders, service owners, facilitator |
| **Restricted evidence** | Security logs, PII, payment details, forensic material | Authorized personnel |
| **External summary** | Customer-facing impact and remediation | Per approval/comms policy |

## 16. Cross-Checking and Triangulating Evidence

Triangulation means verifying an event across multiple independent sources or sources with different semantics. The goal is to increase confidence and uncover source limitations.

### 16.1. Reconciliation Workflow

1. Write a specific question, e.g., across how many instances was the config effective at 09:20?
2. Identify authoritative sources for desired, observed, and effective states.
3. Normalize time zones and windows without modifying original timestamps.
4. Align scope: service, region, tenant, version, and instance.
5. Check sampling, ingestion lag, missing labels, and retention.
6. Record results, confidence levels, and remaining unknowns.
7. Assign owners to verification gaps.

### 16.2. Triangulation Examples

| Question | Source 1 | Source 2 | Source 3 | Interim Conclusion |
|---|---|---|---|---|
| When did release start? | CI/CD audit | Orchestrator event | Runtime version inventory | Record start, rollout, and effective times separately |
| When did alert reach on-call? | Alert event | Paging delivery | Responder recollection | Distinguish fired, delivered, acknowledged, and noticed |
| Did traffic shift? | Router config | Load balancer metrics | Region SLI | Verify effective exposure per region |
| Did payment commit? | API response | Ledger | Provider reconciliation | Ledger/provider authoritative per semantics |

### 16.3. Assessing Confidence

Simple labels can be used:
- **High:** authoritative source, clear scope, reliable timestamps, independently verified.
- **Medium:** suitable source, but with sampling, lag, or scope limits.
- **Low:** recalled account, unsegmented aggregate dashboard, or incomplete data.
- **Unknown:** insufficient evidence to draw a conclusion.

Do not turn confidence into an artificially precise percentage. State why the rating was assigned.

## 17. Reconstructing the Timeline from the Dossier

### 17.1. Milestones to Include

- Last known good.
- First observed symptom.
- Estimated impact start.
- Alert fired, delivered, and acknowledged.
- Human recognition.
- Incident declared and severity assigned.
- Incident Commander / technical lead assigned.
- Hypotheses and decision points.
- Change requested, approved, applied, and effective.
- Mitigation verified.
- Impact reduced.
- Service restored by scope.
- Data reconciliation / residual work.
- Communication and customer updates.
- Incident downgraded / closed.

### 17.2. Sample Timeline

| Time UTC | Event | Source | Confidence |
|---|---|---|---|
| 08:57 | Config revision 47 applied | Deployment audit | High |
| 09:02 | Provider latency began rising | Metrics | Medium |
| 09:04 | Checkout success dropped in region A | Business SLI | High |
| 09:06 | Alert sent | Alert history | High |
| 09:09 | On-call acknowledged | Paging system | High |
| 09:13 | SEV2 incident declared | Incident record | High |
| 09:18 | Retry policy reverted | Change ledger | High |
| 09:22 | Runtime picked up old revision in 90% of Pods | Runtime inventory | Medium |
| 09:31 | SLI began recovering | Dashboard | High |
| 09:44 | New transactions stable, 74 still pending | Domain reconciliation | High |

Milestones are illustrative only.

### 17.3. Do Not Merge Semantically Different Milestones

Deploy start does not mean all instances received the new version. Alert fired does not mean the on-call saw it. Rollback requested does not mean runtime reverted. Service restored does not mean all transactions are reconciled.

### 17.4. Preserve Uncertainty Intervals

If you only know impact started between 09:00 and 09:05, record that range and the inferring source. Do not pick a single exact timestamp just to make the timeline look neater.

## 18. Evidence Quality and Limitations

### 18.1. Questions to Ask About Each Source

- Does the source actually measure what we are asking?
- Is the timestamp event time or ingestion time?
- Is there sampling, aggregation, or dropped events?
- Are denominators and labels sufficient?
- Are there gaps from retention or rotation?
- Can the query be rerun?
- Was the data transformed/redacted?
- Who controls the source and access rights?

### 18.2. Dashboards Are Not Always Raw Evidence

Dashboards typically aggregate and can change queries, time zones, or retention. Save queries/definitions and link to raw metrics/logs where available. Note that screenshots only reflect state at capture time.

### 18.3. Missing Data Does Not Mean No Event Occurred

A trace missing spans may be due to sampling. An alert having no event may be due to a broken route. Zero support tickets does not prove users were unaffected. Record missing telemetry as a limitation or control gap.

### 18.4. New Evidence Can Change Conclusions

When a new provider report or reconciliation arrives:
- Record source and receipt date.
- Assess which conclusions it changes.
- Keep previous versions for traceability.
- Update causal models/action items if needed.
- Notify the report owner.

## 19. Facilitating a Timeline Workshop

A timeline workshop fits when multiple groups participated and events involved interactions across deployments, data, dependencies, and response.

### 19.1. Before the Workshop

- Facilitator sends the draft timeline and evidence links.
- Participants verify parts within their scope.
- Flag unclear points, conflicting milestones, and hypotheses.
- Do not send a predetermined causal conclusion.
- Identify restricted security/data parts to handle separately.

### 19.2. During the Workshop

1. Start with the impact window and last known good.
2. Place events by event time, noting time zone and confidence.
3. Separate system events, human observations, decisions, and actions.
4. Cross-check each milestone with sources.
5. Record disagreements instead of deleting an account.
6. Attach unresolved questions to owners.
7. Lock in time ranges/impacts that are sufficiently reliable.

### 19.3. After the Workshop

- Scribe updates the timeline and evidence index.
- Facilitator sends relevant notes for fact-checking.
- Owners verify unknowns.
- Report owner updates causal analysis and residual work.
- Do not alter audit sources or delete differing accounts.

## 20. Organizing the Dossier for Usability

A simple dossier structure:

~~~text
INC-2026-042/
  README.md                 # scope, owner, access, index
  incident-record.md        # metadata and state changes
  impact/
    sli-summary.md
    customer-impact.md
    data-reconciliation.md
  timeline/
    timeline.csv
    decision-log.md
    change-ledger.md
  evidence-index.yml
  technical/
    deployment-links.md
    observability-links.md
    dependency-status.md
  interviews/
    interview-index.md
    restricted/             # access-controlled, if permitted
  analysis/
    hypotheses.md
    open-questions.md
  residuals/
    follow-up-register.md
  report/
    postmortem.md
~~~

This is an example layout. Use your organization's standard repository and structure if established; do not duplicate sensitive data solely to match a folder tree.

### 20.1. What README/Index Should State

- Incident ID, service, and impact window.
- Facilitator, report owner, and evidence custodian.
- Scope and limitations.
- Links to timeline, report, and evidence index.
- Access classification and retention.
- Last updated and change history.
- Residual items and owners.

### 20.2. Name Evidence for Easy Discovery

Use stable IDs and meaningful names, e.g., EV-014-provider-latency-query. Avoid generic names like final2, screenshot-new, or latest-export. Never put PII or secrets into filenames.

## 21. Sample Evidence Index

~~~yaml
evidence_index:
  incident_id: INC-EXAMPLE-2026
  owner: incident-scribe
  timezone: UTC
  items:
    - id: EV-001
      title: checkout-business-sli
      source: observability
      event_window: 2026-12-01T08:45:00Z/2026-12-01T10:00:00Z
      collected_at: 2026-12-01T11:15:00Z
      scope: checkout/region-a
      query_reference: secure-link-to-query
      confidence: high
      limitations: none-known
      access: internal
    - id: EV-002
      title: runtime-version-inventory
      source: orchestrator-audit
      event_window: 2026-12-01T08:45:00Z/2026-12-01T10:00:00Z
      collected_at: 2026-12-01T11:20:00Z
      scope: checkout/region-a
      query_reference: secure-link-to-inventory
      confidence: medium
      limitations: some-short-lived-instances-had-expired
      access: restricted-internal
~~~

This illustrative schema should be adapted to real data repositories. Store only secure references; never embed raw logs, tokens, or customer payloads in YAML indexes.

## 22. Managing Open Questions and Follow-Up Evidence

Not every question can be resolved during the review. Use an open-question register:

| ID | Question | Evidence Needed | Owner | Due/Checkpoint | Status |
|---|---|---|---|---|---|
| Q-01 | When was config effective fleet-wide? | Runtime inventory and config audit | Platform Owner | 2 days | Open |
| Q-02 | Did provider commit UNKNOWN transactions? | Provider reconciliation | Data Owner | 1 day | In progress |
| Q-03 | Did the alert route have delays? | Paging delivery history | Observability Owner | 3 days | Open |

### 22.1. When to Close a Question?

- Evidence sufficiently answers within scope.
- Conclusion and confidence are recorded.
- Report/action items are updated.
- If unanswerable, record as unknown with rationale and risk.
- An owner accepts residual uncertainty if needed.

Do not leave open questions lingering indefinitely without an owner or disposition.

## 23. From Evidence Dossier to Postmortem Report

The dossier is the evidence source; the report is a curated synthesis explaining the incident and lessons.

### 23.1. Translation Rules

- Include in the report only the evidence needed for conclusions.
- Tie key claims to source references.
- Separate facts, recollections, hypotheses, and inferences.
- Document confidence and unknowns.
- Keep customer/security restricted details in secure references.
- Do not copy every interview note into the report.
- Note clearly when new evidence alters conclusions.

### 23.2. Claim – Evidence Matrix

| Claim in Report | Supporting Evidence | Limitations | Confidence |
|---|---|---|---|
| Checkout success dropped in region A | EV-001 business SLI | Tenant label missing in one cohort | Medium |
| Config revision 47 applied | EV-004 deployment audit | Apply does not prove all processes loaded it | High for apply event |
| 74 transactions still UNKNOWN | EV-008 ledger reconciliation | Provider response pending | High for ledger state |

Do not use this example table as a substitute for actual incident citations/links.

### 23.3. Accounts Support Context, Not Replace Audits

Interviews can explain why a responder chose an action, but timestamps and effective states should be verified with appropriate sources. Conversely, audits do not fully explain why an option seemed reasonable amid missing information. Combine both to build the full picture.

## 24. Pre-Postmortem Readiness Checklist

- [ ] Incident ID, service, severity, and scope are clear.
- [ ] Impact window and last known good have sources.
- [ ] Ephemeral evidence has been preserved.
- [ ] Logs/metrics/traces/audits have queries, scope, and time zones.
- [ ] Deployment/config/runtime state is linked.
- [ ] Customer/business/data impact has denominators and residuals.
- [ ] Decision log, change ledger, and communication history are available.
- [ ] Evidence index records provenance, owner, and access level.
- [ ] Participants are mapped by workstream/knowledge gap.
- [ ] Interview questions are non-leading and blameless.
- [ ] Restricted evidence is separated and access-controlled.
- [ ] Unknowns, conflicts, and limitations are documented.
- [ ] Facilitator, scribe, and report owner are assigned.
- [ ] Agenda and blameless principles were sent in advance.
- [ ] Open questions have owners and checkpoints.

## 25. Sample Interview Guide

~~~text
POST-INCIDENT INTERVIEW GUIDE

Incident ID:
Interview ID:
Participant / role:
Interviewer:
Date / timezone:
Workstream and time window:

OPENING
- Explain learning purpose and scope.
- Explain confidentiality, recording and note access.
- Remind participant that unknowns are acceptable.

OBSERVATIONS
1. What did you directly observe?
2. What signal or information did you see first?
3. Which tool, dashboard, command or communication channel did you use?

DECISIONS AND ACTIONS
4. What did you believe was happening at that time?
5. What options did you consider?
6. What made the chosen action reasonable then?
7. What did you expect to happen?
8. What happened after the action?

CONTEXT AND GAPS
9. What information or authority was missing?
10. What was difficult or confusing?
11. What helped you respond?
12. What should we verify in another source?

CLOSING
- Capture unknowns and follow-up owners.
- Confirm factual notes and sharing limits.
- Thank the participant and explain next steps.
~~~

This template is a guide, not a rigid script. Adapt to roles, durations, and sensitive topics.

## 26. Runbook: Preparing the Dossier and Gathering Perspectives

~~~text
RUNBOOK — Prepare incident dossier and gather participant perspectives

PURPOSE
  Build a traceable evidence base and understand decisions in context.

TRIGGER
  A full/lightweight post-incident review has been selected.

1. CONFIRM SCOPE
   - Record incident ID, service, severity, impact window and owners.
   - Define questions the dossier must answer.
   - Identify security/data restrictions and retention constraints.

2. PRESERVE TIME-SENSITIVE EVIDENCE
   - Capture ephemeral logs, traces, runtime state and bridge notes.
   - Preserve audit/change/deployment records.
   - Record original timestamps, timezone and collection time.

3. BUILD EVIDENCE PLAN
   - Map each question to source, scope and owner.
   - Prefer authoritative sources for each state.
   - Record query, labels, sampling, freshness and limitations.

4. MEASURE IMPACT
   - Identify eligible/good/failed/unknown events.
   - Segment by region, tenant, version and user journey.
   - Assign data/customer residuals to owners.

5. MAP PARTICIPANTS
   - Identify IC, scribe, responders, platform, data, SRE, support and security.
   - Invite by knowledge gap and workstream.
   - Plan restricted interviews separately where needed.

6. INTERVIEW
   - Explain learning purpose and confidentiality.
   - Ask open, time-anchored, non-leading questions.
   - Separate observation, action, expectation, interpretation and unknown.
   - Record evidence links and follow-up questions.

7. TRIANGULATE
   - Compare interview recollections with audit, telemetry and business records.
   - Resolve timezone, scope and semantics differences.
   - Preserve disagreements and confidence levels.

8. RECONSTRUCT TIMELINE
   - Include impact, detection, declaration, decisions, changes and recovery.
   - Separate requested/applied/effective/verified events.
   - Keep uncertain time ranges explicit.

9. ASSEMBLE DOSSIER
   - Create index, source links, access classification and update history.
   - Redact sensitive content and preserve restricted evidence separately.
   - Assign owners to open questions and residual work.

10. HAND OFF TO POSTMORTEM
    - Provide evidence-backed claims and unresolved questions.
    - Link interview notes with appropriate access.
    - Update dossier when new evidence changes the analysis.
~~~

This runbook does not replace security/legal evidence handling or specialized forensic processes.

## 27. Sample Evidence Collection Request

~~~text
EVIDENCE COLLECTION REQUEST

Incident ID:
Question to answer:
Service / environment / region / cohort:
Time window and timezone:
Required source/system:
Query/filter/scope:
Event time or collection time:
Expected output and format:
Owner collecting:
Retention/expiry risk:
Access classification:
Redaction requirements:
Secure storage/reference:
Known limitations:
Due/checkpoint:
~~~

Requests must be specific enough for collectors to know exactly what data is needed and why. Do not request full log exports when a narrow query answers the question.

## 28. Drills: Preparing the Dossier and Gathering Perspectives

### 28.1. Eight-Turn Tabletop

**Turn 1 — Multiple timestamps:** Dashboard shows event time 09:02, log ingestion at 09:07, on-call recalls alert at 09:05. Learners distinguish event, ingestion, fired, and noticed times.

**Turn 2 — Runtime differs from Git:** Git merged the rollback, but some Pods still run the new revision. Learners select sources for desired, observed, and effective states.

**Turn 3 — UNKNOWN transaction:** HTTP response 200, but ledger has no provider confirmation. Learners pick the business source of truth and reconciliation owner.

**Turn 4 — Participant disagreement:** IC recalls traffic shift finished; router audit shows 70%. Learners document the disagreement and verify scope.

**Turn 5 — Post-dashboard recollection:** Responder read the timeline before the interview. Learners note memory reconstruction and ask about information known at the time.

**Turn 6 — Restricted security evidence:** Logs contain tokens and PII. Learners separate evidence, redaction, and access permissions.

**Turn 7 — Near miss:** Canary auto-paused before customer impact. Learners identify evidence and perspectives to collect.

**Turn 8 — Causal disagreement:** Two groups propose competing hypotheses. Learners build an evidence matrix, unknowns, and follow-up owners.

### 28.2. Technical/Evidence Drill

- Provide logs, metrics, paging events, and deployment audits in different time zones.
- Intentionally introduce an ingestion lag gap and a metric missing a label.
- Provide two interview notes with differing recollections.
- Include a business record in an UNKNOWN state.
- Require learners to create an evidence index with source, scope, collection time, and confidence.
- Require timeline reconstruction preserving uncertainty ranges.
- Require redacting a sensitive field.
- Test whether another person can trace claims back to sources.

### 28.3. Passing Criteria

| Competency | Evidence |
|---|---|
| Scope | Incident window and service/cohort are clear |
| Evidence plan | Each question has a source and owner |
| Provenance | Timestamps, time zones, queries, and collection times |
| Impact | Denominators, cohorts, and residuals |
| Interview | Open, neutral, role-based questions |
| Triangulation | Separates facts/recollections/inferences |
| Uncertainty | Disagreements and unknowns have owners |
| Privacy | Evidence is permissioned/redacted |
| Timeline | Milestones have sources and confidence |
| Handoff | Dossier index and open questions are usable |

## 29. Applied Exercises with Solutions

### Exercise A — Alert Fired or Human Noticed?

Alert history records fired at 09:06, paging records delivered at 09:07, responder says they saw it at 09:10.

**Question:** Which timestamp goes in the timeline?

**Guidance:** Record all three milestones with distinct semantics: fired, delivered, and human noticed. Do not merge them into a single generic "detection time."

### Exercise B — Dashboard and Logs Differ

Dashboard indicates impact started at 09:00; raw logs show the first event at 09:04.

**Question:** Which source is right?

**Guidance:** Check aggregation windows, event/ingestion time, sampling, and metric semantics. The dashboard might show an earlier bucket boundary; record uncertainty instead of guessing one source.

### Exercise C — Git Rollback but Pods Unchanged

Rollback commit merged at 10:00; runtime inventory shows 3 Pods still on the new version at 10:06.

**Question:** When did the service roll back?

**Guidance:** Commit time is not effective time. Record merge, deploy/reconcile, instance rollout, and effective coverage separately.

### Exercise D — HTTP 200 but Payment UNKNOWN

API logs show HTTP 200; ledger lacks final state and provider reconciliation is pending.

**Question:** Can the transaction be recorded as succeeded?

**Guidance:** No. Record the HTTP response as a separate fact; the business transaction remains UNKNOWN per current sources of truth. Assign Data Owner to verify.

### Exercise E — Two Responders Remember Differently

Responder A remembers pausing canary before reverting config. Responder B recalls the reverse order.

**Question:** What to do?

**Guidance:** Cross-check pipeline audits, flag events, and the change ledger. If insufficient, record both recollections and unknown; do not force anyone to admit error.

### Exercise F — Participant Cannot Recall Command

On-call says they cannot remember the exact command run.

**Question:** Should they be asked to guess?

**Guidance:** No. Use audits, policy-compliant shell history, or automation logs. Record unknown if unverifiable.

### Exercise G — Support Report Before Alert

Support ticket at 08:55, alert fired at 09:06.

**Question:** Does this mean the system started failing at 08:55?

**Guidance:** Not necessarily. The ticket proves a customer reported symptoms then; verify impact start with SLIs/logs and record the support report as a human signal.

### Exercise H — Trace Missing Failing Request

No trace exists for a failed transaction while access logs and customer reports confirm the request.

**Question:** What can be concluded?

**Guidance:** Check sampling, trace propagation, and dropped spans. A missing trace does not prove the request did not happen.

### Exercise I — Bridge Chat Deleted

Bridge notes were deleted by retention; only incident scribe notes remain.

**Question:** Has the dossier failed?

**Guidance:** No. Document the source limitation, look for other decision/audit records, interview participants, and separate recollections from facts.

### Exercise J — Evidence Contains a Token

A raw log containing a bearer token was uploaded to the shared report folder.

**Question:** How to handle?

**Guidance:** Restrict access and follow security procedures, evaluate revocation/rotation, create a redacted copy, and keep a secure reference. Stop sharing the original.

### Exercise K — Recording Interviews

The facilitator wants to record interviews to avoid taking notes.

**Question:** What needs to be prepared?

**Guidance:** Consent, purpose, access, retention, deletion, restricted topics, and note-taking alternatives per policy.

### Exercise L — Executive Recounts Timeline

An executive says impact began after deploy, but metrics show symptoms started earlier.

**Question:** How to handle authority bias?

**Guidance:** Record this as a recollection and cross-check with metrics and audits. Job title does not alter evidence reliability.

### Exercise M — Evidence Exported Two Days Later

Metric retention remains, but the dashboard query has changed.

**Question:** What must the dossier record?

**Guidance:** Collection time, current query version, old query if available, aggregation/retention, and reconstruction limitations.

### Exercise N — Tenant Impact Unclear

Global SLI dropped 1%, but tenant labels are missing from some logs.

**Question:** How to report impact?

**Guidance:** Report the global metric and missing labels as a limitation; do not conclude no tenants were affected. Assign an owner to recover/estimate segmentation.

### Exercise O — Near Miss Without User Impact

Policy blocked a destructive command before execution.

**Question:** Are evidence and interviews needed?

**Guidance:** A lightweight review is appropriate. Collect policy decisions/audits, proposer, context, and why the control blocked it to check both effectiveness and usability.

### Exercise P — Responder Read Old Postmortem

A responder read a causal theory before the interview.

**Question:** How to mitigate confirmation bias?

**Guidance:** Note which documents they viewed, ask for direct observations first, request supporting and refuting evidence, and do not treat post-reading recollections as independent evidence.

### Exercise Q — Dossier Contains Too Many Logs

The team exported 40 GB of logs with no index or guiding questions.

**Question:** How to improve?

**Guidance:** Define questions, narrow queries, scope/time windows, owners, retention, and secure links. Preserve provenance and avoid copying excess data.

### Exercise R — Report Claim Lacks a Source

The report says rollback finished at 09:30 with no evidence link.

**Question:** What to do before publishing?

**Guidance:** Find runtime/deployment audits and verify effective scope. If unavailable, downgrade to estimate/recollection, note confidence/unknown, and assign follow-up.

## 30. Common Mistakes When Preparing a Dossier

| Mistake | Why It Is Risky | Appropriate Practice |
|---|---|---|
| Exporting all logs without questions | Increases cost, privacy risk, and clutter | Evidence plan by question and scope |
| Using only dashboard screenshots | Lacks queries, denominators, freshness, and sources | Save queries/definitions and secure source links |
| Merging event time with collection time | Distorts timelines | Record original timestamps and export times |
| Treating Git as runtime state | Desired state may not be effective | Compare desired/observed/effective |
| Relying solely on memory | Hindsight and memory reconstruction | Triangulate with audits/telemetry |
| Asking leading questions | Participants comply or get defensive | Use open, time-anchored questions |
| Interviewing only managers | Misses direct operator perspectives | Invite by knowledge gap and workstream |
| Forcing consensus | Hides uncertainty and conflicting evidence | Record dissent and follow-ups |
| Treating missing telemetry as zero | Wrong conclusions about impact | Document missing data and limits |
| Pasting raw secrets/PII into reports | Creates additional exposure | Redact and use secure references |
| Closing dossier with unowned open questions | Nobody verifies residual facts | Clear owner, checkpoint, and status |

## 31. Final Checklist: Is the Dossier Ready for the Postmortem?

- [ ] **Scope:** Incident ID, service, severity, region/cohort, and impact window are clear.
- [ ] **Questions:** Dossier is structured around questions needing answers.
- [ ] **Evidence plan:** Each question has a source, scope, and owner.
- [ ] **Preservation:** Ephemeral evidence is snapshotted per policy.
- [ ] **Provenance:** Sources, event times, collection times, time zones, and queries are recorded.
- [ ] **Integrity:** Original evidence is kept; transforms/redactions are logged.
- [ ] **Technical:** Logs, metrics, traces, deployments, configs, and runtime state are linked.
- [ ] **Business:** Customer impact has denominators, cohorts, and residual transactions.
- [ ] **Decision:** Incident timeline, decision log, and change ledger are ready.
- [ ] **Participants:** IC, responders, platform, data, SRE, support, and security are mapped to questions.
- [ ] **Interview:** Questions are open-ended, non-leading, and role-based.
- [ ] **Perspective:** Observation, action, expectation, interpretation, recollection, and unknown are separated.
- [ ] **Triangulation:** Key claims have corroborating sources.
- [ ] **Disagreement:** Conflicts have scope, confidence, owners, and checkpoints.
- [ ] **Bias:** Hindsight, authority, confirmation, and memory reconstruction are accounted for.
- [ ] **Privacy:** Restricted evidence is separated; no secrets/PII exposed.
- [ ] **Index:** Dossier has a README/index, secure links, and access classification.
- [ ] **Timeline:** Requested/applied/effective/verified states are distinguished.
- [ ] **Open questions:** Unknowns and follow-up evidence have owners.
- [ ] **Handoff:** Report owner/facilitator received the dossier and understands its limitations.

Five quick questions before starting the review session:

> **Does every key conclusion have clear sources and limitations?**
> **Does the timeline separate events, delivery, human recognition, and effective states?**
> **Were direct participants asked within the context they knew at the time?**
> **Have disagreements, unknowns, and sensitive data been handled properly?**
> **Who owns open questions and when will the dossier be updated?**

## 32. Practical Conclusion

A good incident dossier is not the folder with the most logs. It is a sufficient set of evidence with clear provenance organized around questions, while accurately reflecting what participants observed, understood, and decided under the conditions at that time.

Start from scope and an evidence plan, preserve ephemeral data, record timestamps and sources, quantify impact, and conduct role-based interviews with open-ended questions. Triangulate accounts against telemetry, audits, and business records; retain disagreements and unknowns instead of forcing a single unified story. Separate restricted evidence, assign owners to open questions, and link report claims to traceable sources.

**A reliable dossier helps teams learn from incidents without depending on one individual's memory, hiding uncertainty, or creating new data risks.**
