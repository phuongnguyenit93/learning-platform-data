# Verifying Recipients Can Locate Evidence and Self-Diagnose

A handover package may contain complete documentation, dashboards, runbooks, and links to observability systems, yet recipients still cannot operate if they do not know where to start, lack access permissions, do not understand how to locate the right evidence, or cannot separate important signals from noise. When an incident occurs, having to ask the development team about every log, query, or dependency lengthens diagnosis time and means operational responsibility has not truly transferred.

**Verifying the ability to locate evidence and self-diagnose** is deliberate testing to prove handover recipients can independently find the right information sources, retrieve evidence related to a symptom, interpret signals within their role scope, execute safe diagnostic steps, and know when to stop or escalate. This is part of handover acceptance, not just a documentation orientation session.

This capability must be tested with realistic scenarios. Recipients must be able to find the service overview, owners, dependency map, dashboards, logs, traces, alert history, runbooks, known issues, and evidence of operational decisions. They need to know which data is fresh, which source is the source of truth, which permissions they are authorized to use, and how to record results so someone else can reconstruct the diagnostic path.

In an Operational Readiness Review (ORR), handover evidence only holds value if recipients can access and use it. A link in a checklist might be broken, a dashboard might only open for the build team's accounts, or a runbook might reference a renamed metric. The ORR must examine content, access permissions, discoverability, and usability under operational conditions.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, this verification bridges knowledge and responsibility transfer from development/project teams to service owners, SREs, operations, and on-call. Recipients must be capable of finding evidence on their own, self-diagnosing within granted permissions, and routing issues to the right owner when limits are reached.

## 1. Objectives of Verification

Testing must prove that recipients can:

- Identify the right service, environment, region, version, and owner.
- Locate operational documentation from an agreed entry point.
- Look up dashboards, metrics, logs, traces, and alert history.
- Locate relevant runbooks, known errors, and dependencies.
- Verify the source, timestamp, scope, and freshness of evidence.
- Correlate symptoms with specific requests, transactions, or deployments.
- Execute safe read-only diagnostic steps.
- Distinguish symptoms, causes, contributing factors, and confirmed root causes.
- Recognize when data is missing or unreliable.
- Know which actions require approval or higher privileges.
- Escalate to the right team with complete context and evidence.
- Record findings so the next shift can seamlessly continue.

Do not assess capability by asking recipients to memorize every dashboard name. The goal is for them to retrieve information using the catalog, search, service identifiers, and handed-over procedures.

## 2. Distinguishing Documentation Handover from Capability Handover

Documentation handover proves artifacts were created and delivered to recipients. Capability handover proves recipients can use those artifacts to perform the work.

| Level | What is proven | Example |
|---|---|---|
| Delivered | Document or link has been sent | Runbook exists in the repository |
| Accessible | Recipients can open it with their accounts | On-call has read access to the runbook |
| Discoverable | Recipients can find it via catalog/search | Locate runbook using service ID |
| Understandable | Recipients understand content and limits | Know which steps are read-only vs. state-changing |
| Executable | Recipients can run permitted steps | Run a read-only query and verify output |
| Verifiable | Recipients know how to check results | Cross-check metrics, logs, and transaction state |
| Accepted | Accountable person confirms handover capability | Operations lead signs the acceptance record |

Never infer a higher level merely from a lower level. Having a file does not mean recipients can access it; having access does not mean the content is clear; understanding a runbook does not mean recipients hold permissions or have practiced it.

## 3. Identifying Recipients and Responsibility Scope

Before testing, identify the teams or roles taking over the service:
- Service owner.
- Operations team.
- SRE/platform team.
- Primary and secondary on-call.
- Incident commander.
- Database, network, security, or identity operations.
- Vendor support coordinator.
- Business support or application support.

Each role requires a different diagnostic scope and permission set. On-call may need to read dashboards, logs, and runbooks; database operators may need deeper queries; security responders may need audit evidence; business support may only need transaction status and escalation guides.

Do not require everyone to hold admin permissions to prove they can self-diagnose. Test according to least privilege and actual duties. If a role needs data but lacks permission, that is a handover gap to resolve.

## 4. Defining Success Criteria Before Handover

Each capability needs a test and an expected outcome. For example:

| Capability | Scenario | Pass criterion |
|---|---|---|
| Finding docs | Given service ID and symptom | Locate the right service overview and owner |
| Finding telemetry | Given request ID and time window | Open the right related trace/log/metric |
| Finding runbooks | Queue age alert | Locate the right runbook and stop conditions |
| Evaluating evidence | Dashboard shows no data | Recognize no-data; do not conclude service is healthy |
| Self-diagnosis | Latency spikes after deployment | Identify timeline, dependencies, and supporting evidence |
| Escalation | Vendor-side error | Send complete incident context and provider reference |
| Safety | Next step requires write access | Stop and request approval per workflow |

Criteria must be observable. "Recipients understand" is a subjective remark; "recipients find the right trace within 5 minutes, point out the slow span, and cite the relevant runbook" is verifiable.

## 5. Operational Evidence Model

Evidence is information with provenance and sufficient context to support an operational conclusion or decision.

Common evidence groups include:
- Service metadata and ownership.
- Architecture, dependencies, and data flows.
- Configuration and deployment versions.
- Metrics, logs, traces, and alert events.
- SLIs/SLOs, error budgets, and capacity trends.
- Incident, change, and problem records.
- Backup, restore, and DR test results.
- Security, access, and audit evidence.
- Runbooks, known errors, and troubleshooting guides.
- Recovery validation and business acceptance.
- Vendor status, support cases, and service commitments.

Every piece of evidence must answer: which service it covers, which environment, which timestamp, which source produced it, who owns it, where to access it, whether it is still valid, and its interpretation limits.

## 6. Distinguishing Evidence, Observations, Hypotheses, and Conclusions

During self-diagnosis, operators move from signals to hypotheses and then conclusions. Distinguish clearly:

- **Observation:** what is directly seen, e.g., p95 latency rose from 200 ms to 1.8 s.
- **Evidence:** data with source and context supporting the observation, e.g., metric series and trace IDs.
- **Hypothesis:** an explanation to test, e.g., the new deployment slowed down queries.
- **Finding:** the result of testing a hypothesis, e.g., the query plan changed after the release.
- **Conclusion:** a verified determination within the scope of evidence.
- **Root cause:** the underlying cause established through full investigation; not always available immediately during triage.

A red dashboard does not by itself prove the database is the cause. A timeout log does not by itself prove a dependency is experiencing an outage. Recipients must record observations, hypotheses, and confidence levels separately.

## 7. Creating a Single Entry Point for Service Information

Recipients should have one clear starting point, typically the service catalog or handover index. The entry point must link to:
- Service overview.
- Business criticality and service tier.
- Service owner and on-call route.
- Architecture/dependency map.
- Environment and deployment inventory.
- Dashboards and telemetry links.
- Alerts and escalation policies.
- Runbooks and known errors.
- Change/release history.
- Incident/problem records.
- Backup/restore and continuity evidence.
- Security/access instructions.
- Vendor contacts and support entitlements.

The entry point needs an owner, review date, version, and a way to report broken links. Do not put everything on an unstructured page or solely inside personal chats.

## 8. Service Identifiers and Naming Conventions

Search fails if every team uses a different name for the same service. Standardize:
- Stable Service ID.
- Display name.
- Repository/project identifier.
- Environment and region naming.
- Cluster, namespace, and workload identifiers.
- Dashboard/alert prefixes.
- Log service attributes.
- Trace `service.name` and `deployment.environment`.
- Business capability or product identifier.
- Owner/team identifier.

For example, a service might have display name **Order API**, service ID **order-platform-api**, Kubernetes namespace **orders-prod**, and dashboard prefix **svc-order**. The catalog must map these names. Do not force recipients to guess index names or labels from infrastructure structure.

## 9. Minimum Metadata for Evidence

An evidence record should contain:

| Field | Purpose |
|---|---|
| Evidence ID | Stable reference |
| Service ID | Links to service |
| Evidence type | Metric, log, trace, runbook, report... |
| Title/description | Describes content |
| Source system | Where it originated |
| Source link/reference | How to access |
| Environment/region | Scope |
| Time range/as-of | Data timeframe |
| Owner | Maintainer |
| Version | Version or release |
| Freshness/expiry | Review or expiration date |
| Access classification | Sensitivity level |
| Integrity/provenance | How to verify source |
| Limitations | Bounds on conclusions |

Metadata lets people find and evaluate evidence without opening every file. Do not rely on filenames as the sole source of service, version, or creation date.

## 10. Classifying Evidence by Type and Purpose

Taxonomy should be simple enough for recipients to understand and detailed enough to find the right document.

Example:
- `service-profile`: service overview, tier, owner.
- `architecture`: components, data flow, dependencies.
- `operations`: routine checks, capacity, cleanup.
- `observability`: dashboards, queries, alert definitions.
- `incident`: incident timelines, postmortems, known errors.
- `recovery`: backup, restore, DR, RTO/RPO.
- `security`: access, audits, threat/control evidence.
- `change`: releases, configs, migrations.
- `runbook`: response and recovery procedures.
- `acceptance`: tests, sign-offs, ORR decisions.

Each category needs an owner and lifecycle. Obsolete runbooks must not appear alongside current ones without an `archived`/`deprecated` label.

## 11. Repository Structure and Navigation

Repositories can be organized by service then purpose, or via a centralized catalog with metadata. Either way, recipients need to know:
- The official folder or collection.
- Structure and naming conventions.
- Where current versions live.
- Where history/versions live.
- Where sensitive evidence is stored.
- How to access from outside the primary environment.
- How to search by service, incident, release, or evidence ID.

Example logical structure:

~~~text
service-catalog/
  order-platform-api/
    overview/
    architecture/
    ownership/
    observability/
      dashboards/
      alerts/
      queries/
    runbooks/
    known-errors/
    recovery/
    incidents/
    handover/
      evidence-index.yml
      acceptance-record.yml
~~~

This is an organizational example. Use the repository and tools selected by the organization as the source of truth; avoid creating unsynchronized copies across wikis, drives, tickets, and personal folders.

## 12. Searchability and Search Methods

An evidence repository can hold the right information and still be useless if search does not work.

Test:
- Searching by service ID.
- Searching by display name and aliases.
- Searching by alert name/ID.
- Searching by error code or symptom.
- Searching by incident/change ID.
- Searching by component/dependency.
- Searching by environment and region.
- Searching by owner/team.
- Searching by evidence type.
- Searching by time range or release version.

Keywords should include common synonyms and aliases. For instance, "DB connection exhausted", "connection pool saturation", and the corresponding alert name can all point to the same diagnostic page. Search results should display owner, version, status, and review date to avoid picking outdated docs.

## 13. Verifying Links and Access Using Recipient Accounts

The sending team may be able to open documents due to broad permissions while recipients cannot. Therefore, testing must use the receiving role's identity.

Execute:
- Log in with the recipient's account or role.
- Open the service catalog.
- Access every critical dashboard and runbook.
- Open incident/change evidence per permissions.
- Test access from a recovery region or via VPN/zero-trust path.
- Verify necessary read/export/query permissions.
- Check link redirects, SSO, and group memberships.
- Confirm no personal tokens or credentials from the sending team are needed.

Never share generic accounts to bypass access gaps. If recipients lack permissions, record the access request, approver, scope, and duration. Do not grant admin rights just to pass a handover session.

## 14. Least Privilege with Sufficient Diagnostic Capability

Self-diagnosis typically requires read access across many systems without needing production change permissions.

Separate:
- Reading the service catalog.
- Reading dashboards/metrics.
- Querying logs/traces.
- Reading deployment/change history.
- Reading runbooks and incident records.
- Read-only database views or approved diagnostic queries.
- Acknowledging alerts.
- Executing low-risk actions per runbook.
- Requesting elevated/break-glass access.
- Approving or executing destructive changes.

Each permission requires a role, scope, owner, approval, and review date. If a diagnostic task needs elevated permissions, the runbook must state why and how to request access; never write passwords or tokens into docs.

## 15. Evidence Freshness and Lifecycle

Evidence may be accurate when created yet become wrong after the service changes.

Track:
- Last reviewed.
- Last verified.
- Valid for release/version.
- Owner.
- Review cadence.
- Expiry date if applicable.
- Revalidation triggers.
- Archived/deprecated status.

Update triggers may include:
- Service releases or schema changes.
- Dashboard/metric renames.
- Log pipeline/index migrations.
- Dependency or vendor changes.
- Team/ownership changes.
- New regions/clusters.
- Incidents that alter runbooks.
- Access policy changes.
- SLO or service tier changes.

A link that still opens does not prove the content is current. Recipients must be able to see the review date and know how to report stale evidence.

## 16. Provenance and Evidence Integrity

For evidence to be usable in investigations and decisions, its origin and change history must be known.

Recommended details:
- Source system and source object ID.
- Actor/service identity that generated the evidence.
- Timestamp and timezone.
- Environment, region, and release.
- Query or filter used.
- Export time.
- Version/checksum when appropriate.
- Access/change audit.
- Redactions or transformations applied.

Screenshots can help illustrate points, but are rarely sufficient as sole evidence. Prefer links to source systems, re-runnable queries, or reports with provenance. Hashes detect tampering against a trusted value, though they do not prove the original content was accurate or complete.

## 17. Data Freshness and Time Range

During diagnosis, verify how up-to-date the data is. Dashboards can suffer ingestion lag, logs may be sampled, traces may be dropped, and alerts may be muted.

Check:
- Event time vs. ingestion time.
- Last successful scrape/ingest.
- Data delay.
- Retention window.
- Sampling rate.
- Missing-data intervals.
- Clock synchronization.
- Query time range.
- Dashboard refresh interval.
- Alert evaluation window.

Never conclude "no errors" when logs have not been ingested yet or a query misses the incident window. Recipients must know how to distinguish zero events from no data.

## 18. Service Overview for Self-Diagnosis

The service overview should quickly answer:
- What does the service do and whom does it serve?
- What are its business criticality and service tier?
- Who are the current owners and on-call?
- Where are the core components?
- What are the critical dependencies?
- Where are SLIs/SLOs and error budgets?
- What is the main dashboard?
- Which P1/P2 alerts should be known?
- What is the primary runbook?
- What are known limitations and degraded modes?
- What are the current release and latest changes?
- Where are the recovery strategy and RTO/RPO?

The overview should be concise enough for navigation. Implementation details belong in architecture records, runbooks, and linked evidence.

## 19. Dashboard Navigation

Do not merely hand over a dashboard URL. Guide recipients on:
- Which dashboard is the landing page.
- Which panels show request rate, error rate, and latency.
- Which panels track dependencies.
- Which panels break down by region/cluster/version.
- How to filter by environment and service.
- How to pivot from metrics to traces/logs.
- Which panels are leading indicators vs. lagging indicators.
- Which thresholds trigger alerts.
- Which metrics might be missing or sampled.
- Who owns the dashboard and how to report issues.

A cluttered dashboard with hundreds of unordered panels slows down triage. Provide a path from overall service health to symptoms, then down to components and specific requests.

## 20. Metrics to Look For When Starting Diagnosis

Common metric groups:
- Traffic: request rate, throughput, queue ingress.
- Errors: error rate, status codes, failed transactions.
- Latency: p50, p95, p99, and timeouts.
- Saturation: CPU, memory, disk, IOPS, connection pools.
- Dependencies: databases, caches, brokers, DNS, identity, vendors.
- Queues: depth, oldest age, consumer lag, retries, and DLQ.
- Capacity: used/free, growth, headroom, quotas.
- Recovery: backup freshness, replication lag, restore status.
- Business: order success, payment success, transaction completion.
- Control health: telemetry heartbeats, alert delivery, agent status.

Metrics need clear units, labels, and aggregations. Never compare a single region's p95 against a system-wide average or use unnormalized counts as error rates.

## 21. Log Search and Query Context

Log search guides must specify:
- Log source/index/dataset.
- Service/environment labels.
- Time range and timezone.
- Correlation/request/transaction IDs.
- Severity and error codes.
- Query syntax or saved searches.
- Redaction and sensitive fields.
- Retention and sampling limitations.
- Links to runbooks/known errors.

Illustrative query example:

~~~text
service_id = "order-platform-api"
environment = "production"
timestamp >= "2026-12-01T08:00:00Z"
timestamp <  "2026-12-01T08:15:00Z"
correlation_id = "req-7f31a2"
level in ("ERROR", "WARN")
~~~

Actual syntax depends on the logging platform. Handover must include verified queries or field-mapping guides, without assuming all systems share the same query language.

## 22. Trace Navigation and Correlation

Traces follow a request across multiple services. Recipients need to know:
- Where trace IDs and span IDs appear.
- How to locate a trace from a request ID.
- How to locate logs from trace context.
- Service names and deployment versions.
- Parent/child spans.
- Dependency calls and retries.
- Span status and duration.
- Sampling policy.
- Missing spans or context propagation gaps.

A trace missing a dependency span might be due to sampling, instrumentation, or broken propagation. Never conclude a dependency was not called solely because a trace omits the span.

Correlation IDs must propagate across APIs, messages, workers, and external callbacks where architecture supports it. If a system generates a new ID, maintain mapping or causation references to link the chain.

## 23. Alert Context and Runbook Linkage

Useful alerts must provide:
- Alert ID/name and severity.
- Service/environment/region.
- Metric/query and threshold.
- Start time and evaluation window.
- Current value and baseline.
- Dashboard link.
- Runbook link.
- Owner/on-call route.
- Related dependencies.
- Suppression/maintenance status.
- Stop conditions and escalation rules.

Recipients must practice opening alerts, navigating to dashboards and runbooks, understanding triggers, and recognizing which actions require approval. An alert without a runbook or owner is a handover gap.

## 24. Usable Runbooks

A runbook needs:
- Triggers and symptoms.
- Scope and impact.
- Preconditions.
- Required role/permissions.
- Read-only diagnostic steps.
- Expected observations.
- Decision points.
- Safe remediation steps.
- Stop/abort conditions.
- Rollback/recovery.
- Post-action validation.
- Escalation path.
- Evidence to capture.
- Owner/version/last reviewed.

Separate data-reading steps from production-changing steps. Label clearly as **READ-ONLY**, **APPROVAL REQUIRED**, or **CHANGE/INCIDENT AUTHORITY REQUIRED** per policy. Never leave recipients guessing whether a command has destructive effects.

## 25. Known Errors and Troubleshooting Knowledge Base

Known error records should include:
- Symptoms/error signatures.
- Affected versions/environments.
- First observed/last confirmed dates.
- Triggers and conditions.
- Known cause or hypothesis.
- Diagnostic evidence.
- Verified workaround.
- Workaround limitations.
- Permanent fix/status.
- Owner and review date.
- Related incidents/changes.
- Escalation criteria.

Do not turn every hypothesis into a known error. Tag as confirmed, suspected, or under investigation. Workarounds need scope and expiry; recipients must know what functionality they degrade or risks they introduce.

## 26. Controlled Self-Diagnosis Sequence

A baseline triage workflow:

1. Identify service, environment, region, and timestamp.
2. Confirm symptom from an independent source if available.
3. Check alerts, SLIs/SLOs, and the dashboard landing page.
4. Determine blast radius and user/business impact.
5. Compare with recent deployments/changes.
6. Check dependencies and capacity.
7. Use correlation IDs to locate related traces/logs.
8. Compare data against baselines and time windows.
9. Cross-reference known errors and runbooks.
10. Record observations, evidence, and hypotheses.
11. Perform permitted read-only steps.
12. Stop when write permissions are needed or evidence is insufficient.
13. Escalate to the right owner with context.
14. Track outcomes and update the incident record.

Do not start by restarting or flushing caches before assessing impact and securing approval. Diagnosis must preserve evidence to avoid erasing clues to the cause.

## 27. From Symptom to Evidence

A symptom-to-evidence map can help:

| Symptom | Initial evidence | Next inspection path |
|---|---|---|
| Increased request latency | Latency/error dashboard | Traces by route/version, dependency spans |
| Elevated 5xx | Error rate and alert history | Application logs, deployment diff |
| Database timeouts | Connection pool and DB metrics | Slow queries, locks, network, DB health |
| Growing queue backlog | Depth, oldest age, ingress/egress | Consumer logs, downstream capacity |
| Login failures | Auth metrics and IdP status | Token claims, clock, certificates, policies |
| Data mismatch | Transaction IDs and reconciliation | Ledgers, event sequences, replication |
| Disk nearly full | Used/free, growth, and inodes | File inventory, DB logs, retention |
| Alerts not arriving | Alert delivery history | Routing, integrations, on-call schedules |
| Missing telemetry | Last ingest/heartbeat | Agents, exporters, pipelines, access |

The map only directs where to look for evidence; it does not confirm cause. Investigate according to the service architecture and current runbooks.

## 28. Reading Signals Against Baselines and Context

A metric only makes sense when knowing:
- Normal hourly/daily levels.
- Business cycles and peak periods.
- Releases or config changes.
- Traffic mix and tenants.
- Regions/zones.
- Maintenance events.
- Sampling and aggregation.
- SLO/alert thresholds.

80% CPU may be normal during a batch window yet abnormal for an interactive API. Rising queue depth might be an expected pre-batch backlog, whereas oldest age breaching SLA is an issue. Recipients must learn to compare under matching conditions rather than applying one threshold everywhere.

## 29. Checking Dependencies and Ownership

When a service symptom may stem from a dependency:
- Locate the dependency map.
- Identify upstream/downstream links.
- Check owners and on-call.
- View dependency dashboards/health.
- Check network/DNS/TLS paths.
- Inspect timeouts, retries, and circuit breakers.
- Assess shared failure domains.
- Check status pages/vendor references.
- Determine which service holds change authority.

Do not reassign an incident to another team solely because a dependency metric spiked. Provide evidence and assess impact on the caller. Shared dependencies can affect multiple services; the incident commander coordinates ownership when blast radius is wide.

## 30. Self-Diagnosing Capacity and Backlogs

Recipients must know where to check:
- Used/free/reserved capacity.
- Growth rate and runway.
- Inodes and quotas.
- DB data/log/temp space.
- Replication lag.
- Queue depth and oldest age.
- Consumer throughput.
- Retries/DLQs.
- Cache memory/evictions.
- Connection/thread/worker saturation.

Do not clean up, purge, scale, or increase concurrency merely because resource usage looks high. First evaluate growth, impact, dependencies, retention, and runbooks. Actions with side effects require proper approval.

## 31. Self-Diagnosing Data and Recovery Evidence

When suspecting bad data or incomplete recovery, check:
- Backup catalog and last successful backup.
- Restore/DR exercise reports.
- RTO/RPO targets and actual results.
- Replication lag and last consistent point.
- Transaction/ledger reconciliation.
- Event offsets and consumer checkpoints.
- Restore validation reports.
- Data owner and recovery runbooks.

Distinguish backup age, replication lag, and actual data loss. Never conclude "data is safe" just from a successful backup job. Without consistency evidence, mark as inconclusive and escalate to the data owner.

## 32. Self-Diagnosing Security and Access

Recipients may need to inspect:
- IAM roles and groups.
- Access denied events.
- Secret/certificate expiry.
- Network policies and firewalls.
- Audit logs.
- EDR/agent health.
- Privileged access sessions.
- Break-glass records.
- Control drift/exceptions.
- Security incident status.

Use only granted permissions. Never attempt to retrieve secrets, bypass policies, or alter access to verify without authorization. If elevated access is needed, use JIT/break-glass workflows and log audits.

## 33. Diagnostic Queries and Read-Only Tools

Documentation should provide tested queries or commands:
- Saved queries for metrics/logs.
- SQL read-only views.
- CLI inspect/status commands.
- Cloud resource describe/list commands.
- Kubernetes get/describe/logs.
- Broker consumer/lag inspections.
- Certificate/endpoint checks.
- Trace lookups.

For each tool, document:
- Purpose.
- Required role.
- Environment/target.
- Read-only vs. mutating.
- Expected inputs and outputs.
- Limits and risks.
- How to verify results.
- Runbook link.

Do not put mutating commands into diagnostic sections without warnings. Avoid commands with wildcards or default contexts that could accidentally target production.

## 34. Safety During Self-Diagnosis

Recipients must know the boundaries:
- Never restart, fail over, purge, replay, or scale production without authorization.
- Never delete logs or evidence.
- Never run heavy queries beyond safe limits.
- Never access unnecessary personal data.
- Never share secrets over chat/tickets.
- Never alter alert thresholds to reduce noise without review.
- Never disable monitoring to finish remediation.
- Never run test transactions causing real side effects.
- Never copy production data onto personal machines.
- Never perform operations beyond runbook scope.

If safety risks arise, preserve state, record symptoms, and escalate. The goal of self-diagnosis is an evidence-backed determination, not fixing everything unilaterally.

## 35. When to Stop and Escalate

Stop self-diagnosing and escalate when:
- Signs of security compromise or data exfiltration appear.
- Data integrity or transaction state is unclear.
- A critical dependency loses recoverability.
- The next step requires write/admin permissions.
- There is risk of data loss or destroying evidence.
- Blast radius crosses service boundaries.
- SLOs/error budgets or customer impact breach incident thresholds.
- Runbooks no longer match the current version.
- Telemetry is missing or unreliable.
- Vendor action or external authority is required.
- Diagnosis time exceeds policy targets.

Escalation requires the right severity, owner, incident commander, and channel. Do not wait until root cause is known to declare an incident. When impact is high, notify early with what is known and state clearly what remains unverified.

## 36. Context Package for Escalation

A solid handoff to the next team needs:
- Incident/ticket ID.
- Service ID, environment, region, and version.
- Symptoms and start time.
- User/business impact and blast radius.
- Alert IDs and dashboard links.
- Time range and timezone.
- Correlation/trace/request IDs.
- Log/query references.
- Latest changes.
- Dependencies already checked.
- Known errors/runbooks used.
- Observations and hypotheses.
- Steps already attempted.
- Results and side effects.
- Unknowns.
- Permissions or actions needing assistance.
- Current owner and next update time.

Never send secrets, tokens, customer data, or unauthorized dumps. Use secured references and redaction per policy.

## 37. Handover Between On-Call Shifts

Shift handover must transfer both state and paths to locate evidence:
- Open incidents.
- Impact and severity.
- Current hypotheses and confidence.
- Timeline and actions.
- Dashboards/queries being watched.
- Muted alerts or maintenance windows.
- Pending approvals.
- Dependency/vendor contacts.
- Risks/mitigations.
- Next actions and owners.
- Escalation triggers.
- Latest evidence and timestamp.

The incoming shift must confirm they can open links, understand the status, and know the next steps. Merely writing "handed over" without confirming acceptance can break shift continuity.

## 38. Knowledge Transfer and Walkthroughs

Walkthroughs should focus on tasks recipients will actually execute:
1. Find the service in the catalog.
2. Identify owners and on-call.
3. Open the dashboard landing page.
4. Locate alerts and runbooks.
5. Find traces/logs from a request ID.
6. Check dependencies and deployment timelines.
7. Read known errors.
8. Run a read-only diagnostic query.
9. Record findings and evidence.
10. Assemble an escalation package.

The sending team demonstrates once, then recipients perform it themselves. Ask questions and have recipients explain why they chose specific evidence rather than just clicking through steps.

## 39. Testing Independent Discoverability

Use exercises without pre-shared links:
- Provide a service ID and symptom.
- Ask recipients to find the service overview.
- Find owners and escalation routes.
- Find dashboards with relevant metrics.
- Find runbooks and known issues.
- Find a recent incident or change record.
- Find recovery or capacity evidence.
- Explain sources, time ranges, and freshness.

Record completion time, number of hints needed, search paths, and links found. If recipients succeed only when the sending team pastes direct URLs, discoverability is not proven.

## 40. Guided Self-Diagnosis Exercises

Select a representative scenario:
- API latency rises after deployment.
- Database connection pool approaches saturation.
- Queue oldest age breaches SLA.
- Authentication failures in the recovery region.
- Abnormal backup freshness or replication lag.
- No new logs after an agent restart.

Recipients must:
- State symptoms and impact.
- Locate relevant evidence.
- Propose at least one hypothesis.
- Point out supporting and refuting evidence.
- Identify the next read-only step.
- State boundaries and when to escalate.
- Record results in an incident note.

Do not ask recipients to trigger real production incidents or run mutating commands to complete exercises. Use historical data, test environments, or controlled simulations.

## 41. Unscripted Exercises

To avoid rote memorization, instructors can give a symptom different from the walkthrough:
- Service name and environment.
- An alert or request ID.
- Time window.
- A noisy signal or telemetry gap.
- A related dependency.

Evaluate how recipients locate sources, verify freshness, choose time ranges, and interpret data. Do not grade solely on guessing the right root cause; grade process quality, safety, and ability to articulate uncertainty.

## 42. Verifying Access Permissions in Realistic Scenarios

Create an access matrix by role:

| Evidence/tool | On-call | Service owner | Security responder | Business support |
|---|---|---|---|---|
| Service overview | Read | Read/write owner | Read | Read |
| Dashboard | Read | Read | Read | Summary |
| Logs/traces | Query per policy | Query | Query security scope | Not by default |
| Runbooks | Read | Maintain | Read relevant | Selected guides |
| Incident records | Read/append | Read/append | Read per incident | Summary per role |
| Secret store | Not by default | As needed | As needed | No |
| Production change | Per approval | Per authority | Per incident authority | No |

This is an example and does not replace internal access policies. Verify permissions using recipient accounts and log missing or excessive privileges.

## 43. Verifying Tool Availability During Primary Region Failures

Recipients must be able to locate evidence even when the primary system is disrupted:
- Catalog accessible from an independent failure domain.
- Runbooks have offline copies or suitable alternate access.
- Dashboard/log platforms do not depend entirely on the primary region.
- SSO/identity has a recovery path.
- Break-glass access has a defined procedure.
- Evidence stores are accessible and writable.
- Contact directories and incident bridges have out-of-band channels.
- Queries and test harnesses can run from the recovery region.

If all documentation and monitoring reside exclusively in the failing region, that is a continuity gap. Identify replicas, access rights, and update procedures so offline runbooks do not go stale.

## 44. Protecting Sensitive Evidence

Evidence may contain:
- Personal data.
- Customer identifiers.
- IP addresses and network topologies.
- Token/session metadata.
- Security findings.
- Configurations.
- Database query results.
- Vendor contract/support details.

Classify and apply:
- Role-based access.
- Least privilege.
- Encryption.
- Redaction/masking.
- Retention and legal holds.
- Access/export audits.
- Secure sharing.
- No-secrets policy.
- Scheduled evidence deletion/expiry.

Recipients must know which evidence may be shared in tickets or chat and which must remain behind secured vaults. Never paste public links or full logs into handover documents.

## 45. Maintaining Indexes and Preventing Stale Documentation

An evidence index needs an owner and update process:
- On release, update versions and deployment references.
- When metrics are renamed, fix dashboard/runbook links.
- When alerts change, update the alert catalog.
- When owners change, update routing.
- When dependencies change, update architecture maps.
- When incidents reveal gaps, update known errors.
- When access policies change, verify recipient permissions.
- When documents expire, archive and redirect to the replacement.

Establish link checks or appropriate review cadences. Automation can catch 404s and ownerless records, but humans must verify content accuracy, not just HTTP status.

## 46. Measuring Discoverability and Self-Diagnosis Capability

Useful metrics may include:
- Time to find the service overview.
- Time to find relevant runbooks.
- Time to locate traces/logs from a request ID.
- Search success rate.
- Broken/stale link rate.
- Evidence records with assigned owners.
- Evidence records within review currency.
- Access success rate by role.
- Diagnostic exercise completion rate.
- Number of hints required.
- Time to identify the correct escalation owner.
- Handover acceptance gaps.
- Repeat questions after handover.
- Percentage of incidents with complete context/evidence.

Do not optimize solely for low click counts. Recipients must find the right evidence and understand it properly, not just open a page quickly.

## 47. Evaluating Evidence and Diagnostic Quality

Use a rubric such as:

| Criterion | Meets expectations when |
|---|---|
| Relevance | Evidence directly relates to symptom/service |
| Provenance | Source and generation method are known |
| Freshness | Time range and lag are appropriate |
| Completeness | Required fields and scope are present |
| Integrity | Trustworthy, tampering detectable if needed |
| Accessibility | Recipient role can access it |
| Interpretability | Metrics/logs/traces have units and context |
| Reproducibility | Others can rerun queries or relocate records |
| Safety | Requires no out-of-scope permissions or actions |
| Traceability | Conclusions tie back to evidence and decisions |

A finding should cite evidence IDs, queries, time ranges, and limitations. Never state firm conclusions when evidence is only partially supportive.

## 48. Evidence Index Template

YAML example illustrating index structure:

~~~yaml
service_evidence_index:
  service_id: order-platform-api
  display_name: Order Platform API
  owner: order-platform
  environment_scope:
    - production
    - recovery
  reviewed_at: "2026-12-01T08:00:00Z"
  entries:
    - id: EVD-SVC-001
      type: service-overview
      title: Service overview
      source_ref: catalog/order-platform-api
      owner: order-platform
      access_role: operations-read
      version: "12"
      status: current
    - id: EVD-OBS-014
      type: dashboard
      title: Order API golden signals
      source_ref: observability/dashboard/order-api
      owner: sre-platform
      access_role: oncall-observer
      reviewed_at: "2026-11-28"
      status: current
    - id: EVD-RUN-006
      type: runbook
      title: Investigate order API latency
      source_ref: runbooks/order-api/latency
      owner: order-platform
      version: "5"
      reviewed_at: "2026-11-25"
      status: current
    - id: EVD-REC-009
      type: recovery-report
      title: Regional failover validation
      source_ref: evidence/DR-TEST-2026-009
      owner: reliability-engineering
      as_of: "2026-10-15T10:00:00Z"
      status: valid_for_release_12
~~~

These `source_ref` entries are illustrative references. Never store tokens, passwords, or sensitive content in the index. The index must reflect actual access permissions and source status.

## 49. Diagnostic Note Template

~~~yaml
diagnostic_note:
  id: DIAG-2026-1201-003
  incident_ref: INC-2041
  service_id: order-platform-api
  environment: production
  region: primary
  observer: oncall-role
  started_at: "2026-12-01T08:10:00Z"
  symptom:
    description: p95 latency increased above service threshold
    first_observed_at: "2026-12-01T08:05:00Z"
    impact: checkout requests are slower
  evidence:
    - id: EVD-METRIC-021
      source: order-api-dashboard
      time_range: "08:00-08:15 UTC"
      finding: p95 increased after deployment
    - id: EVD-TRACE-044
      source: trace-platform
      correlation_ref: req-7f31a2
      finding: database span accounts for most request duration
  hypothesis:
    statement: recent query plan change may increase database latency
    confidence: medium
  actions:
    - type: read-only
      description: compare query latency and deployment version
      result: pending
  escalation:
    owner: database-oncall
    reason: database-level investigation required
  limitations:
    - trace sampling may omit some requests
    - root cause not confirmed
~~~

Diagnostic notes must separate findings from hypotheses. Do not record a root cause prior to verification and never paste sensitive data directly into notes.

## 50. Runbook When Evidence Cannot Be Found

1. Confirm service ID, environment, region, and time range.
2. Search the service catalog by ID and alias.
3. Check the evidence index and current/deprecated status.
4. Check recipient account permissions.
5. Verify the source system is running and data has been ingested.
6. Search by alert ID, request ID, trace ID, or incident ID.
7. Check retention, sampling, and query filters.
8. Determine if evidence resides in a restricted repository.
9. Never equate "no evidence" with "no event occurred."
10. Record missing evidence, owner, and impact on diagnosis.
11. Escalate to the evidence/source owner.
12. Open a remediation item to fix the catalog, instrumentation, or access.

If critical evidence cannot be located during an incident, log a readiness gap. Do not spin up an ad-hoc dashboard or export as a new source of truth.

## 51. Initial Self-Diagnosis Runbook

1. Confirm incident context and impact level.
2. Open service overview and identify owner/on-call.
3. Open dashboard landing page and verify telemetry freshness.
4. Read the relevant alert and linked runbook.
5. Compare golden signals against baseline/SLO.
6. Check the release/change timeline.
7. Select a representative request/transaction ID.
8. Locate traces and logs via correlation.
9. Check dependencies, capacity, and queues.
10. Read known errors and incident history.
11. Record observations, evidence, hypotheses, and confidence.
12. Perform permitted read-only steps.
13. Stop when write permissions are needed or data/security risks exist.
14. Escalate with an evidence package.
15. Update the incident record and next update time.

Runbooks must be tailored to the service and severity. If signs of a security incident or data corruption appear, prioritize the specialized incident workflow and preserve evidence.

## 52. Runbook When Recipients Lack Access

1. Identify the evidence/tool and required action.
2. Identify the minimum appropriate role.
3. Check group membership/SSO and environment scope.
4. Submit an access request through the official workflow.
5. Attach service, incident, and business justification.
6. Request approval from the authorized owner.
7. Use temporary/JIT access if appropriate.
8. Verify access using the recipient's account.
9. Record expiry/review date and audit reference.
10. Revoke temporary access once no longer needed.

Never share a sending engineer's account or use credentials stored in documentation to bypass an access gap.

## 53. Runbook When Evidence Is Stale or Conflicting

1. Identify version, source, and last reviewed date.
2. Compare against current release/configuration.
3. Check owner and change history.
4. Locate the designated source of truth.
5. Record contradictions and impact.
6. Do not pick the newest timestamp without verifying authority.
7. Ask the owner or content approver.
8. Create an update via the change/review process.
9. Mark the old copy deprecated and link to the replacement.
10. Retest discovery paths using the recipient's account.

If conflicts affect recovery or security steps, pause mutating steps and escalate before executing.

## 54. Acceptance Test for Handover Recipients

An acceptance test may include:
- Finding the service overview without a pre-sent URL.
- Finding owners and on-call.
- Opening dashboards from the catalog.
- Identifying metrics and thresholds for a symptom.
- Finding logs/traces from a correlation ID.
- Opening the appropriate runbook.
- Clearly stating preconditions and stop conditions.
- Running a read-only diagnostic query.
- Finding known errors or similar past incidents.
- Determining evidence freshness and limitations.
- Sending a sample escalation package.
- Pointing out which steps require approval.

Record the participant, role, date, test scenario, duration, hints used, result, and gaps. If many hints were needed, log them to improve documentation and search.

## 55. Handover Acceptance Criteria

Handover can be accepted when:
- Recipients accurately identify the service and ownership.
- The evidence index lists sources, owners, and current links.
- Critical links open under recipient accounts.
- Dashboards, logs, traces, and alert contexts are accessible.
- Runbooks and known errors have versions, owners, and review dates.
- Recipients locate evidence from symptoms/IDs without pre-sent links.
- Recipients perform safe diagnostic workflows.
- Recipients understand no-data, sampling, freshness, and limitations.
- Missing or excessive permissions have been addressed.
- Escalation routes and support coverage are verified.
- Self-diagnosis exercises pass criteria.
- Gaps have owners, due dates, and risk decisions.
- Operations lead/service owner signs off via record.

Acceptance can be granted per role or per service tier. If a role still lacks necessary permissions, do not mark that capability accepted.

## 56. RACI for Handover and Self-Diagnosis Capability

| Activity | Project/dev team | Service owner | Operations/on-call | Platform/tool owner |
|---|---|---|---|---|
| Creating evidence and runbooks | R | A | C | C |
| Maintaining service catalog | C | A | R/C | C |
| Provisioning permissions | C | A | R | R/C |
| Testing dashboards/queries | C | A | R | R/C |
| Walkthroughs and exercises | R | A | R | C |
| Verifying escalation | C | A | R | C |
| Accepting handover | C | A | R | C |
| Fixing instrumentation/tooling | C | A | C | R |
| Reviewing evidence freshness | C | A | R | C |

RACI must fit the actual organizational model. A is ultimately accountable; R executes. Never leave an ownership void between development and operations.

## 57. Post-Handover Tracking

During hypercare/stabilization:
- Track recurring questions from recipients.
- Log unfound evidence or broken links.
- Track access requests and fulfillment times.
- Log ambiguous or unexecutable runbook steps.
- Track misrouted escalations.
- Log incidents missing correlation/evidence.
- Update dashboards and alert context.
- Review known errors and workarounds.
- Gather feedback after every shift.
- Convert gaps into actions with owners and due dates.

Hypercare needs a timeframe and exit criteria. Do not keep the project team as an indefinite crutch because operations cannot yet self-operate.

## 58. Common Mistakes

**Sending links without checking permissions.** The sender can open them, but recipients get access denied. Test using recipient accounts.

**Relying on developers' memories.** When someone leaves or their contract ends, knowledge vanishes. Capture information in owned catalogs and runbooks.

**Having dashboards without guidance.** Recipients do not know which panels matter. Provide landing paths, filters, and metric-to-trace/log pivots.

**Omitting freshness.** Recipients treat stale reports as current state. Record as-of dates, versions, and review dates.

**Confusing no-data with zero.** Broken pipelines leave dashboards blank. Monitor ingest heartbeats and missing-data alerts.

**Using screenshots as sources of truth.** Cannot be re-queried or scope-verified. Link to source systems and save queries/references.

**Runbooks failing to separate read-only from mutating.** Recipients may cause unintended changes. Label permissions and approvals.

**Diagnosing beyond boundaries.** Recipients restart or purge before preserving evidence. Define stop conditions and escalations.

**Docs residing only in the primary region.** During a regional outage, the team cannot find recovery instructions. Maintain independent access paths.

**No hands-on practice for recipients.** Walkthroughs remain passive demos. Require recipients to find and explain evidence themselves.

**Not updating when the service changes.** Links stay live, yet metrics, owners, or commands are wrong. Tie reviews to releases/changes.

**Not measuring handover outcomes.** Unknown whether recipients can actually operate independently. Use acceptance tests and records.

## 59. Evidence Required in the ORR

| Evidence | What must be proven |
|---|---|
| Service catalog entry | Service ID, owner, tier, and entry point |
| Evidence index | Evidence types, sources, links, owners, versions, and statuses |
| Access matrix | Required permissions by role |
| Access test record | Recipients open sources using their identities |
| Search test record | Evidence locatable by ID, symptom, and alias |
| Dashboard guide | Metrics, panels, filters, and dependency paths |
| Log/trace guide | Queries, correlations, and limitations |
| Alert catalog | Severities, owners, thresholds, and runbooks |
| Runbook/known error catalog | Current guidance, owners, and review dates |
| Diagnostic exercise report | Recipients execute safe triage |
| Escalation test | Correct owner, route, and context package |
| Evidence freshness report | Links and content reviewed |
| Security/access review | Least privilege and protected evidence |
| Handover acceptance record | Confirmed by recipients and authorities |
| Gap/remediation register | Access, search, knowledge, and tooling gaps |
| Hypercare report | Post-handover gaps and how they were closed |

The ORR must inspect evidence from recipient accounts on the current service version. A checklist ticked solely by the sending team without recipient practice does not prove self-diagnosis capability.

## 60. Readiness Checklist

| Question | Acceptable condition |
|---|---|
| Have recipients and roles been defined? | Teams, responsibilities, and scope exist |
| Is the service catalog an entry point? | Service locatable by ID |
| Does the evidence index have an owner? | Has source, version, freshness, and status |
| Does search work? | Locatable by service ID, alert, symptom |
| Do links open under recipient accounts? | Access test passes |
| Do dashboards have guidance? | Has landing page, filters, and panel map |
| Are logs/traces searchable? | Has queries and correlation paths |
| Are freshness/no-data distinguished? | Has ingestion health and time context |
| Are runbooks usable? | Has preconditions, permissions, stop, and escalation |
| Do known errors have clear status? | Confirmed/suspected and review date |
| Are diagnostic queries safe? | Read-only, scoped, and expected output |
| Can dependency owners be found? | Has map and on-call routes |
| Is sensitive evidence protected? | Least privilege, audits, and retention |
| Have recipients practiced independently? | Exercise records exist |
| Do escalations carry sufficient context? | Verified package and route |
| Is recovery access independent? | Alternate access exists when primary fails |
| Do handover gaps have owners? | Due dates and risk decisions exist |
| Is handover acceptance signed? | Record from authorized parties exists |

## 61. Completion Criteria for Verifying Evidence Discovery and Self-Diagnosis

This assessment step can be considered complete when:

- Recipients and responsibility scopes are defined by role.
- The service catalog provides a stable, owned entry point.
- The evidence index describes source, type, scope, version, freshness, access, and limitations.
- Naming conventions support searching by service, environment, component, alert, incident, and release.
- Recipients access evidence using their actual identities and permissions.
- Dashboards, metrics, logs, traces, and alerts have navigation guidance.
- Queries and diagnostic commands are tested, with clear scope and permissions.
- Runbooks separate read-only, approval-required, and mutating actions.
- Known errors and workarounds have statuses, owners, limits, and review dates.
- Recipients verify provenance, time ranges, freshness, sampling, and no-data states.
- Diagnostic workflows record observations, evidence, hypotheses, and confidence separately.
- Stop conditions, escalation routes, and context packages exist.
- Recipients find evidence independently without pre-sent links.
- Recipients complete self-diagnosis exercises within safe boundaries.
- Access gaps, broken links, stale content, and tooling dependencies have remediation.
- Recovery access and evidence stores have access paths if the primary region fails.
- Handover acceptance is recorded by the service owner/operations authority.
- The ORR stores exercise results, decisions, limitations, and remaining gaps.

Only when recipients can start from a service ID or symptom, independently find the right evidence, verify its source and timestamp, execute safe read-only steps, articulate what is known vs. unknown, and route the issue to the right owner with full context has the handover truly transferred operational capability—rather than merely delivering a bundle of documents.
