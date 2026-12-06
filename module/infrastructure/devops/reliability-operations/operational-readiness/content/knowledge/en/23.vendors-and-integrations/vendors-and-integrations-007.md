# Evaluating Alternatives, Migrations, or Dependency Reduction

A service can run stably for long periods while remaining overly dependent on a single vendor, API, platform, or partner. Risks often surface only when the vendor raises prices, tightens quotas, deprecates features, alters contracts, suffers prolonged outages, or no longer satisfies security and compliance requirements. Switching elsewhere at that point can take months because data is hard to export, APIs are tightly coupled to product specifics, operational knowledge sits with a single team, or contracts fail to guarantee exit rights.

Within `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, evaluating alternatives and reducing dependency supports long-term service sustainability. Teams must understand which dependencies are critical, where lock-in risks reside, whether viable alternatives exist, what migration costs and risks apply, and whether the service can continue operating during transitions. Operational Readiness Review (ORR) must evaluate the status quo, alternatives, migration plans, and exit readiness when needed.

Not every dependency warrants replacement or multi-vendor complexity. A managed service can significantly reduce operational burden and remain the optimal choice if risks are understood, contracts are sound, data is exportable, and continuity plans exist. The objective is choosing deliberate, manageable dependency levels aligned with service risk.

## 1. Distinguishing replacement, migration, and dependency reduction

Three approaches serve distinct goals:

| Approach | Meaning | Example |
|---|---|---|
| Replace | Switch to a different product, platform, or provider | Switching payment gateway A to gateway B |
| Migrate | Move workloads, data, or functions to a new target | Moving a managed database to another database platform |
| Reduce dependency | Lower coupling, usage scope, or outage impact | Introducing adapters, caches, queues, export pipelines, or canonical data |

These approaches can be combined. A team might first reduce coupling via adapters and data normalization, migrate a subset of workloads, and eventually replace the vendor entirely.

### Decisions available

- Retain the current provider and strengthen support terms.
- Reduce reliance on vendor-specific features or APIs.
- Introduce a portability layer or adapter.
- Shift a specific workload/tenant/region to another option.
- Use multiple providers for separable functions.
- Transition to self-hosted or open-source solutions.
- Re-architect to eliminate the dependency altogether.
- Keep the dependency while preparing and rehearsing an exit plan.

Never assume multi-vendor is always superior. Multiple providers increase cost, complexity, security surface area, and operational procedures. Decisions must reflect actual failure modes, blast radius, and execution capacity.

## 2. Building a dependency and coupling inventory

You cannot reduce dependencies without knowing where the service relies on them. The inventory must span both runtime and operational dependencies.

Examples:

- Cloud compute, storage, databases, networks, DNS, and load balancers.
- Identity providers, secrets platforms, KMS, and certificate authorities.
- Observability, logging, tracing, alerting, and paging.
- Message brokers, event streaming, schedulers, and workflow engines.
- Payment, email, SMS, fraud, shipping, and tax providers.
- SaaS CRM, ticketing, analytics, feature flags, and search.
- CI/CD, artifact registries, code signing, and source control.
- Data exchanges, partner APIs, and managed file transfers.

Each record should capture:

- Dependency name, product type, and provider.
- Consuming services, functions, teams, and business journeys.
- Internal accountable owner and technical contacts.
- Account/tenant/region/product plan reference.
- Active APIs, SDKs, protocols, schemas, and versions.
- Data classification and granted access rights.
- Availability, latency, quota, rate limit, and support assumptions.
- Contract terms, renewals, termination, and data export clauses.
- Failure modes, blast radius, and active fallbacks.
- Replacement difficulty and estimated exit duration.
- Last assessment date and updater.

### Distinguishing direct and indirect dependencies

Direct dependencies are components called or operated directly by the service. Indirect dependencies can originate from SDKs, sub-services, cloud platforms, infrastructure providers, or upstream integrations. For instance, a service calls a SaaS API, which in turn relies on another cloud region, identity provider, or payment processor.

When assessing concentration risk, review disclosed subprocessors/subcontractors in contracts or architecture documents. Two direct vendors sharing the same cloud region still share a common failure domain.

### Distinguishing critical dependencies from ubiquitous dependencies

A library used by many services is not necessarily high risk if it is trivial to swap out. Conversely, a small API may be the sole gatekeeper for authentication, payments, or artifact signing. Assess by impact and substitutability rather than lines of code or integration count.

## 3. Assessing criticality and concentration risk

Criticality reflects the consequences if a dependency becomes unavailable or unusable. Concentration risk arises when multiple functions or services rely on the same provider, account, region, control plane, or technology.

### Assessment dimensions

- **Business criticality:** whether the dependency sits on a core journey.
- **Availability impact:** whether failure halts the service completely or degrades partially.
- **Data impact:** risks of data loss, corruption, exposure, or unexportability.
- **Security/privilege:** whether the dependency holds broad privileges, keys, or sensitive data.
- **Substitutability:** whether equivalent, verified alternatives exist.
- **Portability:** whether workloads and data can migrate within acceptable timelines.
- **Concentration:** how many services, regions, or business processes rely on it.
- **Recovery time:** realistic duration to fail over or recover.
- **Commercial risk:** pricing, quotas, contracts, renewals, and support entitlements.
- **Operational burden:** whether the team holds the skills, on-call coverage, and tooling to run alternatives.

### Illustrative risk matrix

| Level | Characteristics | Response direction |
|---|---|---|
| Critical | Single point of failure for core journeys; hard-to-export data; no fallback; long replacement time | Requires risk owner, continuity plan, exit strategy, and periodic verification |
| High | Multiple services depend on it; major outage impact; replaceable but costly | Evaluate alternatives, reduce coupling, and test portability |
| Medium | Workarounds or alternatives exist with moderate effort | Maintain inventory, contract reviews, and trigger-based transition plans |
| Low | Limited impact, easy data export, abundant alternatives | Monitor changes; avoid introducing unnecessary coupling |

This matrix is only a reference framework. Service owners and risk owners must define criteria, thresholds, and timelines suited to service obligations.

### Identifying shared failure domains

Draw a dependency graph highlighting:

- Shared providers, accounts, and tenants.
- Regions, availability zones, and control planes.
- Network paths, DNS, identity, and certificate authorities.
- Billing/quota boundaries.
- Data planes and management planes.
- Support organizations and escalation channels.

Two differently named providers may still share underlying infrastructure or subprocessors. Never treat them as independent without verifying failure domains.

## 4. Identifying drivers for replacement or dependency reduction

A transition decision should start with the problem to solve rather than a shiny new product name.

Common triggers include:

- Availability or support failing SLOs/RTOs.
- Unanticipated price, egress fee, license, or quota increases.
- Vendor changes to APIs, pricing, contracts, or product roadmaps.
- Deprecation or end-of-support for critical features.
- Changing data residency, privacy, compliance, or security requirements.
- Repeated incidents traced to a shared dependency.
- Inability to export data or restore independently.
- Vendor failing support entitlements or incident communication.
- Organizational need to reduce concentration risk or single-region reliance.
- Technology strategy requiring portability or standardization.

### Distinguishing symptoms from root causes

A single outage does not automatically prove a vendor must be replaced. Inspect whether the root cause stems from:

- Provider failure.
- Customer-managed configuration or quotas.
- Poorly tuned retries/timeouts/circuit breakers.
- Internal network paths or identity integrations.
- Misuse of API semantics.
- Missing capacity or fallbacks.
- Contract/support tier mismatched with criticality.

If the flaw lies in how the service integrates, switching vendors may simply carry the same bugs to a new platform. Before replacing, confirm which change actually reduces risk.

## 5. Defining evaluation requirements and criteria

Draft requirements before comparing products. Separate mandatory (`must-have`), important (`should-have`), and optional (`nice-to-have`) criteria.

### Criteria categories

| Category | Evaluation questions |
|---|---|
| Functional fit | Does it support required business logic, APIs, workflows, and semantics? |
| Compatibility | Is it compatible with current schemas, protocols, SDKs, clients, and integrations? |
| Availability/resilience | Does it offer multi-zone/region, failover, maintenance, and status transparency? |
| Performance/capacity | Do latency, throughput, concurrency, quotas, and burst capacity meet demand? |
| Data portability | Does it support complete exports, open formats, metadata, history, and deletion proof? |
| Security | How are IAM, encryption, key ownership, auditing, vulnerability response, and tenant isolation handled? |
| Compliance/privacy | Do data residency, retention, subprocessors, DPAs, and audit reports align? |
| Operability | Are monitoring, alerts, runbooks, backups, restores, support, and troubleshooting sufficient? |
| Migration effort | Can it run in parallel, migrate by cohort, and roll back? |
| Commercial | What are pricing, egress, licensing, support tiers, renewals, and termination terms? |
| Vendor viability | How stable are the roadmap, finances/operations, and support quality? |
| Exitability | Can we exit within acceptable time and cost bounds? |

### Must-haves before scoring

An option failing mandatory requirements in security, compliance, data residency, integrity, or recoverability must be disqualified or obtain an authorized exception. Never let a high weighted score mask an unmet mandatory requirement.

### Weighted scorecard

Score options on a 1–5 scale and apply weights:

~~~text
weighted_score = sum(criteria_score * criteria_weight)
~~~

Illustrative example:

| Criteria | Weight | Provider A | Provider B |
|---|---:|---:|---:|
| Functional fit | 20% | 5 | 4 |
| Availability/resilience | 20% | 4 | 4 |
| Data portability | 15% | 2 | 5 |
| Security/compliance | 15% | 4 | 4 |
| Operability/support | 10% | 5 | 3 |
| Migration effort | 10% | 5 | 3 |
| TCO | 10% | 3 | 4 |

Scores do not replace qualitative review. Document assumptions, evidence sources, confidence levels, and scoring rationale. Sensitivity analysis can reveal how rankings shift if weights or costs change.

## 6. Evaluating alternatives

Evaluate candidate vendors using a repeatable process against the same workloads and criteria as the incumbent.

### Technical capability checks

- API coverage and feature parity.
- Protocols, SDKs, schemas, and versioning.
- Regional p50/p95/p99 latency.
- Throughput, concurrency, bursts, and quotas.
- Retry semantics, idempotency, and ordering.
- Transaction/consistency models.
- Backups, restores, exports, and retention.
- Multi-region, failover, and recovery objectives.
- Rate limits, pagination, webhooks, and event delivery.
- Audit logs, tracing, and diagnostic granularity.

### Security and compliance checks

- Authentication, federation, and workload identity.
- Authorization granularity and least privilege.
- Encryption at rest/in transit and key ownership.
- Tenant isolation and privileged access controls.
- Vulnerability disclosure and patch cadence.
- Security incident notification commitments.
- Audit log export and retention.
- Data residency, deletion, and subprocessors.
- DPAs, audit reports/certifications, and notification duties.
- Credential revocation and contract termination workflows.

### Operations and support checks

- Support hours and severity response targets.
- Emergency contacts and escalation managers.
- Maintenance notices and incident status transparency.
- RCA/post-incident reports.
- Observability integrations.
- Self-service diagnostics and support portals.
- Backup/restore responsibilities.
- Change/deprecation notice practices.
- Sandbox/test environments.
- Ability to drill failover and exports.

### Proof of concept (PoC)

PoCs must validate representative production scenarios:

- Core business flows.
- Peak loads and bursts.
- Dependency timeouts and rate limits.
- Retries and duplicate deliveries.
- Data and metadata export/import.
- Failover or region outages.
- Credential rotation.
- Audit/log retrieval.
- Support case or incident drills where feasible.

A PoC is more than a vendor-led happy-path demo. Teams must run tests independently and preserve configs, datasets, workloads, metrics, and results for fair comparison.

## 7. Understanding lock-in and exitability

Vendor lock-in spans more than APIs—it arises across data, tooling, skills, contracts, and operational workflows.

### Forms of lock-in

- **API/feature lock-in:** relying on proprietary capabilities lacking equivalents.
- **Data lock-in:** proprietary data formats, hard exports, or stripped metadata.
- **Workflow lock-in:** business logic embedded in vendor workflows, rule engines, or proprietary automation.
- **Identity lock-in:** users, roles, tokens, or federation tied to proprietary identity systems.
- **Operational lock-in:** alerts, backups, restores, and incident response operable only through the vendor console.
- **Network lock-in:** egress charges, private links, IP allowlists, or topologies making data movement costly.
- **Commercial lock-in:** minimum commitments, renewals, termination penalties, or data retrieval fees.
- **Skill lock-in:** reliance on niche vendor-specific expertise or certifications held by few staff.

### Exitability

Exitability is the ability to leave a dependency under predictable conditions: data is exportable, workloads can run elsewhere, permissions and contracts can terminate cleanly, and the team holds skills to operate the target.

Assess:

- Can data be exported completely and on schedule?
- Do exports preserve metadata, audit history, relationships, and schemas?
- Are exports throttled, charged, or time-boxed?
- Can checksums and completeness be verified?
- Can the application run without proprietary APIs?
- Can identities, keys, certificates, and roles migrate?
- Can services remain online throughout the transition?
- Can vendor-stored data be deleted with verifiable confirmation?
- Do contracts grant sufficient transition assistance windows?

### Exit plans must be tested

A contract clause allowing data export does not prove exitability. Perform sample exports, restore them into an independent environment, inspect metadata, and measure time and cost. For critical dependencies, rehearse exits or migrations periodically.

## 8. Architectural strategies to reduce coupling

Reducing coupling eases provider replacement, though generic abstractions must never obscure meaningful behavioral differences.

### Adapters or anti-corruption layers

Place a stable internal interface between domain services and vendor APIs. Adapters translate vendor models, errors, retries, and semantics into internal contracts.

~~~mermaid
flowchart LR
    A[Domain Service] --> B[Internal Port / Contract]
    B --> C[Provider Adapter]
    B --> D[Alternative Adapter]
    C --> E[Provider A API]
    D --> F[Provider B API]
    G[Canonical Domain Model] --> B
~~~

When switching providers, teams swap adapters or deploy a second adapter while domain logic stays insulated from vendor SDKs and object models.

### What adapters should normalize

- Request/response models.
- Error categories and retryability.
- Timeouts and cancellation.
- Idempotency keys.
- Rate limits and `Retry-After`.
- Pagination and cursors.
- Event/webhook schemas.
- Status mappings.
- Correlation IDs and audit metadata.
- Capability differences.

Never pretend all providers share identical semantics. If Provider B lacks a feature, the internal contract must surface that capability difference explicitly rather than silently ignoring it.

### Avoiding over-abstraction

Overly generic interfaces hide vital capabilities or spawn sprawling config branches. Standardize what truly needs stability while exposing controlled capability-specific extensions.

### Reducing data coupling

- Use canonical domain models or internal schemas.
- Avoid persisting raw vendor objects as domain sources of truth.
- Store provider references alongside internal business IDs.
- Maintain periodic export pipelines.
- Normalize timestamps, currencies, statuses, and identifiers.
- Track schema mappings and versions.
- Retain independent audit and event histories where required.

## 9. Dependency reduction strategies before switching vendors

Several improvements shrink blast radius without immediate full migration.

### Caching or local read models

Caches or local read models reduce vendor call volume and sustain reads during brief outages. Define freshness, invalidation, stale-read behavior, and rebuild sources.

Never treat caches as transactional sources of truth when strong consistency is mandatory.

### Queueing and asynchronous processing

Queues absorb requests during temporary vendor outages and drain once the dependency recovers. Enforce durable storage, retention, idempotency, backpressure, dead-letter handling, and reconciliation.

Never enqueue unbounded work without surfacing pending statuses and processing deadlines.

### Circuit breakers, timeouts, and bulkheads

- Timeouts bound waiting on dependencies.
- Circuit breakers halt repeated calls to failing dependencies.
- Bulkheads isolate pools/threads/queues so one integration cannot starve the entire service.
- Rate limits protect both the service and the provider.

These mechanisms cushion vendor failures without providing a true replacement. Verify recovery behavior and circuit re-closing dynamics.

### Narrowing feature scope

When auxiliary features depend on a vendor, disable or degrade them to protect core journeys. Feature flags require owners, expirations, and restoration procedures.

### Periodic exports and snapshots

Regularly export required data, configs, metadata, and audits into organization-controlled storage. Verify checksums, retention, access permissions, and importability. Snapshots do not replace full backup/restore tests.

## 10. Selecting a replacement model

### Single provider with exit plan

Appropriate when the incumbent meets requirements, multi-provider overhead is excessive, and risk is managed via portability, backups, contracts, and rehearsals.

### Active-passive providers

One provider handles live traffic while a secondary stays on standby. Requires data synchronization, readiness checks, quotas, credentials, and tested traffic switching. Untested standbys rarely function as reliable fallbacks.

### Active-active or multi-provider

Reduces single-vendor reliance at the cost of higher complexity in consistency, routing, conflict resolution, billing, support, and incident coordination. Adopt only when workloads and semantics truly support it.

### Self-hosted or open-source

Reduces commercial lock-in and increases data control, shifting responsibility for patching, scaling, backups, upgrades, security, on-call, and capacity onto the organization. Account for full operational cost and required skills.

### Eliminating the dependency

If a capability is obsolete or replaceable by simple internal logic, removing it may be the strongest risk reduction. Audit hidden consumers, reports, audits, and contracts before decommissioning.

## 11. Planning phased migrations

Break major migrations into observable, controllable, and haltable phases. Avoid big-bang cutovers whenever traffic can be segmented by tenant, workload, data domain, or cohort.

### Phase 1: Discover and baseline

- Inventory all consumers, APIs, data flows, and scheduled jobs.
- Measure current volume, latency, errors, quotas, and costs.
- Document API, retry, idempotency, and ordering semantics.
- Identify data owners, retention, and export formats.
- Uncover hidden integrations in reports, automation, and support workflows.

### Phase 2: Prepare target

- Provision accounts, networking, identity, encryption, and access controls.
- Build schemas, mappings, and adapters.
- Set up monitoring, logging, alerting, and backups.
- Verify quotas, capacity, support plans, and incident contacts.
- Complete security/compliance reviews.

### Phase 3: Migrate data/config

- Export from the source system.
- Validate completeness, checksums, and metadata.
- Import into the target system.
- Sync deltas throughout parallel runs.
- Reconcile record counts, business totals, and relationships.
- Verify retention, audit, and deletion requirements.

### Phase 4: Dual-run or shadow

Run the target in parallel to compare outputs, preferring read-only/shadow modes where feasible. If dual-writing is unavoidable, enforce idempotency, conflict policies, a single source of truth, and partial-success handling. Dual-writing alone never guarantees consistency.

### Phase 5: Canary cutover

Migrate a small tenant, request, or workload cohort. Monitor SLIs, data correctness, errors, latency, quotas, and costs. Expand cohorts stepwise only as gates pass.

### Phase 6: Full cutover

- Enforce planned change freezes.
- Finalize delta syncs and checkpoints.
- Switch authoritative writers/traffic per plan.
- Verify end-to-end business journeys.
- Observe through a defined stability window.
- Preserve rollback options within defined boundaries.

### Phase 7: Decommission

- Confirm zero remaining consumers.
- Complete final data and evidence exports.
- Revoke legacy credentials and integrations.
- Delete resources subject to retention/legal holds.
- Obtain deletion confirmation if contracted.
- Close contracts/licenses and update inventories.

## 12. Migrating data and ensuring correctness

Data migration is often the hardest part of vendor transitions. Distinguish snapshots, deltas, event replays, and reconciliation.

### Defining data scope

- Active business records.
- Historical records and audit trails.
- Metadata, relationships, and attachments.
- User/tenant identity mappings.
- Configurations, rules, and workflows.
- Event history, webhook states, and cursors.
- Retention, legal holds, and deletion markers.

### Migration methods

| Method | When suitable | Risks to control |
|---|---|---|
| Full export/import | Moderate datasets or permitted maintenance windows | Downtime duration, snapshot consistency |
| Snapshot + delta | Large datasets requiring minimal downtime | Delta ordering, duplicates, and checkpoints |
| Change data capture | Continuous change synchronization | Schema evolution, lag, and replay semantics |
| Event replay | Complete, deterministic event logs | Ordering, side effects, and version compatibility |
| API pagination | Vendor exposes export APIs | Rate limits, cursor expirations, and missing pages |
| File/object transfer | Large binary/file stores | Checksums, manifests, metadata, and partial transfers |

### Data reconciliation

Never check only total record counts. Verify:

- Counts by tenant, record type, and time range.
- File or batch checksums/digests.
- Foreign keys/relationships and orphan records.
- Business totals such as amounts, quantities, and statuses.
- Duplicates and missing IDs.
- Timestamps/timezones and ordering.
- Encoding, locales, currencies, and decimal precision.
- Deleted/archived/legal-hold records.
- Audit history and actor attribution.

### Authoritative data cutover

Only one system should act as the authoritative writer for a domain at any time unless conflict resolution is explicitly engineered. Record the legacy freeze timestamp, final watermark, writer switch moment, and new authoritative source post-cutover.

## 13. Security and identity during transitions

Switching vendors alters identity providers, trust boundaries, encryption keys, network allowlists, and data storage locations.

Checklist:

- Map identities between source and target systems.
- Create least-privilege roles/service accounts.
- Prefer federation/workload identity where supported.
- Store secrets in a secret manager.
- Rotate/revoke credentials post-cutover.
- Migrate encryption keys under clear ownership.
- Verify certificates, mTLS, and trust stores.
- Verify audit logging and event retention.
- Check data residency, subprocessors, and DPAs.
- Verify deletion, export, and legal hold mechanisms.

Never blindly copy legacy admin permissions to the new provider. Use migration as an opportunity to audit and tighten privileges.

## 14. Cutover, rollback, and reversibility

Migrations need stop and rollback plans, yet rolling back is rarely trivial once the target accepts live writes or side effects.

### Cutover strategies

- DNS/endpoint switching.
- Load balancer weighting.
- Tenant-by-tenant migration.
- Feature flags or cohort routing.
- Queue consumer switching.
- Database writer switching.
- Strangler pattern, migrating individual APIs/operations gradually.

### Stop conditions

Predefine triggers:

- Error rates or latency breaching thresholds.
- Declining business transaction success.
- Data reconciliation mismatches.
- Rising duplicate or partial side effects.
- Insufficient quotas or capacity.
- Security/authentication failures.
- Unresponsive vendor/target support.
- Unreliable monitoring or auditing.

### Questions rollback must answer

- Can traffic route back to the legacy provider?
- Does the legacy provider still hold the latest data?
- Did writes occur exclusively on the new target?
- Can deltas be reverse-synced or replayed?
- Are legacy credentials and endpoints still active?
- Can rollback execute without duplicating side effects?
- Who holds rollback authority and what is the rollback window?

Once the target accepts writes, rollback may require data reconciliation or forward-fixes rather than flipping an endpoint toggle. Explicitly document rollback boundaries and the point of no return.

### Rollback rehearsal

Test shifting one cohort to the target and back in a test environment or game day. Verify data deltas, identities, endpoints, queues, alerts, and business outcomes. If rollback is infeasible, prepare forward-fix procedures and obtain formal risk acceptance.

## 15. Evaluating total cost of ownership (TCO)

Sticker prices omit major lifecycle costs. Compare ongoing current spend, migration costs, and post-migration operating costs.

Cost components:

- Subscriptions/licenses and minimum commitments.
- Compute, storage, requests, transactions, and data egress.
- Private network connectivity and cross-region transfers.
- Support tiers, technical account managers, and premium services.
- Observability, log retention, and audit exports.
- Backups, restores, DR, and test environments.
- Migration tooling, consulting, and professional services.
- Engineering hours, training, and on-call coverage.
- Compliance, security assessments, and legal reviews.
- Parallel-run/dual-run and temporary infrastructure.
- Contract termination, data retrieval, and deletion fees.
- Opportunity cost and downtime exposure.

### Multi-year comparison

Model TCO over an appropriate horizon, such as 3 years or the contract term. State assumptions on volume growth, traffic, storage retention, currency, discounts, inflation, and exit costs. Evaluate low/base/high scenarios rather than a single point estimate.

### Hidden costs

- Egress fees when extracting data.
- Extra API calls generated by retries or pagination.
- After-hours support fees.
- Quota ceilings forcing higher-tier plans.
- Running dual providers throughout migration.
- Operating self-hosted platforms internally.
- Switching costs again if the new option introduces similar lock-in.

Never choose a lower-priced option if it elevates data risk, cuts essential support, or creates unsustainable on-call toil.

## 16. Contracts, data rights, and exit clauses

Before signing or renewing, review:

- Term, renewals, notice periods, and termination fees.
- Data ownership and export rights.
- Export formats, APIs, rate limits, and fees.
- Migration/transition assistance windows.
- Post-termination data retention.
- Deletion certification and backup expiration.
- Audit logs, evidence, and legal holds.
- Subprocessors and change notification rights.
- SLAs, support response targets, and service credits.
- Security incident notifications.
- Liability, indemnity, and governing jurisdiction.
- Post-termination API/SDK access rights.

Legal, procurement, security, and data owners must review terms per organizational policy. Engineering supplies realistic specs for export formats, volumes, timeframes, metadata, and deletion verification.

### Exit clauses must be technically feasible

A contract granting export rights without specifying formats, timeframes, rate limits, or assistance may fail when you actually need to leave. Embed exitability requirements early in procurement and validate them during PoCs.

## 17. Post-transition operations

A new option is ready only when operations teams can support it in production.

Before cutover, verify:

- Service catalog and dependency inventory are updated.
- Owners and on-call schedules are clear.
- Dashboards, alerts, tracing, and logs are live.
- SLIs/SLOs and error budgets are updated.
- Runbooks cover timeouts, quotas, outages, failover, and support.
- Backups/restores and retention are tested.
- Vendor contacts and support entitlements work.
- Security/IAM, secret rotation, and auditing are configured.
- Capacity, autoscaling, and quotas are measured.
- Cost monitoring and budget alerts have owners.
- Incident simulations and handoffs are complete.

Never treat HTTP 200 responses in staging as operational readiness. Validate failure modes, after-hours support, and recovery.

## 18. Monitoring and triggers to re-evaluate dependencies

Dependency risks shift as vendors alter pricing, APIs, contracts, ownership, regions, support tiers, or security posture. Define reassessment triggers.

Triggers:

- Repeated SLO breaches or major incidents.
- Vendor changes to pricing, quotas, or contracts.
- Deprecated API/SDK versions.
- Unmet support responses.
- Security advisories or breaches.
- Failed data export/restore tests.
- Rising concentration from adding services/regions.
- Budget overruns or surging egress costs.
- M&A, subprocessor changes, or data residency shifts.
- Approaching exit clause or entitlement expirations.

Suggested metrics:

| Metric | Meaning |
|---|---|
| Dependency availability contribution | Share of downtime attributable to the dependency |
| Incident count by provider | Incidents grouped by vendor/provider |
| Dependency error/latency | Errors and latency per integration |
| Quota utilization | Usage relative to limits |
| Cost per business transaction | Dependency cost per business unit |
| Export/restore test success | Verified ability to extract and restore data |
| Exit readiness age | Time elapsed since the last exit drill |
| API deprecation exposure | Consumers still calling sunsetting APIs |
| Unowned integration count | Integrations lacking accountable owners |
| Contract renewal horizon | Contracts nearing renewal or expiration |

Metrics need owners and alert thresholds. Avoid building dashboards that lack triggers for action when a dependency grows risky.

## 19. Dependency evaluation and migration runbook

### Stage A: Define the need

1. Open a dependency review/change record.
2. Document triggers and target business outcomes.
3. Inventory consumers, data flows, and owners.
4. Assess criticality, concentration, and lock-in.
5. Set must-haves, should-haves, and constraints.
6. Identify the risk owner and decision authority.

### Stage B: Evaluate options

1. Shortlist viable alternatives.
2. Assess features, APIs, performance, and data semantics.
3. Review security, compliance, contracts, and support.
4. Calculate TCO and exit costs.
5. Run PoCs using representative workloads/test cases.
6. Assess migration effort and rollback feasibility.
7. Archive scorecards, assumptions, and recommendations.

### Stage C: Prepare migration

1. Design adapters/canonical models if needed.
2. Provision targets, identity, networking, and observability.
3. Build export/import/delta sync and reconciliation pipelines.
4. Define canary cohorts, cutover stages, and stop conditions.
5. Define rollback boundaries and forward-fix options.
6. Secure change, data/security, and business approvals.

### Stage D: Execute

1. Run dry-runs and migration rehearsals.
2. Export snapshots and verify checksums.
3. Sync deltas and verify data correctness.
4. Run shadow/dual-runs per policy.
5. Shift canaries while observing SLIs and business outcomes.
6. Expand cohorts stepwise as gates pass.
7. Pause or roll back if stop conditions trigger.

### Stage E: Complete and exit legacy vendor

1. Confirm target as the authoritative system.
2. Confirm zero legacy consumers remain.
3. Revoke legacy credentials, webhooks, and integrations.
4. Export final evidence and execute retention/deletion.
5. Close contracts/licenses on schedule.
6. Update inventories, runbooks, support, and cost owners.
7. Monitor the stability window and close remaining actions.

## 20. Example: migrating a payment integration to an alternate provider

An e-commerce service relies on a payment gateway. The current gateway meets functional needs but suffers frequent timeout incidents, limited after-hours support, and rising per-transaction fees. The team evaluates a second provider without wanting a big-bang payment cutover.

**Evaluation:** The team inventories payment methods, currencies, refunds, recurring billing, webhooks, reconciliation reports, and settlement flows. The scorecard weighs API semantics, idempotency, auth/capture, refunds, disputes, regions, security, support, and TCO. The candidate provider passes PoC for primary flows but differs in pending states and webhook retries.

**Reducing coupling:** The commerce service is refactored behind an internal payment port. Two adapters translate internal payment commands into each provider's API. The domain model preserves order IDs and payment operation IDs while storing provider transaction IDs as references. Error mapping and idempotency are standardized.

**Data and operational prep:** Raw card data is never transferred directly. Tokenization/credential migration follows provider security capabilities and workflows; non-portable payment methods are handled via customer re-consent or approved flows. Webhooks, refunds, settlements, and audits are verified.

**Canary:** A small cohort or single payment method routes to the new provider. The team monitors authorization success, timeouts, duplicates, refunds, settlement mismatches, latency, and costs. Traffic scales up once business and data owners verify reconciliation passes.

**Rollback:** If the new provider fails, routing reverts to the legacy provider only for eligible new operations. Pending payments must be queried via operation IDs before retrying to avoid double charging. Transactions already processed by the new provider continue reconciling against their respective source.

**Completion:** Once all cohorts pass, the new provider becomes primary. The team confirms zero consumers or webhooks still depend on the old provider, revokes unused credentials, completes contractual exports/audits, and retires the legacy integration. An exit plan for the new provider is archived to avoid repeating similar lock-in.

This example illustrates that switching vendors must preserve business semantics such as authorization, capture, refunds, and settlement. Swapping URLs/API endpoints alone cannot guarantee transaction integrity.

## 21. Dependency assessment template

~~~yaml
dependency_assessment:
  id: "DEP-2026-031"
  dependency: "payment-gateway"
  current_provider: "[provider A]"
  owner: "Commerce Platform"
  criticality: "critical"
  assessment_trigger:
    - "repeated availability incidents"
    - "commercial review"
  risk:
    concentration: "high"
    lock_in:
      api_semantics: "high"
      data_portability: "medium"
      operational_tooling: "medium"
      contract_exit: "under_review"
  requirements:
    must_have:
      - "payment authorization and capture"
      - "refund and settlement export"
      - "idempotency support"
      - "security and compliance approval"
    should_have:
      - "multi-region service"
      - "24x7 incident support"
  alternatives:
    - name: "[provider B]"
      poc_status: "in_progress"
      security_review: "pending"
      data_export_test: "pending"
      tco_reference: "[cost model]"
  decision:
    option: "reduce-coupling-and-migrate-by-cohort"
    approver: "[decision owner]"
    rationale: "[evidence-based rationale]"
  exit:
    export_verified: false
    consumer_inventory_complete: false
    deletion_confirmation_required: true
~~~

## 22. Migration plan template

~~~yaml
dependency_migration:
  id: "MIG-2026-014"
  service: "commerce-api"
  source: "[current provider]"
  target: "[replacement provider]"
  owner: "[accountable owner]"
  change_record: "[change reference]"
  scope:
    consumers: "[consumer inventory]"
    data_domains: "[data inventory]"
    cohort_strategy: "tenant-or-payment-method"
  readiness:
    security_approved: false
    contract_approved: false
    adapter_tests_passed: false
    export_import_verified: false
    reconciliation_passed: false
    support_and_oncall_ready: false
    rollback_rehearsed: false
  cutover:
    canary_scope: "[approved cohort]"
    ramp_steps: "[approved stages]"
    stop_conditions:
      - "business success below objective"
      - "unexplained reconciliation mismatch"
      - "duplicate side effect detected"
      - "target quota or latency threshold breached"
  completion:
    target_authoritative: false
    old_consumers_removed: false
    old_credentials_revoked: false
    export_and_deletion_evidence: "[references]"
    status: "planned"
~~~

Both templates are illustrative structures. Use access-controlled references for contracts, data, audits, and security evidence; never put secrets or customer data in YAML.

## 23. Evidence required in Operational Readiness Review

ORR must verify that the service understands critical dependencies, has viable alternatives or risk-reduction plans, and can transition without losing data or operational control.

| Topic | Evidence to inspect | Review question |
|---|---|---|
| Dependency inventory | Providers, consuming services, owners, accounts, and criticality | Do we know what the service relies on? |
| Concentration/lock-in | Dependency graphs, failure domains, and lock-in assessments | Are there shared failure points or concentration traps? |
| Requirements | Must-have/should-have lists, constraints, and scorecards | Were alternatives evaluated consistently? |
| Technical PoC | Workloads, test datasets, latency, throughput, and failure tests | Does the new option satisfy semantics and capacity? |
| Security/compliance | IAM, encryption, DPA, residency, audit, and subprocessor reviews | Does the new option satisfy data and security rules? |
| Data portability | Export/import tests, checksums, metadata, and deletion processes | Can data be extracted and verified completely? |
| Architecture | Adapters, canonical models, capability maps, and error semantics | Is domain logic insulated from vendor specifics? |
| Migration | Phases, delta syncs, cohorts, cutovers, and stop conditions | Does the migration bound blast radius? |
| Rollback/exit | Rehearsals, authoritative sources, and rollback boundaries | Can the team halt or revert safely? |
| TCO/commercial | Cost models, egress, support, contracts, and exit clauses | Are lifecycle costs and commercial risks understood? |
| Operations | Owners, on-call, dashboards, runbooks, backups, and support entitlements | Can operations support the new option? |
| Vendor closure | Consumer inventories, revocations, exports, deletions, and contract closeout | Can the old provider be exited cleanly? |
| Governance | Decision records, risk owners, approvals, and review triggers | Who owns decisions and periodic reviews? |
| Exercises | PoCs, migration rehearsals, rollback/exit tests, and incident drills | Has the plan been validated in practice? |

### Minimum readiness criteria

Before approving replacement or migration of a critical dependency, prove:

- Consumer inventories and owners are complete.
- Criticality, concentration, and lock-in are assessed.
- Mandatory requirements and comparison criteria are approved.
- The new option has passed security/compliance and technical PoCs.
- TCO includes migration, dual-run, support, egress, and exit costs.
- Data export/import and reconciliation have been tested.
- Identities, secrets, keys, certificates, and audits migrate safely.
- Adapters/canonical models and capability differences are understood.
- Cutover defines cohorts, stop conditions, and owners.
- Rollback boundaries and forward-fix plans are established.
- Runbooks, monitoring, backups, support, and on-call are ready.
- Legacy providers are decommissioned only after consumers, data, and contracts are resolved.
- Exit plans are archived with rehearsal schedules matched to criticality.

If a candidate option has not yet proven data portability, security, or operability, do not migrate core dependencies based on demos or sticker prices. Document gaps, narrow trial scopes, or keep the current setup under time-bounded risk treatment.

## 24. Common mistakes

**Switching vendors after a single outage.** Root cause may reside in internal integrations or configs. Analyze root cause before deciding.

**Selecting products from demos.** Demos do not prove quotas, data exports, failure modes, support, or TCO. Run PoCs with realistic workloads.

**Comparing only license fees.** Egress, support, dual-run, migration, and on-call labor can push TCO higher. Model the full lifecycle.

**Assuming API compatibility.** Statuses, retries, idempotency, ordering, and error semantics vary. Normalize and test every behavior.

**Over-generalizing abstractions.** Can obscure vital capabilities and failure modes. Use right-sized contracts that surface capability differences explicitly.

**Dual-writing without a source of truth.** Causes conflicts, duplicates, or split-brain data. Establish writer authority and reconciliation.

**Exporting data only once.** Deltas written during migration will be missed. Use checkpoints/delta syncs and reconciliation.

**Cutting over traffic without rollback boundaries.** The target may commit irreversible side effects. Identify pending operations and forward-fix paths.

**Keeping legacy providers indefinitely.** Lingering credentials, webhooks, and contracts add cost and risk. Assign decommission owners and deadlines.

**Adopting multi-provider without drilling.** Standbys may lack quotas, synced data, or permissions. Verify practical readiness.

**Neglecting support and on-call for the new option.** Services may run yet prove unsupportable during incidents. Verify entitlements and runbooks.

**Never testing exit plans.** Contractual export rights may fail operationally. Measure duration, cost, and completeness through rehearsals.

## 25. End-of-assessment checklist

Before ORR confirms an alternative, migration, or dependency-reduction plan is ready, verify:

- Dependency inventory spans runtime and operational dependencies.
- Every critical dependency has owners, consumers, and criticality.
- Concentration risk, shared failure domains, and lock-in are assessed.
- Triggers and business outcomes for replacing/reducing dependencies are defined.
- Must-haves/should-haves and weighted scorecards carry evidence.
- PoCs test workloads, failures, performance, data, and support.
- Security, privacy, compliance, residency, and contracts are reviewed.
- Data portability, export/import, and deletion are verified.
- Adapters/canonical models accurately capture capabilities and error semantics.
- Migrations are phased with delta syncs and reconciliation.
- Cutover cohorts, stop conditions, and rollback boundaries are explicit.
- Dual-writes or dual-runs enforce idempotency, authority, and conflict policies.
- TCO includes licensing, egress, support, migration, dual-runs, and exit costs.
- On-call, dashboards, alerts, backups, restores, and vendor support are ready.
- Legacy providers decommission controllably with revoked credentials and resolved data/contracts.
- Exit plans have owners and rehearsal schedules.
- Residual risks have approvers, deadlines, and reassessment triggers.

Dependency evaluation does not aim to eliminate every vendor, but to clarify what the organization trades off and ensure it can pivot when conditions change. Reviewing inventories, lock-in, data portability, contracts, TCO, and operability together lets teams choose sound architectures, contain blast radius, and migrate through verifiable steps. An operationally ready service knows how to continue when a vendor fails and how to exit a dependency when risks or business needs shift.
