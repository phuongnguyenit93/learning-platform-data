# Deployment Costs, Operations, and Team Skills

When selecting a database management system, a cloud database service, or a data warehouse platform, license prices or server costs are only part of the decision. A solution with a low upfront price can still become expensive if it requires heavy administration effort, is hard to integrate, incurs high backup and recovery costs, or forces the team to learn and maintain many new skills.

**Total Cost of Ownership (TCO)** is a view of all costs over a period of time: from evaluation, deployment, data migration, integration, operations, security, support, and scaling through to replacement or decommissioning. Alongside TCO, you must evaluate **team capabilities**: who designs schemas, tunes queries, manages backups, handles incidents, protects data, and staffs on-call rotations?

This lesson belongs to the **Solution Selection** chapter of **DATABASE_FUNDAMENTALS**. Learners will learn how to model lifecycle costs, distinguish capital from operating expenses, identify hidden costs, compare self-managed against managed services, account for migration and vendor lock-in risks, and align technology requirements with actual team skills. Numeric examples are solely to illustrate calculation methods, not market pricing.

## 1. Why Should You Not Choose a Database by Initial Price Alone?

Suppose two solutions both meet current query and storage capacity needs:

- Solution A has zero license cost, yet the team must install, upgrade, back up, monitor, and troubleshoot it themselves.
- Solution B charges a monthly service fee, yet the provider manages most underlying infrastructure, patching, and backups under the service plan.

Comparing licenses alone makes A look cheaper. Once you factor in DBA/platform engineering hours, after-hours on-call, standby infrastructure, backup storage, restore drills, and outage downtime, the conclusion can change.

Similarly, a NoSQL database may fit flexible data and distributed write loads, yet if the application requires many joins and relational transactions, the cost of rewriting logic, syncing data, and maintaining consistency can be high. A data warehouse can optimize analytics, yet is not necessarily suitable for serving individual order transactions.

**A reasonable cost is the cost of meeting business requirements over the full lifecycle**, not the lowest price of one component.

### 1.1. Questions to Answer Before Comparing

- Does the system serve transactions, search, analytics, or a combination?
- What are the current data size and expected growth rate?
- What availability, RPO, RTO, latency, and throughput targets must be met?
- Are there requirements for data residency, encryption, auditing, or retention?
- Which applications, BI tools, ETL/ELT pipelines, and services must integrate with it?
- Who will operate it—business hours or 24/7?
- Does the team have experience with SQL, NoSQL, cloud, backups, and performance tuning?
- When moving to another solution becomes necessary, at what cost can data and applications leave?

Reliable TCO cannot be built without knowing scale, workload, and required service levels. Document assumptions, estimation ranges, and uncertainties instead of fabricating a seemingly precise number without basis.

## 2. Total Cost of Ownership (TCO)

TCO sums the expenses needed to bring a solution into use and sustain it over a chosen time horizon.

A general model:

```text
TCO = Initial costs
    + Recurring operational costs
    + Scaling and change costs
    + Expected risk/incident costs
    + Exit or transition costs
```

When comparing solutions, use the same time horizon, currency, system scope, and load assumptions. Typically build a 3- or 5-year model, then run low/base/high scenarios to see which factors drive cost sensitivity.

### 2.1. Initial Costs

These may include:

- Requirements analysis and architecture design.
- Proof of Concept (PoC), performance testing, and security testing.
- Purchasing licenses or initial service commitments.
- Servers, storage, networking, and deployment environments.
- Setting up clusters, replication, backups, monitoring, and alerting.
- Building schemas, indexes, permissions, and migration pipelines.
- Migrating data from legacy systems.
- Modifying applications, drivers, ORMs, ETL, and dashboards.
- Training the team and writing runbooks.

Initial costs are more than software invoices. Engineering, DBA, QA, architect, and business user hours are valuable resources too.

### 2.2. Recurring Operational Costs

- Licenses/subscriptions and support fees.
- Compute: CPU, RAM, nodes, instances, or provisioned capacity.
- Storage for data, indexes, logs, temporary space, and snapshots.
- Networking, cross-region data transfer, and egress.
- Backups, WAL/archiving, retention, and restore testing.
- Monitoring, logging, tracing, and alerting.
- Patching, upgrades, maintenance, and compatibility testing.
- Operational staffing, on-call incident response, and user support.
- Security, auditing, secret management, and certificate management costs.

### 2.3. Change and Scaling Costs

Workloads rarely stay static. As users, data, or queries grow, you may need to:

- Increase CPU/RAM or storage capacity.
- Add read replicas, shards, or nodes.
- Increase throughput, IOPS, or network bandwidth.
- Redesign indexes, partitions, and schemas.
- Move data to different storage tiers.
- Expand ingestion, transformation, and BI pipelines.
- Increase backup coverage, retention, HA, or DR.
- Hire additional staff or engage specialist support.

A solution that is inexpensive at small scale yet climbs steeply when scaling may not fit a 3–5 year forecast.

### 2.4. Exit and Transition Costs

When changing providers or retiring a system, expenses still arise:

- Exporting data, schemas, metadata, and permissions.
- Transferring data over networks or intermediary services.
- Rewriting queries, stored procedures, triggers, and pipelines.
- Migrating applications to different drivers/APIs.
- Running two systems in parallel for reconciliation.
- Data verification, cutover, and rollback planning.
- Archiving copies per legal requirements.
- Securely deleting data and certifying deletion.

These are **exit costs**. Assess open-format export capabilities, APIs, export limits, and dependence on vendor-specific features right at selection time.

## 3. CAPEX and OPEX

Two cost categories commonly used in budget planning:

- **CAPEX (Capital Expenditure):** investments in assets or infrastructure providing value over multiple periods, subject to accounting policy.
- **OPEX (Operating Expenditure):** ongoing operational expenses such as subscriptions, cloud services, support, and operational labor.

General examples:

| Item | May Be Considered CAPEX | May Be Considered OPEX |
|---|---|---|
| Infrastructure | Purchasing servers, storage hardware | Monthly cloud compute/storage rental |
| Software | Perpetual licenses purchased as capital investment | User/capacity subscriptions |
| Implementation | Initial installation projects eligible for capitalization per policy | Ongoing consulting/managed operations |
| Staffing | Certain development/implementation labor may be capitalized depending on rules | Support, on-call operations, routine maintenance |

Accounting classification depends on organizational policies and applicable standards. Solution architects should not decide capitalization rules independently; coordinate with finance/accounting teams.

From a selection standpoint, look at both cost streams. Buying servers may require high CAPEX and a dedicated operations team; managed services may reduce upfront investment while creating ongoing OPEX and usage-based charges.

## 4. Cost Components Often Overlooked

Compute or license prices are easy to spot on quotes. Many other items sit across different budgets and are easily overlooked.

### 4.1. Storage and Auxiliary Data

Business tables are not the only consumers of disk space. There are also:

- Indexes and auxiliary structures.
- WAL/transaction logs and archive logs.
- Temporary files and sort/hash spills.
- Snapshots and multiple backup generations.
- Read replica or DR copies.
- Staging, historical, and audit data.
- Warehouse metadata, catalogs, and intermediate results.

A table growing by 1 TB does not mean the system needs exactly 1 TB more storage. Account for index overhead, copies, backups, growth, and maintenance headroom.

### 4.2. Networking and Data Transfer

Cloud services may charge for outbound data transfer (egress), cross-region transfer, or cross-service traffic. Architectures separating applications and databases across regions also increase latency and potentially data transfer charges.

For warehouses, charges can arise when ingesting from many sources, copying datasets across regions, running queries scanning huge data volumes, or exporting results to BI tools.

### 4.3. Backups, HA, and DR

Achieving low RPO/RTO may require:

- Read replicas or standbys.
- Continuous WAL/log retention.
- Offsite or immutable backups.
- A DR environment in another region.
- Periodic failover and restore drills.
- On-call staffing and incident processes.

Replicas and backups serve different purposes. Replicas can increase read capacity or availability, yet replicate accidental deletes/edits. Therefore, replica costs do not replace backup budgets.

### 4.4. Security and Compliance

- Encryption at rest and in transit.
- Key, secret, and certificate management.
- IAM/roles, access control, and auditing.
- Vulnerability scanning, patching, and configuration reviews.
- Compliant log retention.
- Data masking and test environments.
- Data residency controls and deletion workflows.

A solution lacking mandatory security features can incur large customization costs or be disqualified from the shortlist.

### 4.5. Poor Performance Is Also a Cost

If queries are slow, the team may have to add caches, read replicas, indexes, materialized views, denormalization, or pre-processing pipelines. If a solution does not fit the workload, tuning costs and operational complexity can rise continuously.

Measure representative workloads before committing. A benchmark running only simple `SELECT` queries does not reflect real systems with transactions, joins, concurrent writes, backups, and reporting.

## 5. Costs by Deployment Model

### 5.1. Self-Managed

The organization installs and operates the DBMS on physical servers, VMs, or Kubernetes.

Items to include:

- Servers, storage, networking, and licenses if applicable.
- Designing HA, backups, and DR.
- OS, DBMS, extensions, and patches.
- Monitoring, logging, and alerting.
- DBA/platform/SRE staffing.
- On-call incidents, upgrades, capacity planning, and security.
- Incident resolution time and outage costs.

Self-managed offers deep control and custom optimization. In exchange, the organization assumes responsibility for many tasks a managed service might otherwise cover.

### 5.2. Managed Database Services

The provider manages part or most of the infrastructure and operational tasks. Depending on the service, plans may include provisioning, patching, backups, monitoring, failover, or upgrades.

Costs may include:

- Instance/capacity and storage fees.
- Backup retention, snapshots, and log archiving.
- Read replicas, multi-zone, or DR.
- I/O, throughput, and network egress.
- Support fees or higher SLA tiers.
- Extra features and overage charges beyond plan limits.

Managed does not mean the provider assumes all responsibility. Customers typically still design schemas, queries, app permissions, data, retention, backup settings, restore testing, and user management. Read the shared responsibility model and SLA carefully.

### 5.3. Self-Service Cloud Databases

Some services provision compute/storage on demand, offer serverless modes, or bill by usage. This can reduce idle resource waste, yet costs become unpredictable if workloads fluctuate, queries scan large datasets, or applications create traffic spikes.

Track usage, set budgets/alerts, bound concurrency, and load-test peak scenarios. Inspect how storage, backups, idle compute, data transfer, and advanced features are billed.

### 5.4. Responsibility Comparison

| Task | Self-Managed | Managed Database |
|---|---|---|
| Infrastructure provisioning | Organization | Provider supported per service |
| Engine installation/patching | Mostly organization | Usually partially managed by provider |
| Schema and queries | Organization | Organization |
| Application access permissions | Organization | Organization, optionally using integrated IAM |
| Backup/restore | Organization designs and operates | Service may assist; customer still verifies |
| HA/failover | Organization designs and tests | May be provided per configuration/tier |
| Workload optimization | Organization | Organization, optionally with tooling |
| Physical/infrastructure security | Organization or infra provider | Primarily provider |
| Data security and business access | Organization | Organization |
| Exit planning | Organization | Organization |

Do not infer responsibilities merely from the "managed" label. Verify each item in service documentation and contracts.

## 6. How Costs Vary by Database Solution Type

Different database types address different workloads, so cost structures differ too.

| Solution Type | Commonly Sought Benefits | Cost Groups to Watch |
|---|---|---|
| **Relational OLTP** | Constraints, transactions, joins, and SQL | Compute, storage, indexes, HA, license/managed fees, tuning |
| **Document database** | Flexible schema, document-shaped data | Document size, indexes, replication, consistency, query design |
| **Key-value / cache** | Fast key access, offloading primary systems | Memory, eviction, persistence, replication, and cache synchronization |
| **Wide-column / distributed NoSQL** | Distributed write/read load, horizontal scale for matching models | Nodes, networking, replication factor, compaction, partition design |
| **Graph database** | Multi-hop relationship queries on graphs | Edge/node storage, memory, indexes, and graph modeling skills |
| **Data warehouse / OLAP** | Analytical queries over large datasets | Per-query compute, scan volume, storage, ingest/transform, BI, and governance |

Costs cannot be compared by GB alone. Measure operation counts, query sizes, read/write ratios, concurrency, latency, and consistency levels.

### 6.1. Relational Databases

RDBMS fits when data has clear relationships, needing transactions and constraints. Costs typically relate to:

- Schema design, normalization, and migrations.
- Indexing and join query tuning.
- Backups, replication, and HA.
- Licenses/editions or managed services.
- SQL, transaction, concurrency, and tuning skills.

RDBMS is not inherently expensive or hard to scale. Many workloads run efficiently on a well-designed relational DBMS; do not switch to NoSQL merely from hearing it "scales better" without measuring bottlenecks.

### 6.2. Document and Key-Value Databases

Document stores can reduce joins when data is accessed by aggregate/document. However, evaluate:

- Duplicated data from denormalization.
- Document sizes and update costs.
- Indexes on nested fields.
- Consistency and multi-document transactions.
- Query/reporting capability across entities.
- Conversion costs when document structures change.

Key-value stores/caches can accelerate reads, yet add a layer requiring sync, TTLs, cache miss handling, and invalidation. Cache operational costs must be counted alongside the primary database.

### 6.3. Distributed NoSQL

Horizontal scaling can meet heavy loads, yet is not free. You must design partition keys, replication, consistency, quorums, repair, compaction, and hot partition mitigation. Multi-node clusters can consume substantial compute/networking and require distributed systems skills the team may lack.

Do not compare single-node prices. Compare the full cluster needed to achieve required throughput, durability, and recoverability.

### 6.4. Data Warehouses

Warehouses optimize analytical queries, aggregations, and reading massive datasets. Costs may tie to:

- Storage capacity and historical retention.
- Compute or query count/scan size.
- Ingestion, orchestration, and ELT/ETL.
- Data transformation, catalogs, and quality checks.
- BI licenses, users, and dashboards.
- Data governance, lineage, and access controls.
- Egress or data sharing.

If users run full-table scan queries frequently, compute costs can escalate rapidly. Partitioning, clustering, materialized views, incremental models, and sensible schedules help control costs.

## 7. Migration and Integration Costs

Moving from one database to another is rarely just copying data. Applications, data models, and operational workflows may all need changes.

### 7.1. Migration Tasks

1. Inventory tables, views, indexes, constraints, triggers, procedures, and extensions.
2. Analyze data types, collations, timezones, and NULL behavior.
3. Evaluate SQL dialect differences between the two DBMSs.
4. Migrate schemas and data.
5. Update applications, drivers, ORMs, and connection pools.
6. Rewrite incompatible queries or pipelines.
7. Sync data during the transition period.
8. Reconcile row counts, checksums, and business rules.
9. Test performance, concurrency, backups, and restores.
10. Cut over, monitor, and maintain a rollback plan.

### 7.2. Differences That Easily Generate Costs

- Data types and type conversions.
- Date/time functions, timezones, and numeric formatting.
- SQL dialect, pagination, and upsert syntax.
- Isolation levels and locking semantics.
- Sequences/identity and key generation.
- Stored procedures, triggers, and extensions.
- Collations, case sensitivity, and sort ordering.
- JSON, arrays, full-text, and spatial features.
- Error types, retries, and transaction behavior.

An application using simple standard SQL can migrate more easily than a system deeply tied to vendor-specific features.

### 7.3. Migration Risk Mitigation Strategies

- Use portable schemas and queries where important benefits are not lost.
- Separate data-access logic from business logic.
- Store migrations as version-controlled scripts.
- Build compatibility test suites for critical queries.
- Run trial migrations on production-scale data.
- Use dual-runs or replication when needed, while controlling the write authority.
- Establish clear cutover and rollback criteria.
- Measure final sync duration and write-freeze downtime.

### 7.4. Integration Costs Go Beyond Code

There are also networking, IAM, secret managers, monitoring, auditing, backups, data catalogs, BI connectors, ETL schedulers, and support workflows. A database that connects easily via a driver yet integrates poorly with existing governance, security, or analytics tools can still yield high total cost.

## 8. Team Skills Are Part of the Architecture

A solution only operates well when people understand how to design, use, and troubleshoot it. Required capability depends on workload and automation levels.

### 8.1. Core Skill Groups

| Skill | Related Responsibilities |
|---|---|
| SQL and relational modeling | Schemas, joins, constraints, queries, and migrations |
| Data modeling | Choosing entities, documents, keys, partitions, and analytical grain |
| Transactions/concurrency | Understanding isolation, locks, deadlocks, and retries |
| Indexing and query tuning | Reading execution plans, choosing indexes, controlling latency |
| Backup/restore | Designing schedules, PITR, verification, and drills |
| Security | Roles, least privilege, encryption, auditing, and secrets |
| Monitoring/operations | Metrics, logs, alerts, capacity, and incident response |
| Cloud/platform | Networking, IAM, automation, infrastructure as code |
| Data engineering | Ingestion, ELT/ETL, data quality, orchestration, and lineage |
| Governance | Ownership, retention, classification, and access policies |

### 8.2. Roles Potentially Needed

Depending on scale, one person may wear multiple hats or roles may be split across teams:

- **Application developer:** queries, transactions, ORMs, error handling, and code-coupled migrations.
- **Database administrator (DBA):** schemas, backups, restores, tuning, security, and capacity.
- **Platform/SRE:** infrastructure, automation, availability, monitoring, and incident response.
- **Data engineer:** pipelines, ingestion, transformation, and data quality.
- **Analytics engineer/BI developer:** analytical models, metrics, and semantic layers.
- **Security/compliance:** permissions, encryption, auditing, and retention requirements.
- **Product/data owner:** setting data goals, priorities, and acceptance criteria.

Not every project must hire all roles separately. Yet you must clearly assign who owns each task and who backs up the primary owner during absences.

### 8.3. Learning and Handover Costs

New technology incurs learning costs:

- Reading documentation and training.
- PoCs to verify assumptions.
- Writing runbooks and internal standards.
- Code and query reviews.
- Onboarding and mentoring newcomers.
- Specialist or vendor support.
- Initial productivity dip.

If a solution demands rare skills within the organization, include recruitment lead times, onboarding time, and single-individual dependency risks.

### 8.4. Bus Factor and Operational Knowledge

If only one person knows how to restore the database or tune queries, the organization has a low **bus factor**: that person's absence can stall operations.

Reduce risk by:

- Writing executable runbooks.
- Storing configurations and migrations in version control.
- Pairing and reviewing across team members.
- Rotating restore drills and incident response duties.
- Maintaining backups/delegates for critical tasks.
- Documenting architectural decisions and known limitations.

## 9. Fit Matrix Between Solutions and Team Capabilities

A solution that looks strong on paper may not suit the current team if essential operational skills are absent.

| Team Profile | Options Potentially Worth Considering | What to Verify |
|---|---|---|
| Strong SQL, limited time for infra admin | Managed RDBMS | SLA, backup/restore, permissions, and service limits |
| Experienced DBA/platform team | Self-managed or managed RDBMS per requirements | Total operational hours, HA/DR, and on-call capacity |
| Distributed systems skills and heavy write loads | Distributed NoSQL | Partitioning, consistency, repair, capacity, and on-call |
| Data engineering/BI team available | Data warehouse/OLAP | Ingestion, governance, compute cost, and data quality |
| Small team, needs fast launch | Managed relational or simple service | Vendor lock-in level, growth cost, and export capability |
| Many legacy systems tied to vendor-specific SQL | Keep a compatible platform initially | Migration cost, testing, and dependency-reduction plan |

These are screening suggestions, not rigid rules. Workload, data, and service requirements remain the primary criteria.

## 10. Quantitative TCO Modeling

To compare objectively, build a cost table across years and scenarios.

### 10.1. Spreadsheet Structure

| Group | Line Item | Year 0 | Year 1 | Year 2 | Year 3 |
|---|---|---:|---:|---:|---:|
| Initial | PoC, design, deployment | ✓ |  |  |  |
| Initial | Migration and testing | ✓ |  |  |  |
| Infrastructure | Compute and storage |  | ✓ | ✓ | ✓ |
| Services | Licenses/subscriptions/support |  | ✓ | ✓ | ✓ |
| Operations | DBA/platform/on-call |  | ✓ | ✓ | ✓ |
| Data protection | Backups, archiving, restore tests |  | ✓ | ✓ | ✓ |
| Change | Scaling, upgrades, optimization |  | ✓ | ✓ | ✓ |
| Exit | Export and transition |  |  |  | ✓ |

The ✓ symbol only indicates where an item may arise; in an actual sheet, fill in monetary amounts, frequencies, growth assumptions, and quote sources.

### 10.2. Calculating Labor Costs

A simple estimate:

```text
Annual labor cost
= Total hours for tasks in the year
  × Fully loaded hourly rate
```

Fully loaded rates may include salary, benefits, hiring/allocation overhead, and management overhead per your organization's finance methodology. Do not count only hands-on execution hours; include training, reviews, on-call, drills, incident meetings, and maintenance.

### 10.3. Calculating Usage-Based Service Costs

For consumption-billed services:

```text
Period service cost
= Compute
  + Storage
  + Backups / snapshots / logs
  + I/O or query usage
  + Network / egress
  + Support and add-on features
```

Each component can use different billing units. Take metrics and pricing from vendor quotes/contracts at planning time. Do not treat a sample number on a blog as committed pricing.

### 10.4. Expected Incident Costs

An expected-value model can bring risk into the analysis:

```text
Annual expected incident cost
= Sum across incident types of:
  Probability of occurrence × Financial impact if it occurs
```

Impact may include lost revenue, remediation labor, support overhead, data re-entry, and remediation obligations. This is a risk estimate, not a certain forecast. Avoid double-counting costs already included on other lines.

### 10.5. Illustrative 3-Year Comparison Example

Suppose two options both meet the baseline workload. Units are in millions of VND; all numbers only illustrate table construction, not real service pricing.

| Line Item | Option A: Self-Managed | Option B: Managed |
|---|---:|---:|
| Setup, PoC, migration (one-time) | 180 | 120 |
| Infra/service per year | 150 | 300 |
| Operational labor per year | 240 | 90 |
| Backups, monitoring, support per year | 60 | 45 |
| Year 0 total | 180 | 120 |
| Year 1 total | 450 | 435 |
| Year 2 total | 450 | 435 |
| Year 3 total | 450 | 435 |
| **3-Year TCO** | **1,530** | **1,425** |

In this example, managed has higher service fees yet lowers operational labor and setup costs. The TCO difference is modest; the decision also depends on SLAs, control, restore capability, security requirements, growth, and exit costs.

If the team already has a DBA/platform team with spare capacity, Option A's incremental labor cost might be lower than assumed. If managed workload spikes or egress fees are high, Option B can become more expensive. Therefore, run multiple scenarios rather than choosing from a single table.

### 10.6. Discounting Cash Flows When Required

For long-term projects, finance may require converting future costs to Net Present Cost. Simple formula:

```text
Present Cost = Σ [Cost_t / (1 + r)^t]
```

Where `Cost_t` is cost in period `t` and `r` is the organization's specified discount rate. Apply only when the method is agreed with finance; do not pick a discount rate arbitrarily to make one option look more favorable.

## 11. Scenario Evaluation and Cost Sensitivity

A single TCO number hides many assumptions. Vary high-impact factors to see which solution is sensitive to growth.

### 11.1. Three Core Scenarios

- **Low:** slow data and traffic growth, few query spikes, few schema changes.
- **Base:** central forecast matching the product roadmap.
- **High:** rapid growth in users, data, or workload; higher HA/DR requirements; additional data sources and dashboards.

Compare both TCO and SLO attainment across each scenario. An option cheap in the low scenario that misses RTO or latency in the high scenario may not be a safe choice.

### 11.2. Sensitive Variables

- Data growth rate and index-to-data ratio.
- Backup frequency and retention period.
- Replica count, deployment regions, and replication factor.
- Query volume, concurrency, and scanned data volume.
- Compute/storage/network unit prices.
- Operational hours and automation level.
- Licensing by core, node, user, or capacity.
- Migration costs and parallel-run duration.
- Specialist support and after-hours on-call costs.

### 11.3. Peak Load Scenarios

Monthly averages can hide traffic peaks. If month-end triggers heavy reporting or sales campaigns cause surges, size capacity and cost for those periods. Some services bill by peak capacity or query count, while others bill by provisioned resources.

Load tests must simulate peak hours, write transactions, and analytical queries concurrently. Testing a single workload in isolation can underestimate real costs.

## 12. Trade-Offs Among Cost, Performance, Availability, and Complexity

Every dimension cannot be maximized at once. Decisions typically involve trade-offs:

| Enhancement | Benefit | Accompanying Cost/Complexity |
|---|---|---|
| Add read replicas | Increases read capacity and aids HA depending on architecture | Compute, storage, replication lag, and monitoring |
| Longer backup retention | Recovers more historical points | Storage, access control, and testing |
| Multi-region DR | Reduces impact of a regional outage | Networking, sync, operations, and failover testing |
| Additional indexes | Accelerates specific queries | Storage and write/update overhead |
| Denormalization/materialized views | Reduces joins or repeated computation | Sync, refresh, and stale data handling |
| Stronger consistency | Reduces risk of reading unwanted state | Latency, coordination, and throughput limits depending on system |
| Managed service | Reduces some infrastructure work | Service fees, configuration limits, and vendor dependence |

Every investment should tie to a measurable requirement: target query latency, RPO/RTO, concurrent users, or staleness tolerance. Do not over-provision hardware merely because "we might need it".

## 13. Vendor Lock-In and Exit Capability

**Vendor lock-in** occurs when leaving a provider becomes difficult or expensive due to reliance on proprietary APIs, formats, features, or pricing models.

Common dependency sources:

- Proprietary SQL dialects and stored procedures.
- Extensions or features absent from other DBMSs.
- Proprietary management APIs and IAM.
- Proprietary backup/restore formats.
- Data warehouses using specialized functions, catalogs, or pipelines.
- High egress fees and long export times.
- Monitoring, backup, or migration tools with no equivalents.

Reducing lock-in does not mean avoiding every proprietary feature. Clearly document the benefit a feature delivers, its exit cost, and a risk mitigation plan.

### 13.1. How to Test Portability

- Can data be exported in widely understood formats?
- Can schemas, constraints, roles, and metadata be exported?
- Are export/import rate limits documented?
- Can backups be restored into an environment outside the vendor?
- How deeply does the application depend on proprietary APIs or SQL?
- Can integration tests run on an alternative DBMS?
- What are the network costs and time to transfer data?

### 13.2. Exit Plan

Right at contract signing or deployment, document:

- Data formats and data ownership.
- Export procedures and execution time.
- Egress, snapshot, and migration support costs.
- How to retrieve or transition encryption keys.
- Data retention window after termination.
- How to verify secure data deletion.
- Parallel-run and rollback approaches.

An exit plan may never be executed, yet writing it early avoids being cornered when pricing or service terms change.

## 14. Selection Process Based on TCO and Capability

A process applicable to a new project or replacing an existing database:

1. **Define workload:** OLTP, OLAP, document, key-value, graph, or mixed.
2. **Set quantitative requirements:** data size, throughput, latency, concurrency, availability, RPO/RTO.
3. **List constraints:** security, legal, data residency, integrations, and existing tech stack.
4. **Screen options:** retain only candidates meeting mandatory requirements.
5. **Model TCO on equal scope:** initial, recurring, scaling, risk, and exit costs.
6. **Assess skills:** map tasks to owners and existing capabilities.
7. **Run a PoC:** run representative workloads, trial migrations, backup/restore, and security checks.
8. **Run cost scenarios:** low/base/high and peak load.
9. **Evaluate risks:** lock-in, staffing gaps, SLAs, downtime, and recoverability.
10. **Make a conditional decision:** record rationale, assumptions, limits, and revisit criteria.

### 14.1. Scoring Matrix

Weights can help structure discussion. Example:

| Criterion | Illustrative Weight |
|---|---:|
| Workload and data model fit | 20% |
| 3–5 year TCO | 20% |
| Performance and scalability | 15% |
| Availability, backup, and recovery | 15% |
| Security and compliance | 10% |
| Team skills and operations | 10% |
| Integration, portability, and exit | 10% |
| **Total** | **100%** |

Score each option on the same scale, e.g., 1–5. Total score can be computed as:

```text
Weighted score = Σ (Weight_i × Score_i)
```

Weights are illustrative only. If data belongs to a domain with strict recovery rules, backup/recovery may deserve higher weight. If the organization has strong portability mandates, exit/integration weights should increase. Any option failing mandatory requirements must be disqualified regardless of a high average score.

## 15. Selection Scenario Example

A retail company needs an order system and revenue reporting. The team is considering three components:

- RDBMS for order transactions, customers, and inventory.
- Cache/key-value for repeatedly accessed data.
- Data warehouse for historical analytics and dashboards.

### 15.1. Do Not Force Every Workload into One Database

OLTP needs transactions and constraints to protect orders/inventory. Cache can reduce read load, yet cached data can expire or be evicted; the authoritative source remains the primary system. The warehouse receives ingested data for analytics, keeping heavy reports from impacting transactional queries.

A multi-component architecture may fit, yet must account for synchronization, pipelines, monitoring, permissions, and skills for each system.

### 15.2. Account for Integration Costs

If using three services, the team must budget for:

- RDBMS, replica, backup, and DBA costs.
- Cache memory, eviction, HA, and invalidation costs.
- Warehouse compute/storage, ingestion, and BI costs.
- Network/data transfer between components.
- Sync pipelines, retries, dead-letter handling, and reconciliation.
- Monitoring, alerting, access control, and on-call across the whole flow.
- Training costs and the number of technologies the team must maintain.

Starting with fewer components is valid if workload does not yet justify splitting. Split systems only when there are measurable reasons in load, latency, scalability, or workload isolation.

### 15.3. Assessing Capability

If the team is strong in SQL yet lacks experience operating distributed NoSQL, choosing a managed RDBMS for OLTP can reduce infrastructure work early on. If the team has data engineering staff, a warehouse can be phased in on a roadmap. Without owners for pipelines and data quality, adding a warehouse immediately can add operational cost without delivering value.

This is a capability- and timing-based decision, not a conclusion that one technology is universally better than another.

## 16. When to Consider Managed, Self-Managed, or Deferring Expansion?

### Consider Managed When:

- The team is small and does not want to build a database infrastructure team.
- Fast deployment is needed, with service support for backups/patching/HA.
- Workload requirements fit the service's limits and configurability.
- Service fees are lower than total self-managed labor and infrastructure costs.

Before deciding, verify SLAs, permissions, export capabilities, backup/restore, version limits, and overage charges.

### Consider Self-Managed When:

- Deep control over OS, extensions, settings, or topology is required.
- Specific deployment constraints exist that managed services cannot meet.
- The team has sufficient skills and an on-call rotation to assume ownership.
- Full-lifecycle TCO is favorable after counting staffing and DR.

Do not choose self-managed merely because licenses are free. Count labor, upgrades, and response times when incidents strike.

### Defer Adding Another Database When:

- Current workloads still meet SLOs on a simple platform.
- No metrics prove a bottleneck.
- Sync pipelines or operating multiple systems would exceed team capacity.
- Benefits of independent scaling do not yet outweigh integration costs.

You can design clean module boundaries and data-access layers so splitting later is easier, while keeping fewer components today.

## 17. Practice Exercises with Answers

### Exercise 1 — What Does TCO Include?

A vendor quote lists only license and server fees. Which cost groups must be added before deciding?

**Answer:** Deployment/PoC, migration, staffing, backup/restore, HA/DR, storage/logs/indexes, networking, monitoring, security, support, scaling, incidents, and exit costs.

### Exercise 2 — Is Free Self-Managed Truly Free?

A DBMS charges no license fees, yet requires an on-call DBA and custom HA setup. Can we conclude TCO is zero?

**Answer:** No. You must count infrastructure, labor, backups, monitoring, patching, incident on-call, testing, and expected downtime costs.

### Exercise 3 — What Costs Arise from Low RPO?

A system lowers RPO from 24 hours to a few minutes. Which components may need reinforcement?

**Answer:** Continuous transaction log/WAL archiving, archive lag monitoring, suitable base backups, storage and networking, PITR procedures, automation, and restore drills.

### Exercise 4 — Managed Fees Rising with Load

A managed service is cheap at low load, yet compute and query fees climb rapidly as users grow. What should be done?

**Answer:** Build low/base/high scenarios, measure representative workloads, forecast compute/storage/network, set budgets/alerts, and compare TCO over the same horizon.

### Exercise 5 — Cache Costs

Adding a cache reduces `SELECT` load on the RDBMS. Why is TCO not just adding memory prices?

**Answer:** Account for caching logic, TTL, invalidation, sync, HA, monitoring, stale data handling, cache miss behavior, and operational skills.

### Exercise 6 — Can a Warehouse Replace OLTP?

A dashboard scanning billions of rows slows down order transactions. Should all OLTP move into the warehouse?

**Answer:** No. Warehouses optimize analytical workloads; OLTP needs transactions and business updates. Separate analytics via ingest/ELT if workload warrants it, and account for pipeline costs.

### Exercise 7 — What Does Migration Involve?

Moving from DBMS A to DBMS B involves more than copying tables—what else must be checked?

**Answer:** SQL dialects, data types, timezones, collations, transactions/isolation, sequences, procedures/triggers, indexes, drivers/ORMs, permissions, pipelines, data validation, and performance.

### Exercise 8 — Bus Factor

Only one DBA knows how to restore production. What is the risk and how do you mitigate it?

**Answer:** That person's absence could delay or break recovery. Maintain runbooks, cross-training, proper access permissions, and drills involving multiple participants.

### Exercise 9 — Simple Total Cost Calculation

Option A has an upfront cost of 100 million and operating cost of 20 million/month over 3 years. Ignoring discounting and other costs, what is the TCO?

**Answer:** $100 + 20 \times 36 = 820$ million VND.

### Exercise 10 — Comparing Labor and Services

Option A spends 100 million/year on services and 200 million/year on labor. Option B spends 220 million/year on services and 60 million/year on labor. What is the direct annual cost difference?

**Answer:** A = 300 million; B = 280 million. B is 20 million/year lower under these assumptions. Check missing items and service quality before deciding.

### Exercise 11 — Can Scores Mask Mandatory Requirements?

A solution scores high on TCO and performance, yet fails a mandatory encryption requirement. Should it be selected for its high total score?

**Answer:** No. Mandatory requirements are disqualifying gates; a total score cannot compensate for violating core constraints.

### Exercise 12 — Vendor Lock-In

A service supports data export, yet stored procedures and admin APIs depend heavily on the vendor. What must an exit plan account for?

**Answer:** Rewriting logic, replacing APIs, data migration, equivalence testing, parallel runs, downtime, egress, and transition duration.

### Exercise 13 — Does Managed Transfer All Responsibility?

The provider manages patches and backups. Who still must verify data restores accurately and the application works?

**Answer:** The system owner/application team still must verify restores, data, permissions, business flows, and service levels; clarify shared responsibility in contracts.

### Exercise 14 — Team Lacking Distributed Skills

Workload shows signs of needing horizontal scale, yet the team has never operated distributed NoSQL. What is a sensible next step?

**Answer:** Measure workload and bottlenecks, run a controlled PoC, evaluate training/support, and compare against RDBMS scale-up/managed options before committing to a distributed cluster.

### Exercise 15 — Lifecycle-Based Decisions

An option has a lower 3-year TCO yet must be replaced after 18 months due to hitting scaling limits. How should the evaluation be fixed?

**Answer:** The initial model omitted scaling/migration/exit costs and failed to match the time horizon. Model a longer lifecycle, growth scenarios, and transition costs.

## 18. Pre-Selection Solution Checklist

**Requirements and workload**

- [ ] Identified OLTP, OLAP, document, key-value, graph, or mixed workloads.
- [ ] Quantified storage size, growth rate, throughput, concurrency, and latency.
- [ ] Clear RPO/RTO, availability, and recovery requirements.
- [ ] Documented mandatory security, legal, and data residency requirements.

**Lifecycle costs**

- [ ] Included PoC, deployment, and migration costs.
- [ ] Included licenses/subscriptions, compute, storage, and networking.
- [ ] Included indexes, logs, backups, replicas, DR, and retention.
- [ ] Included labor, on-call, support, training, and monitoring.
- [ ] Included scaling, upgrades, tuning, and data growth.
- [ ] Included downtime risk and exit costs.
- [ ] Candidates evaluated over identical horizon, currency, and assumptions.
- [ ] Low/base/high scenarios and sensitivity analysis completed.

**Skills and responsibilities**

- [ ] Owners assigned for schemas, queries, migrations, and data quality.
- [ ] Owners assigned for backups, restores, security, and incidents.
- [ ] Required SQL/NoSQL, transaction, indexing, and tuning skills present.
- [ ] On-call rotation and backups in place for critical duties.
- [ ] Training, handover plans, and runbooks prepared.
- [ ] Responsibility boundaries verified between organization and provider.

**Deployability and exitability**

- [ ] PoC uses realistic workloads.
- [ ] Backups/restores and migrations tested.
- [ ] Drivers, ORMs, BI, ETL, and operational tools verified.
- [ ] Vendor lock-in and export formats evaluated.
- [ ] Exit plan, timeline, cost, and rollback strategy documented.
- [ ] Measurable criteria defined to revisit the decision post-launch.

## 19. Summary

Choosing a database solution requires examining lifecycle cost and operational capability together.

1. **TCO is broader than licenses and infrastructure.** Include deployment, migration, compute, storage, networking, backups, HA/DR, security, labor, scaling, and exit costs.
2. **Self-managed and managed allocate responsibilities differently.** Managed reduces some infrastructure work, yet does not remove responsibility for data, schemas, queries, permissions, and recovery verification.
3. **Each database type has its own cost structure.** RDBMS, document, key-value, distributed NoSQL, and warehouses must be compared under real workloads.
4. **Team skills are part of the architecture.** Account for learning curves, on-call capacity, bus factor, knowledge transfer, and ownership.
5. **Migrations and vendor lock-in create long-term costs.** Export formats, portability, APIs, and exit plans should be evaluated upfront.
6. **Decisions must rest on data and scenarios.** PoCs, benchmarks, restore drills, 3–5 year TCO, and sensitivity analyses shrink the gap between forecast and reality.

The right solution meets workload and service requirements at an acceptable total cost, while having a team capable of operating, recovering, and evolving it over time.
