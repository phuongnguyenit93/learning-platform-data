# Considering Self-Hosted, Cloud, Access Control, and Operational Costs

When selecting a continuous inspection tool, teams do not simply pick an analyzer capable of finding bugs, measuring coverage, or evaluating complexity. They also choose a deployment model, where source code and reports are processed, who administers the system, how access is granted, how it integrates into commits/pull requests (PRs)/CI, and the multi-year maintenance costs.

A tool with rich rules that is hard to integrate, lacks access controls, or demands heavy operational effort may not fit the organization. Conversely, a cloud service can reduce administrative overhead yet must be evaluated for data flows, storage locations, tenant isolation, access permissions, and usage-based costs.

Three models are commonly considered:

- **Self-hosted/on-premises:** the organization deploys and operates most platform components inside infrastructure it controls.
- **Cloud/SaaS:** the vendor operates the platform; the organization consumes it as a managed service.
- **Hybrid:** splits responsibilities or processing flows between organizational infrastructure and cloud services—such as keeping the control plane in the cloud while runners or sensitive data remain on a private network.

No single model is best for every organization. The right fit depends on source code sensitivity, regulatory requirements, operational capacity, scale, tool ecosystem, integration depth, and Total Cost of Ownership (TCO).

## 1. Start from Needs and Constraints

Before comparing products or deployment models, describe the work the inspection system must perform.

A continuous inspection platform may need to:

- Analyze multiple languages, frameworks, and repository types.
- Run on commits, branches, PRs, and merge results.
- Integrate with Git hosting, CI/CD, IDEs, and work-tracking systems.
- Collect test reports, coverage, duplication, and complexity.
- Run static analysis, security analysis, and dependency analysis.
- Manage rules, quality profiles, quality gates, and exceptions.
- Track new code, baselines, and finding history.
- Export reports, APIs, or data for dashboards.
- Support auditing, access control, and decision traceability.
- Scale across repositories, developers, lines of code, or analysis runs.

Not every organization needs all of these capabilities from day one. Separate mandatory requirements, should-have capabilities, and phased future needs.

### 1.1. Categorize Requirements

| Category | Questions to Answer | Examples |
|---|---|---|
| Technical | Does the tool support the actual stack and build? | Java, TypeScript, monorepo, Gradle |
| Workflow | Does it integrate at the right feedback points? | PR status, branch analysis, merge queue |
| Security | Where are code and reports processed? | Private network, encryption, retention |
| Access | Who can view, edit rules, and administer? | SSO, RBAC, audit logs |
| Operations | Who owns upgrades and recovery? | Platform team, vendor support |
| Scale | Does it handle concurrency and growth? | Repo count, PRs/day, worker count |
| Financial | What drives ongoing costs? | Seats, LOC, scan volume, compute |
| Governance | Does it satisfy audits and internal policies? | Evidence retention, approvals, data residency |
| Exitability | Can data and configs be exported? | APIs, report formats, rule mappings |

### 1.2. Identify Hard Constraints

Some conditions are hard constraints. For example, if policy forbids source code from leaving the organization's network, a cloud option that processes source directly may be unsuitable unless the vendor supports a compliant deployment architecture.

Other conditions can be addressed with compensating controls. For example, cloud may be acceptable given an approved region, data processing agreement, encryption, SSO, auditing, and dedicated private runners.

Define hard constraints before scoring. Never let a high average score mask a violation of a mandatory security requirement.

## 2. Self-Hosted / On-Premises Model

With self-hosted, the organization deploys and operates the platform in an environment it controls. Components may run on physical servers, virtual machines, Kubernetes, or private cloud infrastructure.

### 2.1. Benefits

- **Data location control:** source code, reports, and metadata stay within the organizational network.
- **Infrastructure customization:** control over networking, storage, databases, and runner connectivity.
- **Upgrade schedule control:** the organization chooses when to upgrade after testing.
- **Internal system integration:** fits when repositories, artifact registries, or CI live on private networks.
- **Deep access control:** integrates with internal identity providers, network segmentation, and audit systems.
- **Operational independence:** reduces reliance on external SaaS availability, provided all required dependencies are operated internally.

### 2.2. Costs and Responsibilities

Self-hosted does not mean free. The organization takes responsibility for:
- Provisioning compute, memory, storage, and networking.
- Installation, configuration, upgrades, and patching.
- Securing operating systems, containers, databases, and services.
- Managing certificates, secrets, backups, and keys.
- Monitoring capacity, queues, and performance.
- Incident recovery and disaster recovery testing.
- Managing licenses, support, and compatibility.
- Supporting users and troubleshooting integration errors.
- Upgrading analyzers, plugins, rule sets, and data schemas.

Without an operations team, staffing costs and downtime risks can outweigh license savings.

### 2.3. Common Risks

- The platform becomes critical infrastructure without an active on-call owner.
- Databases or storage grow without capacity planning.
- Delayed upgrades leave vulnerabilities or incompatibilities unaddressed.
- Backups exist yet restores have never been tested.
- Runners hit capacity bottlenecks when many PRs run concurrently.
- Profiles and plugins are edited manually without auditing.
- Internal systems lose connectivity to dependency repositories.
- Disaster recovery knowledge rests with a single person.

Self-hosted works well only when the organization has the operational capacity and governance discipline to sustain it.

## 3. Cloud / SaaS Model

With cloud/SaaS, the vendor operates most of the control plane and analysis services. The organization connects repositories, CI, or runners in supported ways.

### 3.1. Benefits

- **Fast startup:** reduces setup and platform infrastructure administration effort.
- **Vendor-managed upgrades:** reduces manual patching and core service operations.
- **Elastic scaling:** the vendor manages most control-plane capacity per service tier.
- **Distributed access:** teams across locations access the same platform easily.
- **Built-in integrations:** many services provide out-of-the-box links to Git hosting, CI, identity providers, and dashboards.
- **Vendor support:** may include contractual SLAs, operational documentation, and support channels.

### 3.2. Responsibilities Remaining with the Customer

Using SaaS does not shift all security and governance responsibility to the vendor. The organization must still:
- Configure SSO, MFA, and least-privilege access.
- Control which repositories are connected.
- Manage tokens, app installations, and service accounts.
- Approve what data is transmitted to the service.
- Configure retention and report access controls.
- Review user access and handle offboarding.
- Monitor usage, licensing, and costs.
- Evaluate changes in terms or features.
- Retain required evidence per internal policy.
- Maintain contingency plans if the service or vendor becomes unavailable.

The vendor manages service infrastructure; the organization remains accountable for account configuration, access control, shared data, and how results are used.

### 3.3. Common Risks

- Source code or metadata transits unapproved network regions.
- The service lacks required storage regions or retention controls.
- Pricing escalates as developers, LOC, or scan volumes grow.
- Essential APIs, integrations, or features are gated behind higher tiers.
- Product changes are dictated by vendor timelines.
- Rate, concurrency, or storage limits constrain usage.
- Exporting finding history, baselines, and exceptions on exit proves difficult.
- Vendor outages disrupt PR feedback and release gates.

Review contracts, data architecture, and exit capabilities before making a cloud service a mandatory gate in pipelines.

## 4. Hybrid Model

Hybrid combines internal components and cloud services to balance data control with managed operations.

Examples:
- Control plane and dashboards in the cloud, with runners operating on a private network.
- Source code analyzed on internal runners, sending only selected results to the cloud.
- Sensitive internal repositories use self-hosted analyzers while portfolio dashboards are centrally managed.
- Restricted repositories use self-hosted tooling while standard repositories use SaaS.
- Detailed artifacts and reports stay internal while summary metadata syncs to a governance service.

### 4.1. Benefits

- Keeps sensitive source code on private networks.
- Leverages vendor-managed control planes and updates.
- Segments repositories by sensitivity level.
- Enables gradual migration between self-hosted and cloud.
- Reduces some operational burden while preserving control over specific data flows.

### 4.2. Costs and Complexity

Hybrid introduces additional costs and failure points:
- Connectivity between runners and the control plane.
- Managing certificates, tokens, and network policies across environments.
- Synchronizing reports and statuses.
- Analyzer version drift across runners.
- Handling failures when the control plane or private runners are unreachable.
- Defining boundaries of responsibility between platform teams and vendors.
- Ensuring data is not transmitted beyond approved boundaries.

Hybrid is not automatically more secure. It delivers value only when data boundaries, responsibilities, and connection flows are explicitly engineered.

## 5. Comparing the Three Models

| Criterion | Self-Hosted | Cloud/SaaS | Hybrid |
|---|---|---|---|
| Infrastructure control | High | Lower, within service scope | Shared |
| Source/report location control | Can be high | Depends on regions and service architecture | Can keep a portion internal |
| Initial deployment speed | Typically slower | Typically faster | Moderate to fast |
| Operational burden | Higher for internal teams | Lower on control plane | Shared yet more complex |
| Capacity scaling | Planned by organization | Managed by vendor per tier | Requires coordinating both sides |
| Customizability | Typically broader | Bound by features/tiers | Depends on boundaries |
| Upgrades | Controlled by organization | Mostly vendor-controlled | Coordinated |
| Costs | Infrastructure, staffing, licenses, support | Subscription/usage, integration, governance | Combined costs of both environments |
| Vendor lock-in | Product-dependent | Can be high | Can be high on control plane |
| Best fit | Strict data/infra constraints and capable ops team | Desires low platform ops and accepts managed service | Needs to separate data, workloads, or sensitivity tiers |

This table summarizes general tendencies. A SaaS product may support private runners; a self-hosted product may still license by LOC; a hybrid setup may still transmit source or metadata to the cloud. Verify the exact architecture before concluding.

## 6. Data Flows and Trust Boundaries

When evaluating tools, diagram the actual data flow from repository to analysis and report storage.

A typical flow:

~~~mermaid
flowchart LR
    A[Git repository] --> B[CI pipeline]
    B --> C[Build and test]
    C --> D[Inspection runner]
    D --> E[Analyzer]
    E --> F[Findings and metrics]
    F --> G[Report storage]
    G --> H[Dashboard and PR status]
~~~

With SaaS, the analyzer or part of the report flow may reside outside the organizational network. With self-hosted, components stay within private networks. With hybrid, runners and the control plane may inhabit separate zones.

### 6.1. Data to Classify

Source code is not the only sensitive asset. Consider these items as well:

- Source code and patches/diffs.
- Repository names, branches, commits, and authors.
- Findings containing code snippets or internal file paths.
- Stack traces and test outputs.
- Coverage, dependency trees, and package metadata.
- Build logs that may accidentally print URLs, usernames, or secrets.
- Artifacts and binaries.
- Quality profiles, custom rules, and internal configurations.
- Portfolio dashboards and system architecture metadata.

A finding can expose sensitive code even if the platform claims to transmit only "reports." Inspect actual payloads rather than relying solely on marketing labels.

### 6.2. Sensitivity Classification

Classifications may include:
- Public/open source.
- Internal.
- Confidential.
- Restricted/highly sensitive.

Each tier requires policies governing processing location, access, retention, export, and sharing. Follow the organization's data classification policy rather than assigning one uniform label to all repositories.

### 6.3. Data Flow Inventory

For each data type, record:
- Producing source.
- Receiving component.
- Processing location.
- Storage location.
- Retention period.
- Authorized humans or service accounts.
- Whether third parties receive it.
- Deletion or export mechanisms.
- Audit evidence.

This inventory aligns security, legal, and platform teams around a shared view of data flows.

## 7. Security, Privacy, and Compliance

Inspection tools read most of a repository and produce reports rich with internal details. Treat access control and data handling as architectural requirements.

### 7.1. Encryption and Data Protection

Verify:
- Encryption in transit across CI, runners, analyzers, and report stores.
- Encryption at rest.
- Key management and key access permissions.
- Backup mechanisms and backup protection.
- Data deletion upon retention expiration.
- Whether source code or snippets can be used for secondary purposes.
- Tenant or project isolation mechanisms.

Never assume data is secure simply because a service uses HTTPS. Examine storage, backups, logs, support access, and exports.

### 7.2. Data Residency and Jurisdiction

If organizational policy requires data to remain in a specific region, verify:
- Control plane region.
- Report storage region.
- Backup storage location.
- Support and telemetry processing locations.
- Whether data can transit across other regions.
- Subprocessors involved in handling data.
- Contractual commitments on data transfers.

Selecting a region in a UI is insufficient if backups or support workflows route through another jurisdiction.

### 7.3. Retention and Deletion

Define retention periods for:
- Source snapshots.
- Analysis reports.
- Finding history.
- Build logs.
- Test artifacts.
- Audit logs.
- Backups and disaster recovery copies.

Also clarify what happens when deleting a repository or account:
- Which data deletes immediately.
- Which data waits for retention expiration.
- On what cycle backups purge.
- Whether contractual deletion can be requested.
- Whether exports remain in internal systems.

### 7.4. Contracts and Vendor Assessment

Depending on organizational requirements, review:
- Data processing agreements.
- Confidentiality and ownership of source/reports.
- Subprocessor lists.
- Security assurances and relevant audit reports.
- Incident notification terms.
- SLAs and support commitments.
- Data retention and deletion terms.
- Business continuity/disaster recovery terms.
- Termination conditions and data export guarantees.

Vendor certifications provide partial evidence, never a substitute for evaluating configuration and actual usage.

## 8. Access Management

Inspection tools need enough permission to analyze repositories and update statuses, and no more than required.

### 8.1. SSO and MFA

Prefer integrating the organization's identity provider to:
- Centralize identity management.
- Enforce MFA.
- Automatically revoke access upon employee departure.
- Enforce group-based access policies.
- Minimize unmanaged local accounts.

Establish dedicated procedures for break-glass emergency accounts and service accounts.

### 8.2. RBAC and Least Privilege

Roles may include:
- **Viewer:** reads reports and dashboards.
- **Developer:** reads findings and updates permitted statuses.
- **Project maintainer:** configures projects and scopes.
- **Quality profile administrator:** manages rules and profiles.
- **Platform administrator:** administers the platform.
- **Auditor:** reads audit logs and evidence.
- **Service account:** executes scans or updates statuses via API.

Exact role names vary by product. Inspect actual permissions per role—especially rights to export source, alter gates, or suppress findings.

### 8.3. Service Account and Token Permissions

CI tokens should:
- Hold least-privilege scopes.
- Access only required projects/repositories.
- Have expiration dates or rotation processes.
- Be stored in a secret manager.
- Never appear in logs or build artifacts.
- Have an owner and audit trail.
- Be revoked when no longer used.

Avoid sharing one global admin token across all repositories when project-scoped permissions or workload identities are supported.

### 8.4. Periodic Access Reviews

Audit regularly for:
- Users who left the team.
- Dormant accounts.
- Expired or ownerless tokens.
- Over-privileged service accounts.
- Administrative roles granted outside standard approval flows.
- Repositories still linked via app integrations despite no longer needing scans.

Review access whenever team structures, repository ownership, or vendor integrations change.

## 9. Integrating with Git, CI, and Developer Workflows

A tool is effective only when feedback surfaces where developers work without adding unnecessary friction.

### 9.1. Git Hosting and PRs

Check support for:
- Receiving webhooks on pushes or PR creation.
- Analyzing branch heads and merge results.
- Attaching statuses to exact commit SHAs.
- Creating inline comments or summaries.
- Distinguishing new findings from existing findings.
- Handling forks and private repositories.
- Supporting merge queues if required by workflow.

Review permissions requested by Git Apps or OAuth integrations. An app requesting broad write rights may violate policy if it only needs source read and status-check write access.

### 9.2. CI/CD

Verify:
- Whether suitable CLIs, plugins, or APIs exist.
- Whether runners operate inside private networks.
- Whether builds submit reports in standard formats.
- Whether parallel scans and caching are supported.
- Whether pipelines separate scan failures from quality gate failures.
- Whether artifacts and reports bind to commit metadata.
- Whether merge-result and branch pipelines are supported.

Do not judge solely from a small-repository demo. Test real pipelines under production-like workloads and permissions.

### 9.3. IDEs and Local Feedback

IDE integration lets developers fix issues before pushing. Inspect:
- Whether plugins support active IDEs and versions.
- Whether local rules sync with server profiles.
- Whether offline execution works.
- Whether feedback is fast and low-noise.
- Whether monorepos and multi-module builds are handled.
- Whether source must be sent to external services.

IDE feedback should align with CI. Diverging rules between local editors and servers give developers conflicting signals.

### 9.4. APIs and Exports

APIs support:
- Portfolio dashboards.
- Syncing issues with ticket systems.
- Module- or team-level reporting.
- Exception management.
- Exporting findings and history.
- Integrating internal workflows.

Check rate limits, pagination, versioning, schemas, authentication, export completeness, and historical queryability.

## 10. Analytical Capability and Result Quality

A polished UI or extensive rule list does not guarantee suitability for a specific codebase. Test on real code and inspect outputs.

### 10.1. Language and Framework Coverage

Inspect:
- Languages and versions.
- Core frameworks and libraries.
- Build systems.
- Monorepos and multi-module structures.
- Generated code.
- Custom internal frameworks or wrappers.
- Legacy code.
- Dynamic language features.

Java support does not guarantee understanding of your project's frameworks and annotations. Test real code constructs.

### 10.2. Finding Quality

Evaluate:
- Do findings point to accurate locations?
- Do descriptions explain root causes clearly?
- Are common false positives prevalent?
- Are known defects missed?
- Does it distinguish bugs, vulnerabilities, hotspots, and smells?
- Does it support baselines and new-code analysis?
- Does finding identity persist across runs?
- Are mappings or exports available for migration?

Assemble a set of known findings from your codebase as a PoC reference benchmark.

### 10.3. Metric Consistency

When tools provide coverage, duplication, and complexity, inspect:
- Metric definitions.
- Source scope.
- Generated code handling.
- Formulas or counters.
- New-code calculations.
- Differences between full-branch and PR reports.
- Metric shifts across tool versions.

Do not compare coverage percentages across two tools if counting rules and scopes differ without normalization.

## 11. Scalability and Performance

The platform must sustain current workloads and projected growth.

### 11.1. Workload Metrics to Gather

Collect:
- Number of repositories.
- Number of developers and contributors.
- Daily PR or commit counts.
- Concurrent scan counts.
- Repository sizes.
- Module and language counts.
- Ratio of full scans to incremental/PR scans.
- Build and test durations.
- Scheduled scan frequencies.

One large repository running full scans on every push imposes a vastly different load from many small repositories running diff analyses.

### 11.2. Performance Metrics to Measure

- Queue wait times.
- Analysis durations.
- CPU and memory consumption.
- Storage growth rates.
- Report upload/download times.
- API latency and rate limits.
- Concurrent job limits.
- Timeout and retry rates.
- End-to-end latency until developers receive final statuses.

Evaluate P50, P95, and peak workloads rather than averages alone.

### 11.3. Capacity Planning

For self-hosted, plan worker, database, storage, and network capacity. For SaaS, check concurrency caps, quotas, rate limits, and overage pricing. For hybrid, evaluate both internal runner capacity and control-plane limits.

Never test solely under average load. PR volume often spikes before releases or after multi-team dependency updates.

## 12. Availability, Backups, and Recovery

Inspection checks often become required checks in merge policies. When the service goes down, PRs may stall or require emergency overrides.

### 12.1. Availability and SLAs

Verify:
- Whether SLAs cover the exact features needed.
- Maintenance windows and change notifications.
- Incident communication channels.
- Support response times.
- Retry or queuing behavior during service outages.
- Whether local scans can operate during central outages.

An SLA does not guarantee zero downtime. Teams must decide how pipelines respond when analyzers cannot return results.

### 12.2. Backups and Restore

For self-hosted or stateful internal components:
- Back up databases and report stores.
- Protect backups with access controls and encryption.
- Define retention policies.
- Test restores periodically.
- Document appropriate RPO and RTO targets.
- Verify consistency between databases and object storage.

For SaaS, ask the vendor about backup, recovery, retention, export, and customer-data restoration capabilities. Do not assume customers can self-restore full history.

### 12.3. Procedure When Inspection Is Unavailable

Establish a clear process:
1. Distinguish analyzer failures from code quality failures.
2. Perform bounded retries for transient errors.
3. Surface explicit Error/Unavailable statuses.
4. Assign an owner to resolve the outage.
5. Maintain an emergency waiver process if permitted by policy.
6. Record scope, approver, rationale, and waiver expiration.
7. Re-run scans and update statuses once service recovers.

Never silently bypass security or required checks whenever a service is unavailable. Emergency paths must remain governed and audited.

## 13. Total Cost of Ownership (TCO)

License fees are only part of costs. TCO must span acquiring, deploying, integrating, operating, securing, supporting, and exiting a solution over a multi-year horizon.

A reference model:

\[
TCO = L + I + P + S + G + M + E
\]

Where:

- \(L\): licenses or subscriptions.
- \(I\): infrastructure, compute, storage, and networking.
- \(P\): implementation and operational staffing.
- \(S\): security, compliance, and auditing.
- \(G\): integration, migration, and custom development.
- \(M\): maintenance, support, and downtime costs.
- \(E\): exit, export, and vendor transition costs.

Agree on a consistent horizon—such as 3 or 5 years—and distinguish one-time costs from recurring costs.

### 13.1. Licenses and Subscriptions

Pricing may scale by:
- Number of developers or users.
- Lines of code (LOC).
- Number of repositories/projects.
- Scan counts or analysis volume.
- Concurrency.
- Advanced security features.
- Retention or report history.
- Support tiers.
- Additional environments or tenants.

Verify how billable usage is counted. For instance, LOC licensing may count total codebase, new code, or other definitions—never assume.

### 13.2. Infrastructure

Self-hosted deployments may require:
- Compute for analyzers and runners.
- Databases.
- Object storage.
- Backup storage.
- Networking and load balancers.
- Logging/monitoring.
- Disaster recovery environments.
- Headroom capacity.

Hybrid setups may require maintaining internal runners while still paying cloud subscriptions.

### 13.3. Operational Staffing

Staffing costs are often overlooked. Estimates should include:
- Initial setup.
- User and permission administration.
- Tool and plugin upgrades.
- Investigating scan failures.
- Tuning rules and false positives.
- Managing baselines and exceptions.
- Supporting developers.
- Managing backups and restores.
- Security reviews and audits.
- CI and dashboard integrations.

Convert effort into realistic engineering hours and fully loaded costs across roles. Include platform engineers, security, developers, and support alongside administrators.

### 13.4. Integration and Migration Costs

Common costs include:
- Authoring pipeline templates.
- Connecting Git hosting and identity providers.
- Migrating projects, profiles, and baselines.
- Mapping rules and finding IDs.
- Exporting/importing exceptions.
- Building internal dashboards.
- Training and documentation updates.
- Running parallel systems during transition.
- Reconciling discrepancies between old and new tools.

### 13.5. Downtime and Workflow Disruption Costs

When inspection is a required check, downtime can cause:
- PR queues stalling.
- Delayed releases.
- Developers re-running pipelines.
- Platform teams handling emergency incidents.
- Manual waivers and audits.

Exact dollar values for every minute of downtime are unnecessary, yet operational impact should be recorded to compare options fairly.

## 14. Scenario-Based Cost Comparison

An illustrative comparison across cost categories:

| 3-Year Cost Category | Self-Hosted | Cloud/SaaS | Hybrid |
|---|---|---|---|
| Licenses/subscriptions | Licenses and support | Subscriptions/usage | Subscriptions plus internal component licenses if any |
| Infrastructure | Higher | Lower for control plane | Moderate |
| Operational staffing | Higher | Lower, though admin/governance still needed | Moderate to high |
| Integration | Varies with customization | Depends on connectors and APIs | Often requires extra data-flow integration |
| Security/compliance | Organization operates most controls | Vendor review and tenant configuration | Review both zones and connectivity |
| Downtime/DR | Organization bears more responsibility | Depends on SLA and vendor resilience | Shared responsibility |
| Exit/migration | Depends on formats and architecture | Must evaluate exports and lock-in | Potentially complex across two environments |

No dollar figures appear here because costs vary by product, scale, staffing, and infrastructure. Populate business cases with real quotes, workload metrics, and PoC effort estimates.

### 14.1. Model by Real Workload

Break estimates down by:
- Repository count.
- Billable lines of code.
- Daily PRs/commits.
- Concurrent scans.
- Language count.
- Report retention duration.
- Licensed user count.
- Environments and tenants.
- Runner counts and storage capacity.

Model three scenarios:
- **Low:** slow growth and steady workload.
- **Expected:** projected growth.
- **High:** peak workloads or rapid expansion.

Compare cost and performance across all three scenarios. The cheapest option today can become expensive once usage thresholds or staffing needs rise.

### 14.2. Cost per Unit of Work

Track unit economics such as:
- Cost per managed repository.
- Cost per developer.
- Cost per thousand analyses.
- Cost per inspected PR.
- Cost per developer feedback hour saved.

These metrics help compare options at different scales. Ensure denominators match: a full repository scan is not equivalent to a PR diff scan.

## 15. Vendor Lock-In and Portability

Vendor lock-in occurs when data, workflows, or configurations become deeply tied to one platform, making migration costly.

Common lock-in points:
- Proprietary finding IDs and fingerprints.
- Proprietary rule keys and quality profiles.
- Baselines and exceptions stored solely inside the platform.
- Custom dashboards and API schemas.
- CI workflows bound to proprietary plugins or actions.
- Incomplete export of historical reports.
- Licensing and data access constraints upon termination.

### 15.1. Reducing Lock-In

- Keep build and pipeline configurations in version control.
- Maintain mappings between internal finding IDs and external issue IDs.
- Export findings, reports, and exceptions periodically.
- Prefer documented exchange formats or APIs where feasible.
- Record commit metadata, tool versions, and profile revisions.
- Decouple CI business logic from proprietary plugins when possible.
- Version-control rule mappings and internal quality policies.
- Test export capabilities before signing contracts.

Standard formats like SARIF help exchange portions of analysis outputs, though they do not guarantee migrating full vendor history, workflows, baselines, configurations, or semantics. Test actual export/import flows.

### 15.2. Exit Plan

An exit plan should answer:
- What data can be exported?
- In what formats is data exported?
- Can finding identities be preserved?
- Can baselines and exceptions migrate?
- Are there API limits or export fees?
- How long does access remain after termination?
- Who owns migration execution?
- How long must systems run in parallel?
- When can the legacy system be retired?

An exit plan is not only for switching vendors—it verifies whether your organization retains portability over its data and workflows.

## 16. PoC Process for Tool Selection

A Proof of Concept (PoC) must test tools on representative workloads rather than relying on demos or a tiny repository.

### 16.1. Selecting Representative Samples

Pick repositories featuring:
- Primary languages and frameworks.
- Small, medium, and large sizes.
- Monorepo or multi-module layouts if applicable.
- Legacy code.
- PRs with substantial changes.
- Real tests and coverage reports.
- Known findings.
- High-security requirements if in scope.

You do not need the entire organization in a PoC. A well-chosen representative subset exposes major limitations early.

### 16.2. Preparing Reference Data

Create a reference benchmark containing:
- Known bugs.
- Confirmed security cases.
- Common false positives.
- Areas with characteristic coverage/duplication/complexity.
- Target modules requiring scans.
- PRs altering APIs or dependencies.
- Findings with known statuses and history.

A reference set keeps tool comparisons under controlled conditions.

### 16.3. Success Criteria

Example criteria:
- Analyzes all mandatory languages and modules.
- Detects key reference issues.
- Keeps false positives within triage capacity.
- Integrates PR statuses and CI.
- Associates reports with exact commit SHAs.
- Provides transparent scope and exclusions.
- Meets team feedback latency targets.
- Provides required APIs and exports.
- Satisfies least-privilege permissions.
- Security/data flows are approved.
- TCO fits budgets under expected and high scenarios.

Quantify criteria where possible and agree on them before running the PoC to prevent moving goalposts after seeing results.

### 16.4. Running Identical Workloads

For a fair comparison:
1. Use the exact same commit and source scope.
2. Supply identical test reports when coverage comes externally.
3. Document tool and profile versions.
4. Run both branch heads and PR/merge results if required.
5. Measure queue times and analysis durations.
6. Verify true/false findings against the reference set.
7. Test exports and mappings.
8. Inspect permissions and audits.
9. Estimate costs against actual usage.
10. Document limitations and untested gaps.

### 16.5. Look Beyond Vendor Demos

Demos typically showcase small repositories, ideal configs, and pre-staged flows. PoCs must validate:
- Real repositories.
- Real networks and proxies.
- Real identity providers or equivalent test setups.
- Real runners and CI.
- Actual policies and permissions.
- Simulated peak workloads.
- Analyzer failure or report upload failure scenarios.

## 17. Selection Scoring Matrix

After disqualifying options that violate hard constraints, use weighted scoring to compare remaining candidates.

Illustrative weights:

| Criterion | Illustrative Weight |
|---|---:|
| Detection quality and language coverage | 20% |
| Security, data residency, and access control | 20% |
| Git/CI/IDE integration | 15% |
| Reliability, performance, and scale | 15% |
| 3-year TCO | 15% |
| Reporting, APIs, and exportability | 10% |
| Support and operational experience | 5% |
| **Total** | **100%** |

Score each criterion on a consistent scale, such as 1–5, backed by PoC evidence. Total score:

\[
Score = \sum_{i=1}^{n} Weight_i \times Rating_i
\]

If weights use percentages, normalize calculations so totals are directly comparable. Scores aid decisions; hard constraints and unacceptable risks must still be handled separately.

### 17.1. Document Evidence for Every Score

Never assign a 5 simply because a feature appears in a brochure. Record:
- Feature tested.
- Repository/commit used.
- Measured results.
- Limitations.
- Vendor docs or commitments.
- Reviewer.
- Confidence level of the conclusion.

If unverified, mark "unknown" or "pending" instead of defaulting to an average score.

## 18. Context-Based Decision Examples

### 18.1. Organization with Sensitive Code and Strong Platform Team

Self-hosted can fit if the organization requires keeping source and reports on private networks and has capacity to operate databases, runners, backups, and upgrades. TCO must include platform staffing and DR.

### 18.2. Small Team Seeking Fast Feedback

Cloud/SaaS can fit if policy allows processing source/reports in supported regions, licensing fits budget, and Git/CI integrations match workflows. Still enforce SSO, least privilege, retention, and an exit plan.

### 18.3. Organization with Mixed Repository Sensitivity

Hybrid or tiered deployment by repository sensitivity makes sense. Restricted repositories use private runners/infrastructure; standard repositories use approved cloud services. Manage profiles and policies so results stay consistent.

### 18.4. Established CI with Internal Scanners

Retaining current analyzers is sensible if finding quality, rule coverage, and operations satisfy needs. Do not switch tools solely for a longer feature list. Weigh incremental benefits against migration, training, integration, and lock-in costs.

## 19. Post-Selection Implementation Plan

After selecting a tool, deploy in controlled stages:

1. **Design:** finalize architecture, data flows, identities, roles, runners, and retention.
2. **Pilot:** roll out to a handful of representative repositories.
3. **Baseline:** establish baselines, rule mappings, and controlled exceptions.
4. **Integration:** standardize CI templates, PR statuses, IDEs, and reports.
5. **Rollout:** expand by team or sensitivity tier.
6. **Operations:** establish monitoring, support, backups, and incident procedures.
7. **Review:** evaluate TCO, feedback latency, false positives, scope, and adoption after an initial operating period.

Never migrate all repositories at once before verifying scaling and mappings. Parallel runs help cross-check outputs, yet need an explicit end date and decommissioning criteria for legacy tools.

## 20. Pre-Selection Checklist

- [ ] Technical, workflow, and hard-constraint requirements documented.
- [ ] Representative repositories, languages, frameworks, and workloads selected.
- [ ] Self-hosted, cloud, and hybrid compared against actual responsibilities.
- [ ] Data flows mapped for source, diffs, reports, logs, and metadata.
- [ ] Data classified and data residency verified.
- [ ] Encryption, retention, deletion, and backups reviewed.
- [ ] SSO, MFA, RBAC, and least privilege meet requirements.
- [ ] Tokens and service accounts have owners, scopes, and rotation.
- [ ] Git, PR, merge result, CI, and IDE integrations tested.
- [ ] Analyzers support exact languages, frameworks, and build systems.
- [ ] Finding quality evaluated using a reference set.
- [ ] Coverage, duplication, and complexity definitions are clear.
- [ ] Scope, exclusions, and report freshness are verifiable.
- [ ] Performance tested under normal and peak workloads.
- [ ] SLAs, support, backups, and disaster recovery evaluated.
- [ ] TCO covers licenses, infrastructure, staffing, security, integration, and exit.
- [ ] Low, expected, and high cost scenarios modeled.
- [ ] APIs, exports, baselines, finding history, and exceptions are portable.
- [ ] Vendor lock-in and exit plan evaluated.
- [ ] PoC executed using identical workloads and agreed criteria.
- [ ] Hard constraints checked prior to weighted scores.
- [ ] Owners and plans assigned for rollout, operations, and post-deployment review.

Selecting a continuous inspection tool is a technical, data, operational, and financial decision. Self-hosted maximizes control yet demands operational staffing; cloud lowers platform maintenance yet requires assessing data boundaries, access controls, service limits, and vendor reliance; hybrid balances both yet adds integration complexity. Starting from hard constraints, mapping data flows, enforcing least privilege, calculating full TCO, and running PoCs on representative workloads empowers organizations to choose a solution that meets current needs while keeping costs, risks, and future portability under control.
