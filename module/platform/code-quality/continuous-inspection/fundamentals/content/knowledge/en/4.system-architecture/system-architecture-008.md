# Distinguishing Standalone Tools, Self-Managed Services, and Cloud Services

When bringing continuous inspection into a development workflow, teams must choose how analysis tools are delivered and where results are stored and managed. Some teams only need command-line tools running in an IDE or CI. Others need a centralized service to manage rules, quality profiles, quality gates, and analysis history. That service can be operated by the organization on its own infrastructure or consumed as a cloud service managed by a vendor.

These three models differ in responsibility split, data flows, and operational costs. The right choice depends on team size, security requirements, operational capacity, CI/SCM integrations, reporting needs, and required level of control. This lesson falls under **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, focusing on choosing an architecture to apply rules, quality profiles, and quality gates and track coverage, duplication, and complexity consistently.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish standalone analysis tools, self-managed services, and cloud services.
- Identify common components in a continuous inspection architecture.
- Describe the flow from source code to analysis results and quality gates.
- Compare operational responsibilities, security, integration, scalability, and costs across each model.
- Evaluate where source code, metadata, and reports are processed before selecting a service.
- Choose a model or hybrid approach suited to project constraints.

## 2. Three Deployment Models

### Standalone Tool

A standalone tool is an analysis program that can run directly on a developer's machine or inside a CI job without requiring a connection to a central analysis management server. The tool may be a CLI, an IDE plugin, or an analyzer invoked from build scripts. Results are typically printed to the terminal, written to report files, or exported in pipeline-readable formats.

For example, a CI job invokes a linter and a static analyzer, then stores JSON or SARIF reports as artifacts. Teams can use exit codes to fail the job when unacceptable conditions are found.

Common characteristics:

- Installed and executed close to source code or the build environment.
- Fast feedback, easy to integrate into scripts, hooks, and IDEs.
- Can operate in internal networks or connectivity-restricted environments.
- The team is responsible for installation, version upgrades, configuration management, and aggregating results across runs.
- Centralized management, long-term history, and dashboards depend on extra systems the team builds or integrates.

"Standalone" describes how the tool executes without requiring a central analysis service. It does not mean the tool is necessarily free, open-source, or never transmits external data. Check licenses, plugin behavior, and telemetry policies for each product.

### Self-Managed Service

A self-managed service is a centralized analysis system installed and operated by the organization on infrastructure it controls, such as data center servers, virtual machines, or clusters in a private cloud account. Developers run scanners in IDEs or CI and send results to the service. The service stores projects, rules, quality profiles, quality gates, issues, and analysis history.

Common characteristics:

- The organization controls deployment location, networking, storage, access policies, and upgrade schedules.
- Can centralize configurations and results across multiple repositories, teams, and pipelines.
- Can connect to SCM, CI systems, enterprise authentication, and work tracking tools over internal networks.
- The organization is responsible for infrastructure, patches, backups, recovery, monitoring, capacity, availability, and upgrades.
- Requires personnel with expertise in operating the service and troubleshooting incidents.

Self-managed does not necessarily mean hosting physical servers in an office. A service running on cloud infrastructure owned and administered by the organization is still self-managed. The key distinction is who operates the platform and who controls the deployment environment.

### Cloud Service (SaaS)

A SaaS cloud service is operated by a vendor on their infrastructure. The organization signs up for the service, sets up the organization and projects, grants access permissions, connects SCM/CI, and submits analysis data via product-supported mechanisms.

Common characteristics:

- The vendor manages most infrastructure, platform updates, availability, and service scaling.
- Teams can get started quickly without provisioning and maintaining dedicated analysis servers.
- Easy access to dashboards and centralized management via a web interface.
- The organization remains responsible for access control, rule configs, quality gates, tokens, integrations, and selecting which data is uploaded.
- Requires evaluating where data is stored and processed, geographic regions, terms of service, retention windows, data deletion procedures, and compliance requirements.

Using SaaS does not automatically mean all source code is uploaded to the vendor. Some architectures transmit only results, metadata, or partial data; some scanners require uploading or processing code in specific environments. Verify technical documentation and data policies of the specific product before drawing conclusions.

## 3. Reference Architecture of Continuous Inspection

A system typically includes the following logical components, though packaging differs across tools:

| Component | Role |
|---|---|
| **Repository / SCM** | Stores source code, commits, branches, and change info to define analysis scope. |
| **IDE or local scanner** | Provides feedback as developers write code or run local checks. |
| **CI pipeline** | Coordinates build, tests, scanner, and verification steps on commits or PRs. |
| **Analysis engine / scanner** | Reads code, applies rules, gathers results, and produces analysis reports. |
| **Analysis service** | Manages projects, rules, quality profiles, quality gates, issues, and history when the architecture includes a central server. |
| **Database / storage** | Stores configuration, results, and historical data per service design. |
| **PR integration / dashboard** | Displays gate status, reports, annotations, and trends for the team. |

Typical flow when a PR is created:

```mermaid
flowchart TD
    A[Developer modifies code and pushes branch] --> B[SCM emits PR event]
    B --> C[CI checks out code and determines baseline]
    C --> D[Build and tests]
    D --> E[Scanner runs with quality profile]
    E --> F[Analyze code and produce results]
    F --> G[Analysis service or report processor]
    G --> H[Evaluate quality gate]
    H --> I[Status and reports on PR]
    I --> J[Developer and reviewer address warnings]
```

In a standalone model, result processing may stay directly inside the CI job: the tool produces reports and the pipeline checks exit codes or runs scripts to decide status. In a centralized-service model, the scanner sends results to the analysis service; the service computes or stores results, applies the quality gate, and reports status back to CI/PR via product integrations.

A product can combine models. For example, the scanner is a CLI running on organizational runners while storage and dashboards live in SaaS. Or the scanner runs in internal CI and submits results to a self-managed service. Therefore, classify separately where the scanner runs, where results are processed/stored, and who operates each component.

## 4. Comparing the Three Models

| Criterion | Standalone Tool | Self-Managed Service | Cloud Service |
|---|---|---|---|
| Execution location | Local machine or CI runner. | Scanner on local machine/runner; service on organizational infrastructure. | Scanner per vendor-supported architecture; SaaS platform operated by vendor. |
| Configuration management | Usually via config files, scripts, or IDE settings; must sync across repositories. | Centralized on service; profiles/gates can attach per project. | Centralized via tenant or organization on SaaS platform. |
| History and dashboards | Requires artifacts or external systems. | Service stores history and provides dashboards. | Typically built into the service. |
| Platform operations | Team manages tool installation and updates in each environment. | Organization manages infrastructure and application. | Vendor manages infrastructure and platform; customer manages usage configuration. |
| Environment control | High where executed, though results scatter without an aggregation system. | High over deployment location, networking, and storage. | Depends on vendor features, contracts, and configuration. |
| Initial setup | Often simple for a single repository or small team. | Requires provisioning infrastructure, installation, and operations. | Typically fast if connectivity and data policies are satisfied. |
| Scaling | Scales via runners, scripts, or extra reporting systems. | Organization must plan capacity and scale the service. | Vendor manages most scaling; limits depend on service tier. |
| Costs to account for | Licenses if any, integration time, and script maintenance. | Infrastructure, storage, operational staffing, licenses, and redundancy. | Subscription/usage, integration, tenant administration, and ancillary costs. |

No single model is best for all cases. Standalone tools fit when fast local feedback and lightweight checks are needed. Self-managed services fit when a centralized platform is required alongside strict environment control. SaaS fits when reducing platform operational burden is desirable and data, network, and contractual requirements permit.

## 5. Operational and Governance Responsibilities

Choosing a model also defines how responsibilities are split. Without clear ownership, tasks such as upgrading scanners, handling expired tokens, or backing up data can slip through the cracks.

| Activity | Standalone Tool | Self-Managed Service | Cloud Service |
|---|---|---|---|
| Scanner install and CI integration | Development / DevEx team. | Development / DevEx team. | Development / DevEx team per vendor instructions. |
| Scanner version management | Development / DevEx team. | Development / DevEx team; coordinate compatibility with server. | Development / DevEx team per supported compatibility matrix. |
| Operating analysis server | No central server required. | Platform / SRE / operations team. | Vendor. |
| Service backup and recovery | Needed only if team builds custom storage. | Organization operations team. | Vendor per SLA; customer must understand data export and restore capabilities. |
| Rules, profiles, and gates | Code quality owners / DevEx via configuration. | Code quality owners configure; operations maintains platform. | Code quality owners configure within tenant. |
| Accounts, tokens, and access control | Team manages secrets per environment. | Organization manages authentication, secrets, and RBAC. | Organization manages identity, tokens, and permissions; vendor operates platform layer. |
| Platform incidents | Team handles tool runtime environment. | Organization operations team. | Vendor handles platform; customer handles integrations and configuration. |

Document these responsibilities in an operating model or service ownership guide. For instance, the Platform team owns server upgrades and backups; DevEx manages scanner versions in pipelines; development teams fix issues and maintain tests; security owners review permissions and outbound data.

## 6. Security and Data Flows

Quality inspection results can contain sensitive details. Issue reports can reveal system structure, module names, internal paths, code snippets, or security weaknesses. SCM and CI integration tokens can also grant broad permissions if misconfigured.

Before choosing a model, map the data flow and answer these questions:

- **What data is processed?** Source code, diffs, repository names, branches, commits, issue findings, coverage reports, logs, user info, or project metadata?
- **Where is data processed?** Developer workstations, CI runners, internal servers, private VPCs, or vendor infrastructure?
- **What data leaves the organization's network?** Metadata only, reports, or full source code? Are temporary files or logs uploaded?
- **Who has access?** Developers, reviewers, admins, vendors, or integrated systems?
- **How long is data retained?** Are there deletion, export, backup, and restore mechanisms?
- **How are secrets managed?** Do tokens follow least privilege, appropriate expiration, secret manager storage, and revocation?

### Measures to Consider

1. **Restrict permissions.** Use dedicated tokens per integration scoped to the exact repositories and required permissions. Avoid using personal admin accounts as CI tokens.
2. **Protect transit and storage.** Verify transport encryption, data-at-rest encryption, and key management against organizational standards.
3. **Access control.** Integrate SSO/SCIM where available, assign appropriate roles, and review permissions periodically.
4. **Data governance.** Verify data residency, retention periods, telemetry, subprocessors, and deletion workflows under contract/policy.
5. **Protect logs and artifacts.** Keep secrets, out-of-scope source code, and vulnerability details out of public pipeline logs.
6. **Audit tracking.** Log changes to rules, quality profiles, quality gates, access permissions, and major exceptions.

For SaaS, assess actual data processing terms and configurations rather than relying solely on the label "cloud." For self-managed, keeping data inside organizational infrastructure does not automatically guarantee security; the organization must still patch, enforce access control, monitor, back up, and secure networks. For standalone tools, inspect both artifact reports and any outbound data sent by plugins/CLIs.

## 7. Integration with IDE, CI, SCM, and Quality Gates

Deployment model does not alter quality goals: rules and result interpretation must stay consistent across key checkpoints.

### IDE and Developer Machines

IDEs typically use plugins or local analyzers to surface warnings close to code authoring time. If an analysis service exists, plugins can sync rules or pull project metadata from the server. With standalone tools, teams must manage plugin versions and configuration so results do not diverge significantly from CI.

### CI and PRs

CI is where reproducible checks execute in a controlled environment. Pipelines usually check out the right branch and baseline, run build/tests, invoke the scanner, and publish reports or submit results to the analysis service. PR integration displays quality gate status so authors and reviewers see which conditions failed.

### Post-Merge

After merging, main-branch pipelines can run analysis to update overall reports and establish new baselines. Centralized services simplify dashboards and trend tracking for coverage, duplication, and complexity. With standalone tools only, teams must store artifacts and aggregate data separately to compare across runs.

### Keeping Results Consistent

- Use scanner versions and configs compatible with the analysis service.
- Manage rules and quality profiles under change control; announce changes affecting projects.
- Accurately define source, test, generated code, and exclusion directories.
- Configure SCM/baselines to evaluate new code accurately.
- Focus quality gates on measurable, meaningful project conditions.
- Retain artifacts or history long enough to investigate issues and compare trends.

## 8. Strengths and Risks of Each Model

### Standalone Tool

**Best suited when:** small teams, a few repositories, fast checks in IDE or CI are needed, environments cannot send data externally, or teams want to start with basic rules.

**Risks to manage:** configurations easily drift across repositories; tool versions can diverge across machines; reports and issues lack centralized history; teams must build dashboards, result aggregation, and quality gate enforcement themselves if needed.

### Self-Managed Service

**Best suited when:** organizations need centralized management across multiple teams and repositories, require control over data location or networking, need internal auth integration, and have capable operations teams.

**Risks to manage:** the service can become a shared single point of dependency; capacity and availability planning are required; server upgrades may force scanner upgrades; untested backups can lose history; operations consume time without clear ownership.

### Cloud Service

**Best suited when:** organizations want rapid rollout, prefer not to operate analysis servers, need on-demand scalability, and data terms satisfy policy.

**Risks to manage:** dependency on connectivity and vendor; tier limits, quotas, or features may constrain pipelines; service changes lie partly outside organizational control; plans are needed for data export, contract changes, outages, and vendor migration.

Do not choose based on feature count alone. Evaluate total cost of ownership (TCO), including licenses/subscriptions, infrastructure, staffing, integration effort, support, storage, security, and downtime costs.

## 9. Example Architecture in an Organization

Suppose an organization has multiple repositories, centralized CI pipelines, and team-based access control requirements. The Platform team wants a shared quality dashboard; development teams need immediate feedback in IDEs and on PRs.

One approach could be:

1. Developers run IDE plugins or CLIs aligned with the organization's quality profile.
2. When a PR is opened, the CI runner fetches code, runs tests, and invokes the scanner.
3. The scanner submits results to the central analysis service.
4. The service applies the quality profile and quality gate, storing issues and history.
5. SCM integration displays gate status and reports inside the PR.
6. After merge, main-branch pipelines update overall results; dashboards track coverage, duplication, and complexity trends.

If data cannot leave controlled environments, the organization can consider self-managed hosting inside a private network. If policy allows SaaS and the Platform team wants less operational overhead, SaaS can be paired with scanners running on organizational runners if supported by the product. If needs are limited to linting and a few local rules, standalone tools may suffice without deploying a central service right away.

```mermaid
flowchart LR
    DEV[Developer / IDE] --> SCM[SCM: repository and PR]
    SCM --> CI[CI runner]
    CI --> SCAN[Scanner]
    SCAN --> SVC[Analysis service]
    SVC --> DB[(Analysis storage)]
    SVC --> GATE[Quality gate]
    GATE --> PR[PR status / report]
    SVC --> DASH[Dashboard and trends]
```

This diagram is a reference architecture. In a specific product, scanner and service may be combined, certain data may be processed directly inside CI, or results may be forwarded through an integration agent. Check the product's deployment documentation before translating a conceptual diagram into production config.

## 10. How to Choose a Model

Evaluate in the following order:

1. **Identify data and compliance requirements.** Can code or results leave the organization? Are there data residency, retention, audit, or deletion mandates?
2. **Identify centralization needs.** Does one team only need a local linter, or do multiple teams need shared profiles, gates, dashboards, and history?
3. **Assess operational capacity.** Does the organization have a team responsible for upgrades, backups, monitoring, and incident response for a self-managed service?
4. **Assess integrations.** Does the scanner support existing languages, build systems, CI, SCM, IDEs, and PR workflows?
5. **Assess scale and availability.** How many concurrent analyses must pipelines run? What HA, recovery, and SLA targets are needed?
6. **Calculate total cost.** Include platform cost, licenses, staffing, integration, security, and future migration effort.
7. **Pilot with a representative team.** Measure pipeline duration, warning usefulness, integration stability, and ease of operations before scaling out.

A decision may combine multiple models. For example, use a standalone CLI for fast pre-commit checks while submitting PR analyses to a central service. What matters is defining an unambiguous source of truth for rules, quality profiles, quality gates, and result history so teams do not receive conflicting verdicts.

## 11. Pre-Deployment Checklist

### Architecture and Ownership

- [ ] Defined where the scanner executes and where results are processed/stored.
- [ ] Assigned who operates each component and who owns quality configuration.
- [ ] Defined behavior when the service or connectivity is disrupted.
- [ ] Evaluated scalability, backups, recovery, and monitoring if using a central service.

### Data and Security

- [ ] Inventoried processed data and data leaving the organizational network.
- [ ] Checked data residency, retention periods, telemetry, and data processing terms.
- [ ] Tokens follow least privilege, are stored securely, and can be revoked.
- [ ] Access control, audit logging, and data deletion policies are defined.

### Integration and Quality

- [ ] Scanner is compatible with project IDEs, CI, SCM, and languages.
- [ ] Rules, quality profiles, and quality gates have clear owners.
- [ ] Baselines and new code scopes are configured accurately.
- [ ] Coverage, duplication, and complexity are reported over meaningful scopes.
- [ ] Results on PRs and main branches are traceable and comparable.

### Cost and Operations

- [ ] Calculated subscriptions/licenses, infrastructure, staffing, and support costs.
- [ ] Established an upgrade procedure for scanners and services.
- [ ] Prepared contingency plans if vendor alters features, quotas, or terms.
- [ ] Planned data export and migration paths should the model need to change.

## 12. Conclusion

Standalone tools help teams start with local checks and simple CI. Self-managed services offer a centralized platform with high environmental control, coupled with organizational operational responsibility. Cloud services reduce platform management overhead but demand careful assessment of data handling, contracts, access controls, and vendor dependency.

For continuous inspection to operate sustainably, inspect the entire architecture from where the scanner runs, where results are processed and stored, to how quality gates report back to PRs. Choose the model fitting real constraints, assign clear ownership, and keep rules, quality profiles, baselines, and quality gates consistent across checkpoints.
