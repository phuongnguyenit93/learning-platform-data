# Reviewing Criteria When Product Goals or Conditions Change

## Learning Objectives

After this lesson, learners can:

- Explain why quality criteria must be reviewed when product goals, users, environments, or operational conditions change.
- Distinguish quality goals, quality requirements, acceptance criteria, SLIs, SLOs, alert thresholds, and release conditions.
- Recognize triggers for reviewing criteria, including business, architectural, data, load, dependency, security, and regulatory changes.
- Assess the impact of changes on quality attributes and stakeholders.
- Rewrite criteria to be measurable with clear context, measurement sources, evaluation windows, and pass/fail conditions.
- Resolve conflicts among quality goals and select justified trade-offs.
- Update test scope, data, environments, monitoring, and quality gates to align with new criteria.
- Manage versioning, approvals, exceptions, and traceability to ensure criteria remain aligned with the product.

## 1. Why Review Quality Criteria?

Within **VALIDATION_TESTING_STRATEGY**, quality criteria define how well a product must satisfy functional expectations and operational attributes. They provide the basis for test design, result evaluation, release decisions, and post-deployment quality tracking.

Criteria suitable at one stage may no longer fit when the product evolves. An application initially serving an internal team may expand to thousands of customers; an API once called only inside an internal network may become a partner interface; a simple payment flow may add multiple methods, currencies, and asynchronous processing. When goals or conditions shift, old quality thresholds may become too loose, too strict, or measure the wrong things users actually care about.

Without review, teams may continue testing under outdated assumptions. Pipelines stay green yet fail to guard new risks; SLOs fail to reflect current experience; test data no longer represents the new scale; or security criteria miss new access flows. Conversely, changing criteria arbitrarily after failing results compromises objectivity and lowers quality without transparent decisions.

Reviewing criteria is an intentional activity confirming whether current criteria still fit or require modification, addition, removal, or context-based tiering. This activity does not occur solely on a fixed schedule; it should trigger whenever changes arise that can shift quality expectations or risks.

Timely reviews help:

- Ensure tests measure what users and the business truly need.
- Detect new quality requirements before deploying changes.
- Avoid retaining outdated or infeasible thresholds.
- Clarify trade-offs among speed, reliability, security, cost, and scalability.
- Synchronize updates to tests, data, environments, monitoring, and release conditions.
- Record who approved changes and which risks were accepted.

## 2. Distinguishing Types of Quality Criteria and Goals

Before reviewing, understand precisely what is being adjusted. Organizations may use terms differently, so teams should align on definitions within the project.

| Concept | Meaning | Example |
|---|---|---|
| Quality goal | Broad outcome the product must achieve | Users can complete payments reliably during peak hours. |
| Quality requirement | Description of an attribute or condition the product must meet | The system must maintain availability and protect transactions from duplicate recording. |
| Acceptance criterion | Specific condition to accept a feature or change | When a payment callback arrives twice, only one successful transaction is recorded. |
| SLI (Service Level Indicator) | Metric measuring an aspect of service | Proportion of valid requests completing within the specified time. |
| SLO (Service Level Objective) | Quantitative target for an SLI over a defined window | 99.9% of in-scope requests complete within 500 ms over a 30-day window. |
| SLA (Service Level Agreement) | Agreed service commitment with consumers | Service levels and remedies per contract when unmet. |
| Alert threshold | Level triggering investigation or operational action | Error rate exceeds 1% for 10 minutes. |
| Quality / release gate | Condition required before advancing stages | No unresolved critical security defects remain outside approved process. |

Do not use these terms interchangeably. An SLI is the measurement, an SLO is the metric target, and an SLA is a contractual commitment to stakeholders. Feature acceptance criteria can be verified by test cases; operational SLOs require continuous measurement via appropriate telemetry.

### 2.1. Criteria Need Context

A number without scope and measurement conditions is rarely sufficient as a criterion. For instance, "response time under 500 ms" needs clarification:

- Which endpoint or journey is measured?
- Measured from client, gateway, or service?
- Using p50, p95, or p99?
- What are load, data size, and environment configuration?
- How long is the measurement window?
- How are errored or timed-out requests counted?
- Are warm-up, health checks, or internal traffic excluded?

Without context, two teams may report the exact same number while measuring two different phenomena.

## 3. Changes That Trigger a Review

Criteria reviews should trigger upon changes capable of affecting quality expectations or measurement methods. Not every minor change warrants revisiting all criteria; scope the review proportionately.

### 3.1. Changes in Product Goals and Strategy

- Product transitions from pilot to official operations.
- Expanding from internal users to external customers.
- Changing segments, markets, or revenue models.
- Adding core business journeys or new usage channels.
- Changing experience commitments or customer service levels.
- Increasing criticality of the system to organizational operations.

For example, an internal reporting tool that previously tolerated taking several minutes may need near-real-time response once placed on a live operations dashboard.

### 3.2. Changes in Users and Usage Patterns

- Significant growth in user count or tenant count.
- Adding user groups with different skills, devices, or accessibility needs.
- Shifts in read/write journey ratios.
- Seasonal or campaign-driven transaction spikes.
- Users beginning to use features in unanticipated ways.
- Changes in language, accessibility, or multi-device experience demands.

### 3.3. Changes in Architecture and Technology

- Splitting or merging services, moving to distributed architecture.
- Changing databases, caches, queues, runtimes, or deployment platforms.
- Moving from synchronous to asynchronous processing.
- Adding multi-region, autoscaling, or disaster recovery.
- Changing protocols, APIs, event schemas, or trust boundaries.
- Upgrading dependencies with behavioral, performance, or security shifts.

### 3.4. Changes in Data

- Growth in data size, growth rate, or variety.
- Adding new fields, states, relationships, or data types.
- Changing retention, deletion, anonymization, or sync policies.
- Data distributions or missingness differing from before.
- Adding sensitive data or new access control requirements.

### 3.5. Changes in Risk and External Context

- Emerging vulnerabilities, incidents, or attack patterns.
- Changes in regulations, standards, contracts, or audit requirements.
- Providers changing SLAs, APIs, quotas, or deployment regions.
- System adopted into more critical workflows.
- Increasing consequences of data loss, outages, or transaction errors.

### 3.6. Signals from Operations and Testing

- SLOs repeatedly missed or trending downward.
- Defects escaping testing despite current gates passing.
- Flaky tests or tests no longer representing live environments.
- Alerts generating excessive false alarms or missing critical incidents.
- Operational or resource costs exceeding budget.
- Users reporting poor quality even when technical metrics pass.

## 4. Identifying What Changed in the Product Context

Before modifying criteria, document the old and new contexts. Seeing a metric shift without understanding its cause can lead the team to adjust the wrong target.

### 4.1. Build a Context Summary

Record:

- Product goals before and after the change.
- Relevant user groups, tenants, markets, and journeys.
- Scale, frequency, and workload patterns.
- Architecture, dependencies, and deployment environments.
- Data, states, and business processes.
- Risks, regulations, and service commitments.
- Old assumptions that no longer hold.

### 4.2. Distinguish Signals from Root Causes

For example, p95 rising from 400 ms to 900 ms could stem from user growth, new queries, cache misses, database changes, slow dependencies, or a throttled load generator. Do not immediately relax the SLO to 1 second. First identify which change caused the symptom and whether user goals truly shifted.

### 4.3. Determine Blast Radius

List quality attributes, journeys, components, user groups, and environments potentially affected. Dependency maps, data analysis, incident history, traces, test coverage, and discussions with owners help map impacted areas.

Do not review one criterion in isolation from related criteria. For instance, increasing timeouts can improve request completion rate yet increase wait time, concurrent requests, and connection usage.

## 5. Reviewing by Quality Attributes

When goals or conditions change, examine which attributes are affected. Use the organization's product quality model or common attribute groups as a reference frame.

### 5.1. Functional Suitability

Review:

- New requirements or business rules.
- Expected outcomes and acceptance conditions.
- Edge cases, states, and permissions.
- Accuracy, completeness, and consistency of results.
- Compatibility with existing workflows.

Example: adding buy-now-pay-later introduces new states and acceptance conditions. Criteria must distinguish "request submitted", "authorized", "captured", and "reconciled".

### 5.2. Performance and Resource Efficiency

Review:

- Latency targets by journey and percentile.
- Successful throughput and concurrency.
- Data size, growth rate, and workload.
- CPU, memory, storage, network, and dependency limits.
- Background job processing times and backlogs.
- Resource budgets and cost per transaction.

Performance targets must reflect new expected loads. If transaction volumes multiply, an SLO designed for low load may no longer fit. Still, do not relax thresholds before evaluating architectural optimization or resource scaling.

### 5.3. Reliability and Recoverability

Review:

- Availability and allowable downtime.
- Error rates and detection times.
- RTO (Recovery Time Objective) and RPO (Recovery Point Objective) where applicable.
- Tolerance to dependency failures, retries, failover, and degradation.
- Recovery after deployments, restarts, or zone outages.
- Consistency and idempotency in transaction processing.

When a product shifts to serving continuous workflows, recovery and fault-tolerance criteria may grow more important. Add fault injection, backup/restore, or disaster recovery testing if in scope.

### 5.4. Security and Privacy

Review:

- Authentication, authorization, and tenant isolation.
- Management of secrets, tokens, keys, and certificates.
- Encryption in transit and at rest.
- Audit trails and traceability of sensitive operations.
- Personal data handling, retention periods, and deletion rights.
- Threat models, attack surfaces, and new dependencies.
- Security testing and vulnerability handling requirements.

Opening an API to external partners or customers shifts trust boundaries. Criteria previously relying on internal network boundaries may no longer suffice.

### 5.5. Compatibility and Interoperability

Review:

- API and schema versioning.
- Backward compatibility for older consumers.
- Supported browsers, operating systems, devices, and runtimes.
- Protocols, encodings, timezones, locales, and currencies.
- Interactions with third-party services and their limits.
- Behavior when multiple app versions run concurrently during rollouts.

### 5.6. Usability and Accessibility

Review:

- Task completion time from the user's perspective.
- Journey completion and abandonment rates.
- Clarity of messages, errors, and instructions.
- Support for keyboards, screen readers, contrast, and content structure.
- Behavior on new devices, screen sizes, and languages.
- New interaction steps or cognitive load demands.

Good backend metrics do not prove good user experience. When user groups or usage patterns shift, conduct appropriate user evaluations, usability tests, or accessibility tests.

### 5.7. Maintainability, Modifiability, and Deployability

Review:

- Ease of modifying and testing components.
- Observability and failure diagnosability.
- Build, test, and deployment durations.
- Rollback, migration, and version compatibility capabilities.
- Documentation quality, ownership, and configuration.
- Automation levels and pipeline reliability.

When architectures split into multiple services, criteria for diagnosability, contract testing, and recovery time may need updates.

## 6. Assessing Impact and Priority

Not every criterion needs updating when a product changes. Determine relevance and prioritize criteria at risk of drifting out of alignment.

### 6.1. Change – Attribute – Criterion Matrix

| Change | Potentially Affected Attributes | Criteria to Review |
|---|---|---|
| User base expansion | Performance, scalability, reliability | Latency, throughput, concurrency, error rate, capacity. |
| Exposing APIs externally | Security, compatibility, interoperability | AuthN/AuthZ, rate limits, schema compatibility, auditing. |
| Adding async processing | Reliability, correctness, observability | Queue lag, retries, idempotency, completion time, traces. |
| Database migration | Performance, data integrity, recoverability | Query latency, migration accuracy, backup/restore, consistency. |
| Adding new user groups | Usability, accessibility, compatibility | Accessibility, locale, permissions, journey completion rate. |
| Changing providers | Compatibility, reliability, security | Contracts, timeouts, quotas, failover, data handling. |
| Changing data regulations | Privacy, security, auditing | Consent, retention, deletion, access logging. |
| Multi-region expansion | Reliability, performance, consistency | Failover, replication lag, RTO/RPO, per-region latency. |

### 6.2. Scoring Impact

Assess across these dimensions:

- Degree of departure from old assumptions.
- Number of affected quality attributes.
- Criticality of impacted journeys and user groups.
- Likelihood of defects and consequence severity.
- Whether current measurement remains reliable.
- Difficulty of reversing or recovering.
- Relevant contractual or regulatory obligations.

Do not simply sum scores to automate decisions. A mandatory legal or security requirement may demand priority despite low incident probability. Severe risks require review by authorized persons.

### 6.3. Identifying What Stays Unchanged

Reviews must also identify which criteria remain valid. Do not alter a criterion merely because the product changed elsewhere. Explicitly marking "retained" with rationale prevents reviews from becoming arbitrary threshold changes.

## 7. Rewriting Criteria to Be Measurable

New criteria must be clear, verifiable, and tied to new product conditions. Good criteria avoid vague words like "fast", "stable", "user-friendly", or "safe" without operational definitions.

### 7.1. Components of a Criterion

A quantitative or qualitative criterion can include:

1. **Subject:** feature, journey, service, user group, or data.
2. **Attribute:** latency, availability, correctness, access control, usability, or recovery.
3. **Metric or evaluation method:** SLI, test case, checklist, audit, or user evaluation.
4. **Threshold / expected outcome:** limit, ratio, status, or pass condition.
5. **Operating conditions:** load, environment, configuration, data, version, and dependencies.
6. **Time window:** measurement point, duration, and frequency.
7. **Data source:** telemetry, test report, logs, traces, or surveys.
8. **Accountability:** owner, approver, and handling when unmet.

### 7.2. Criterion Statement Template

> Under **[environment and load]**, for **[journey or component]**, the system must achieve **[metric/threshold]** within **[measurement window]**, verified by **[measurement source/test]**; if unmet, **[action or decision]**.

Example:

> Under simulated peak hours with 300 order transactions per minute on a production-equivalent staging configuration, 95% of order confirmation requests must complete within 2 seconds, technical error rate must not exceed the approved threshold, and each idempotency request must create at most one order. Results are measured from the gateway and reconciled against final order records.

Numbers in the example illustrate phrasing only. Official thresholds must be agreed upon based on product goals, operational data, and system capacity.

### 7.3. Distinguishing Targets, Alert Thresholds, and Stop Thresholds

An operational criterion may have multiple levels:

- **Target:** level required under normal conditions.
- **Alert:** level indicating a trend needing investigation or action.
- **Stop / safety threshold:** level requiring halting tests or switching to incident response to prevent severe impact.
- **Release condition:** condition used to decide whether to advance stages.

Do not use one threshold for every purpose. For instance, alert thresholds can be more sensitive than release-blocking conditions; stress test stop thresholds must prioritize environment safety.

### 7.4. Defining Denominators and Measurement Scope

For ratios, define numerator and denominator. For example, "99.9% successful requests" must clarify which requests count and how client cancellations, retries, health checks, and internal requests are handled. For journey completion rates, the denominator could be started sessions or eligible users; the two formulas produce different numbers.

For durations, define start point, end point, and percentile. For availability, define how error time is calculated and which maintenance windows are excluded per agreement.

## 8. Resolving Conflicts Among Quality Goals

Quality attributes can conflict. Optimizing one criterion can worsen another.

Examples:

- Increasing retries boosts completion probability yet increases load and risks duplicate transactions.
- Increasing cache duration improves latency yet serves staler data.
- Increasing encryption or security checks increases CPU cost and latency.
- Increasing logging aids investigation yet increases storage, cost, and data exposure risk.
- Increasing availability via replicas complicates data consistency.
- Shortening timeouts frees resources faster yet raises error rates with slow dependencies.

### 8.1. Documenting Trade-offs

For each conflict, record:

- Which goal is prioritized and why.
- Which criteria may be affected.
- Maximum acceptable degradation.
- Mitigation measures or scope limits.
- Measurement method and owner responsible for monitoring.
- Conditions requiring decision re-evaluation.

### 8.2. Do Not Sacrifice Mandatory Requirements

Certain security, privacy, safety, or regulatory requirements cannot be unilaterally traded off for performance or cost savings. When conflicts arise, follow organizational review and approval workflows while identifying architectural or operational solutions.

### 8.3. Using Error Budgets Where Appropriate

In service operations, error budgets can help balance change velocity and reliability. Derived from SLOs and allowable shortfalls in a measurement window, a fast-burning budget signals teams to slow releases or prioritize reliability fixes. Follow organizational definitions and policies; do not apply this concept mechanically to every quality attribute or product type.

## 9. Translating New Criteria into Test Plans

Criteria are only valuable when turned into verifiable evidence. When criteria change, review test types, data, environments, tools, and execution schedules.

### 9.1. Updating the Criterion – Test Matrix

For each criterion:

- Identify related test cases, suites, or evaluations.
- Select appropriate test levels: unit, component, contract, integration, system, E2E, or non-functional.
- Determine required data, states, and dependencies.
- Choose representative environments and configurations.
- Define assertions, metrics, or evidence.
- Determine execution frequency and triggers.
- Specify owner and handling when unmet.

### 9.2. Adding Tests When New Criteria Emerge

For example, when a product adds multi-tenancy, authorization criteria must test data isolation across tenants. Previous single-tenant suites no longer suffice. Create data in at least two tenants, verify authorized access, and attempt rejected cross-tenant access.

### 9.3. Updating Tests When Measurement Methods Change

If an SLO shifts from average to p95, reports and CI gates must use the exact percentile. If measurement shifts from internal service to client, include network, gateway, and client processing. Do not directly compare old and new figures if measurement methods changed without explicitly noting the change.

### 9.4. Removing Obsolete Tests or Criteria

When a behavior is retired or a criterion loses meaning, trace dependent tests, dashboards, alerts, and documentation. Deleting a criterion without updating dependent tooling can create broken quality gates or inconsistent reports.

## 10. Updating Data, Environments, and Monitoring

Criteria changes often require updates beyond test code.

### 10.1. Test Data

Review:

- New data scale and distribution.
- User groups, states, and edge cases.
- Relationships and invariants across records.
- Historical data or data needed for migration testing.
- Synthetic/anonymized data and usage permission limits.

### 10.2. Environments

Review:

- Do configurations and capacity represent new targets?
- Are instance counts, quotas, databases, caches, and networks suitable?
- Do dependencies and sandboxes match target versions or behaviors?
- Can new loads, faults, regions, and states be simulated?
- Are dedicated environments needed for stress, security, or recovery testing?

### 10.3. Monitoring and Alerts

Review:

- Do metrics measure the exact new SLIs?
- Is segmentation sufficient by tenant, region, endpoint, or transaction type?
- Do alerts have appropriate thresholds and windows?
- Do logs and traces carry enough context without leaking sensitive data?
- Are dashboards available to compare against new baselines and targets?
- Do critical alerts have runbooks and owners?

### 10.4. CI/CD and Release Gates

If new criteria serve as release conditions, update quality gates and check handling for missing, flaky, blocked, or inconclusive results. Do not block releases based on unvalidated metrics or unstable tests without a handling process.

## 11. Managing Criterion Versioning and Approvals

Quality criteria are part of product requirements and governance mechanisms. Changes need history explaining why thresholds shifted and how far before/after results remain comparable.

### 11.1. Versioning Criteria

Each major change should record:

- Criterion ID or version.
- Previous and new content.
- Rationale and trigger signal.
- Applicable product scope, environment, and users.
- Effective date and transition period.
- Affected tests, metrics, dashboards, and documentation.
- Proposer, reviewer, and approver.

### 11.2. Assigning Responsibilities

Depending on the organization, roles may include:

- Product owner confirms goals and expected experience.
- Architect or technical owner assesses technical feasibility and trade-offs.
- QA / test lead defines testing methods and evidence.
- SRE / operations defines SLIs, SLOs, monitoring, and recoverability.
- Security / privacy owner assesses controls and data obligations.
- Compliance / legal or authorized roles review specialized requirements.

One person may hold multiple roles on small teams, yet approval and risk-acceptance accountability must remain clear.

### 11.3. Managing Exceptions

If new criteria cannot yet be satisfied, record:

- Which criteria are unmet and current evidence.
- Root cause and impact level.
- Temporary mitigation measures.
- Residual risk and impacted user scope.
- Authorized risk acceptor.
- Expiration, termination conditions, and remediation plan.

Exceptions should not become permanent unreviewed states. Set expiration dates or re-review triggers.

### 11.4. Preserving Historical Comparability

When changing measurement methods or thresholds, record the transition point. Where possible, run old and new methods in parallel briefly to understand differences. Do not stitch two metric series into one continuous trend if SLI definitions changed significantly.

## 12. End-to-End Example: Product Scaling from Internal to Multi-Customer

Suppose an order management system originally served 50 internal staff. The product expands into a multi-customer SaaS where each customer has an isolated tenant, higher transaction volumes, and partner APIs.

### 12.1. Old Criteria

- Tested with only a single tenant.
- Average API latency under 1 second in a small test environment.
- Staff logged in via internal network.
- Database backed up on schedule without periodic restore drills.
- Some admin actions executed using shared accounts.

These criteria suited an internal tool, yet fall short for multi-customer SaaS.

### 12.2. Context Changes

- Added external tenants and users.
- Higher request counts and data volumes.
- APIs exposed to partners.
- Stricter data isolation and audit requirements.
- System requires continuous operations and service commitments.
- Multiple client versions may coexist concurrently.

### 12.3. Criteria Requiring Review

| Attribute | Old Criterion | Update Direction |
|---|---|---|
| Performance | Average under 1 second on light load | Define SLIs by endpoint/journey, p95/p99, and multi-tenant workload. |
| Capacity | No clear target | Define successful throughput, concurrency, and peak-hour capacity. |
| Security | Internal network login | Verify auth, authorization, tenant isolation, tokens, and partner APIs. |
| Compatibility | Single internal client | Support API/client versions per policy and verify backward compatibility. |
| Reliability | Scheduled backups | Define RTO/RPO, test restores and failover per service tier. |
| Observability | Basic application logs | Add correlation IDs, per-tenant/endpoint metrics, traces, and audits. |
| Usability | Trained staff | Evaluate onboarding, error messaging, accessibility, and customer journeys. |

### 12.4. Translating into a Test Plan

- Authorization testing across multiple tenants, verifying cross-tenant access is denied.
- Contract tests for partner APIs and older clients.
- Load/capacity tests with representative tenant distribution and workloads.
- Migration, large-data, and reconciliation tests.
- Backup/restore and failover tests against recovery targets.
- Security tests for public APIs, tokens, and audits.
- Usability/accessibility tests with target user groups.
- Verification of dashboards, alerts, and runbooks prior to release.

### 12.5. Managing the Transition

The team does not need to change every criterion in one day. Define phases: pre-beta, pre-customer expansion, and pre-SLA commitment. Each phase has mandatory criteria, approved exceptions, and residual risks. Once live traffic grows, compare workload assumptions against telemetry and adjust criteria if needed.

## 13. Another Example: Changing Operating Conditions of an API

Suppose a lookup API previously received only a few internal calls per second. Now external partners call the API with variable traffic and may send malformed or duplicate requests.

The review must examine:

- **Performance**: add p95/p99 targets per endpoint, throughput, and rate limits.
- **Security**: client authentication, scopes, quotas, abuse protection, and auditing.
- **Compatibility**: versioning, schemas, error codes, and deprecation policy.
- **Reliability**: timeouts, circuit breakers, retries, and behavior when dependencies fail.
- **Observability**: per-client metrics, correlation IDs, and distinguishing partner errors from service errors.
- **Data**: input validation checks, payload sizes, and sensitive information.
- **Operations**: runbooks, alerts, quotas, and mechanisms to block clients during incidents.

A criterion like "API responds under 500 ms" is insufficient. Specify load conditions, request types, error rates, client limits, and behavior when quotas are exceeded.

## 14. Common Mistakes

- **Keeping old criteria out of habit**: new context renders thresholds unsuitable. Review against change triggers.
- **Relaxing thresholds just to pass**: undermines objectivity. Analyze root causes and approve changes before re-evaluating.
- **Changing only a single number**: ignores scope, measurement windows, and denominators. Define measurement completely.
- **Focusing solely on performance**: misses security, reliability, usability, and recoverability. Review all relevant attributes.
- **Setting infeasible criteria**: thresholds disconnected from needs or capacity. Ground in data, experiments, and documented trade-offs.
- **Failing to update tests and monitoring**: new criteria lack evidence. Update tests, metrics, dashboards, and alerts together.
- **Mixing old and new metrics**: shifted measurement methods make trends non-comparable. Version SLIs and transition points.
- **Confusing SLI, SLO, and SLA**: leads to misunderstanding commitments and measurement. Align on terminology.
- **Ignoring rare or new user groups**: criteria reflect only common users. Identify target populations and journeys.
- **No owner**: criteria go stale or exceptions linger. Assign accountability and review deadlines.
- **Hiding residual risks**: release decisions lack context. Record unmet portions and acceptors.
- **Over-broad reviews for tiny changes**: creates unnecessary overhead. Scope by blast radius and risk.

## 15. Quality Criteria Review Record

Every significant review should leave a traceable record.

| Field | Content to Record |
|---|---|
| Review ID | Ticket ID, change request, or review version. |
| Trigger | Event or change that triggered the review. |
| Old / new context | Goals, users, workload, architecture, and operating conditions. |
| Affected criteria | IDs and current contents of existing criteria. |
| Decision | Retain, modify, add, replace, or retire. |
| New criteria | Scope, metrics, thresholds, measurement windows, and evidence sources. |
| Trade-offs | Prioritized attributes and accepted impacts. |
| Affected tests / monitoring | Test cases, suites, SLIs, dashboards, alerts, and quality gates. |
| Residual risks | Unmet, unmeasured, or unverifiable parts. |
| Approvals | Proposer, reviewers, owners, and risk acceptor. |
| Effective date | Effective date, transition period, and next review date. |

Records can be brief for small changes. For shifts in product goals, security, data, or service commitments, provide enough detail for reviewers to understand rationale and impact.

## 16. Process for Reviewing Criteria When Conditions Change

Teams can follow this sequence:

1. **Identify trigger**: record changes in goals, users, workload, architecture, data, dependencies, risks, or regulations.
2. **Describe new context**: compare old assumptions with current conditions; separate signals from causes.
3. **Map blast radius**: identify affected journeys, components, user groups, and quality attributes.
4. **Review current criteria**: evaluate whether criteria remain fit, too loose, too strict, unmeasurable, or missing scope.
5. **Assess trade-offs and priorities**: weigh impact, likelihood, mandatory obligations, and residual risks.
6. **Write updated criteria**: specify subject, metrics, thresholds, conditions, measurement windows, and evidence sources.
7. **Update test plan**: add or revise tests, data, environments, tools, and run schedules.
8. **Update monitoring and quality gates**: adjust SLIs, SLOs, alerts, dashboards, and release conditions.
9. **Review and approve**: consult relevant owners, record decisions, and manage exceptions.
10. **Monitor post-change**: compare live results, validate assumptions, and schedule the next review.

## 17. Self-Check

Before locking a reviewed set of criteria, ask:

- Is there a concrete trigger for this review?
- Have new product goals, user groups, and operating conditions been described?
- Which old assumptions no longer hold?
- Which quality attributes are directly or indirectly impacted?
- Do current criteria still measure what users and the business truly need?
- Are metrics, denominators, thresholds, measurement windows, and evidence sources clear?
- Have conflicts and trade-offs been documented and approved with proper authority?
- Have tests, data, environments, monitoring, and quality gates been updated in sync?
- Are old and new metrics comparable, or should a measurement version boundary be marked?
- Do exceptions have owners, deadlines, and remediation plans?
- Are unverified risks disclosed prior to release decisions?

## Conclusion

Quality criteria must reflect the product's actual goals and operating conditions. When users, workloads, architecture, data, dependencies, risks, or external obligations change, teams must revisit assumptions and identify which quality attributes are affected. Updated criteria need clear scope, metrics, thresholds, measurement conditions, and evidence sources, alongside handling trade-offs, updating tests and monitoring, versioning, and transparent approvals. Traceable reviews keep testing focused on protecting what matters and keep quality decisions aligned with new contexts.
