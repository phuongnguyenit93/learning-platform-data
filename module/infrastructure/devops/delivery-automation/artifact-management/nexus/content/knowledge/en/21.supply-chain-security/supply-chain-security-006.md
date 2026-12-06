# Evaluating Sonatype Lifecycle and Repository Firewall Integration by License

> **Chapter:** Supply Chain
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Evaluating integration capabilities of Sonatype Lifecycle and Repository Firewall with Nexus Repository; verifying entitlements, versions, architecture, control points, CI/CD, quarantine, and acceptance criteria.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Distinguish the goals and enforcement points of Sonatype Lifecycle versus Repository Firewall.
2. Read entitlements by subscription/license, deployment model, Nexus version, and IQ Server version.
3. Verify self-hosted and cloud integration prerequisites before designing deployments.
4. Architect dependency controls spanning proxy repositories through build pipelines and releases.
5. Configure policies, audits, quarantine, waivers, and workflows for blocked components.
6. Check format, connector, CI integration, and feature limits against compatibility matrices.
7. Build PoCs, test matrices, and acceptance checklists without assuming every license unlocks every feature.

**Principle:** Nexus Repository manages and distributes artifacts; Lifecycle assesses application/component risks across development stages; Repository Firewall controls new components entering proxy repositories. Both products complement each other, yet their entitlements, architectures, and enforcement points differ.

## 2. Distinguishing Lifecycle and Repository Firewall

| Aspect | Sonatype Lifecycle | Repository Firewall |
| --- | --- | --- |
| Primary goal | Analyze application components, vulnerabilities, licenses, and policies across SDLC | Block/quarantine risky components before download via proxy repositories |
| Primary control point | Source/development, build, stage, and supported integrations | Proxy repository requests when new components are fetched from upstream |
| Inputs | Dependency graphs, manifests/lockfiles, build outputs, or project/application scans | Components requested through protected proxy repositories |
| Outputs | Policy evaluations, violations, reports, and continuous monitoring per license/integration | Audit results, quarantine, releases/waivers, and repository-level enforcement |
| Primary users | Developers, AppSec, release/security teams | Repository admins, AppSec, developers/consumers |
| Value with Nexus | Connects application analysis results with artifact governance | Blocks policy-violating new components before reaching consumers |

Lifecycle answers what risks an application carries across SDLC stages. Firewall prevents new risky components from entering proxy repositories. Previously cached components or pre-resolved applications still require appropriate policy/monitoring management; do not view Firewall as a full source-code rescan.

### 2.1. Two Control Flows

```mermaid
flowchart TD
    SRC[Source and manifest] --> BUILD[Build and dependency resolve]
    BUILD --> LIFE[Lifecycle evaluation]
    LIFE --> GATE{Policy result?}
    GATE -->|Pass or approved| RELEASE[Build and release workflow]
    GATE -->|Fail| FIX[Remediate or request waiver]
    FIX --> BUILD
    DEV[Developer or CI client] --> PROXY[Nexus proxy repository]
    PROXY --> FW[Repository Firewall evaluation]
    FW -->|Compliant| CACHE[Cache and serve component]
    FW -->|Violation| QUAR[Quarantine]
    QUAR --> REVIEW[Security review and waiver decision]
    REVIEW -->|Approved waiver/release| CACHE
    REVIEW -->|Rejected| DENY[Keep blocked]
```

This is a conceptual model. Exact steps and statuses depend on license, IQ Server version, repository format, policies, and integrations.

## 3. Components and Roles in the Architecture

### 3.1. Nexus Repository

Nexus is the artifact repository manager. It provides hosted/proxy/group repositories and serves as the endpoint used by Maven, npm, Docker, and other clients. When Firewall is enabled, connected repositories submit component information to IQ Server for policy evaluation.

### 3.2. Sonatype IQ Server

IQ Server is the execution platform behind Lifecycle and Repository Firewall. Solutions available in the UI and API depend on installed licenses. IQ Server does not automatically turn every Nexus repository into an enforcement point: valid entitlements, connectivity, and protected repository configuration are required.

### 3.3. Lifecycle Integrations

Lifecycle integrates with CI/CD, SCM, IDEs, build tools, or other stages per the supported list. Integrations evaluate applications/projects against policies and return summaries/reports or connector-specific outcomes. Feature matrices vary by platform, deployment, and plugin version.

### 3.4. Repository Firewall Integration

Firewall connects artifact repositories to IQ Server and evaluates components first requested via proxies. When a policy violation occurs and quarantine/enforcement applies, the component is quarantined and blocked from download via the protected proxy until resolved through workflow.

Firewall does not replace Nexus roles/privileges, source secret scanning, or release pipeline controls.

## 4. Verifying Entitlements and Licenses

Do not start by installing plugins or toggling policies. First confirm the exact subscription, license file, deployment model, and component versions.

### 4.1. Entitlement Scenarios to Distinguish

Current Sonatype documentation describes the following primary conditions for integrating Firewall with Nexus:

| Deployment | Firewall Entitlement | Published Infrastructure Requirements |
| --- | --- | --- |
| Nexus Repository Pro+ Cloud | Firewall included in Pro+ subscription | Sonatype operates cloud tenant/IQ integration per subscription |
| Nexus Repository Pro Cloud | Requires add-on Repository Firewall license/entitlement | Confirm IQ tenant is licensed for Firewall |
| Nexus Repository Pro+ self-hosted | Pro+ includes Firewall entitlement starting with Nexus Repository 3.97.0 | Install separate IQ Server 208+, apply Pro+ license to IQ Server, and connect to Nexus |
| Nexus Repository Pro self-hosted | Requires add-on Repository Firewall license | IQ Server 134+ and Nexus Repository 3.38.1+ per published minimum requirements; requires connection and repository config |

**Note:** These are minimum versions published in Firewall documentation, not recommendations to run old releases. Check release notes/compatibility for your exact version and upgrade via supported paths. For Pro+ self-hosted below Nexus 3.97.0, documentation states the instance behaves like Nexus Repository Pro until upgraded along the supported path.

### 4.2. Lifecycle Entitlement and Nexus Integration

Lifecycle is a separate entitlement. Sonatype's integration matrix states that Lifecycle integrations require a license; integrating Lifecycle with Nexus Repository requires a Sonatype Lifecycle or Repository Firewall license alongside Nexus Repository Pro. This does not imply every integration supports every feature, or that installing a license makes all connectors appear automatically.

Before purchasing/deploying, confirm:

1. Does the subscription include Lifecycle, Firewall, or both?
2. Which IQ Server/tenant does the `.lic` license apply to?
3. Does Nexus Repository have the appropriate Pro edition?
4. Does self-hosted IQ Server meet minimum versions and the compatibility matrix?
5. Do plugin/CLI/CI integration versions support your CI platform and desired features?
6. Are the repository formats to protect included in the supported ecosystem/proxy list?
7. Are entitlements included for namespace confusion protection, policy-compliant component selection, webhooks, or advanced features needed?
8. Does the license enforce contractual limits on applications, users, tenants, nodes, or environments?

### 4.3. Distinguishing License Files from Software Versions

Licenses determine entitlements; software versions determine technical capabilities and compatibility. Both conditions must hold. A Pro+ license does not magically add features to an older Nexus release that were introduced later. Conversely, upgrading Nexus/IQ Server does not grant a license for Lifecycle or Firewall.

Do not infer license pricing, seat counts, application limits, or contract features from public guides. Commercial terms must be verified against quotes/order forms, the customer portal, or your Sonatype account team.

### 4.4. License Inventory Sheet

| Item | Where to Verify | Value to Record |
| --- | --- | --- |
| Nexus edition/subscription | License view or customer contract | Community/Pro/Pro+ and entitlements |
| Nexus version | About/instance status | Version/build |
| IQ Server version | IQ Server status | Version/build |
| IQ Server license | Product license view | Lifecycle/Firewall solution entitlements |
| Deployment | Cloud/self-hosted | Tenant/instance and region |
| CI integration | Compatibility matrix | Product, plugin/CLI version, supported features |
| Protected repository | Firewall configuration | Format, repository name, enabled/quarantine |
| Support owner | Contract/operations | Team and contact |

Store license files securely; never commit license files or IQ credentials into source control.

## 5. When to Integrate Lifecycle

Lifecycle fits organizations seeking dependency risk evaluation at the application level across SDLC stages rather than only inspecting individual components at proxy download time.

Typical scenarios:

- Pull requests/builds require policy evaluation prior to merge or publish;
- Release pipelines require violation reports and policy pass/fail gates;
- AppSec needs to track components/versions/licenses across many applications;
- Security teams need continuous monitoring when intelligence or policies change;
- Developers need visibility into which dependencies violate policy and appropriate remediation.

### 5.1. Typical Workflow

1. Define the application ID and policies in IQ Server.
2. Connect SCM/build pipelines using a supported integration/CLI.
3. Collect dependency graphs/manifests as supported by the integration.
4. Submit evaluation requests to Lifecycle.
5. Read policy results, severities, licenses, and violation details.
6. Enforce quality gates per approved policy.
7. Generate reports/evidence bound to commits, builds, and releases.
8. Continuously monitor applications where supported by license and integration.

Do not enforce one global fail threshold without distinguishing policies, stages, and application types. Design policies with owners, severities, waiver expirations, and remediation guidance.

### 5.2. CLI CI Example

Illustrative example of invoking a CLI integration; exact binaries, flags, and authentication must follow documentation for your exact version:

```bash
# Conceptual example: use the provided CLI configured securely in CI.
nexus-iq-cli -i application-id ./build-artifact-or-project
```

Do not treat the command above as universal syntax for every integration. Some CI plugins use dedicated UI/step configurations; consult Sonatype CLI/CI platform documentation for exact commands and flags. Credentials should be injected from secret managers or CI credential bindings.

### 5.3. Policy Evaluation Does Not Mean Firewall Quarantine

Lifecycle evaluation can fail builds/releases at a pipeline policy gate. That outcome does not automatically mean the Nexus proxy quarantined the component. Firewall is a separate capability tied to proxy repositories, policies, and quarantine options. Designs must specify where each gate runs and who handles it.

## 6. When to Integrate Repository Firewall

Firewall fits when you want to evaluate public components requested through Nexus proxies before distributing them to developers/builds.

High-level flow:

1. Client requests a package/version through a Nexus proxy.
2. Nexus fetches the component from remote as needed.
3. Firewall/IQ Server evaluates the component against the proxy's policies.
4. Repository stores the evaluation result for the component.
5. If the component violates policy and quarantine is enabled, it is quarantined and blocked from download through that proxy.
6. Security reviews violations and decides to keep blocked, waive, or release per workflow.

Firewall focuses on new components entering proxies. Best practices recommend allowing existing dependencies currently used by builds before enabling broad enforcement, then preventing new risks from entering repositories. Components already present when protection is enabled may be audited; do not assume all existing components are quarantined automatically.

### 6.1. Repositories to Protect

Select exact proxy repositories matching supported formats/upstreams. Do not enable broadly assuming every repository, remote, or arbitrary binary receives identical scanning.

For each proxy, record:

- Repository name and format;
- Remote URL/upstream;
- Teams/applications consuming the repository;
- Whether the Firewall capability is connected;
- Assigned policies;
- Whether the quarantine option is enabled;
- Supported ecosystem/hash or request-matching behavior;
- Waiver owner and notification channel.

### 6.2. Hash-Based Matching vs. Request-Based Matching

Firewall does not identify every ecosystem identically. Current documentation specifies hash-based matching for Maven, npm, PyPI, NuGet, RubyGems, and Docker; some other formats use request-based matching. Supported ecosystems and minimum versions evolve over time.

Therefore, PoCs must verify:

1. Are formats/upstreams on the current supported list?
2. Is matching hash-based or request-based?
3. Are component identifiers/versions accurately recognized?
4. Is metadata/manifest sufficient for evaluation?
5. How are Unknown components handled?

Do not interpret request-based matching as full byte-level hash verification. Do not treat Raw proxy support as general-purpose malware scanning for arbitrary files.

### 6.3. Quarantine and Release

When policy detects a violating component and quarantine is configured, clients receive a download error with component/violation details depending on client and integration. The component remains blocked on the protected proxy until reviewed and released/waived per policy.

Handling workflow:

1. Record component coordinates, version, repository, requester/build, and violation.
2. Inspect evidence: malware, vulnerability, license, integrity, or namespace risk.
3. Identify which applications consume the component.
4. Choose remediation: upgrade version, swap dependency, wait for upstream fix, or remove package.
5. If business cases accept risk, request a scoped waiver with approver, rationale, and expiry.
6. Execute release/waiver through the supported Firewall workflow.
7. Verify client re-download and audit-log the decision.

Never tell developers to bypass the proxy by downloading directly from the Internet. That eliminates control points and auditability.

## 7. Self-Hosted and Cloud Integration Architecture

### 7.1. Self-Hosted

A self-hosted architecture may include:

```mermaid
flowchart LR
    DEV[Developer and CI clients] --> NX[Nexus Repository Pro]
    NX --> IQ[Sonatype IQ Server]
    CI[CI pipeline] --> IQ
    IQ --> INT[Sonatype intelligence and policy]
    NX --> STORE[Blob store and database]
    IQ --> IQDATA[IQ data and configuration]
```

Nexus and IQ Server are distinct operational components in self-hosted Firewall. Plan sizing, TLS, routing, backups, monitoring, and upgrades for both. URLs, credentials/tokens, and repository connections must align with the deployment.

### 7.2. Cloud

In cloud deployments, Sonatype manages corresponding services and ties entitlements to tenants/subscriptions. Do not apply self-hosted IQ Server setup checklists to cloud tenants if cloud documentation specifies a different connection workflow.

Cloud and self-hosted deployments can differ in feature parity, plugin availability, and responsibilities. Check deployment-specific documentation and compatibility matrices.

### 7.3. Network and Trust

Verify:

- Nexus can reach the IQ Server endpoint over TLS;
- IQ Server can reach required Sonatype intelligence/services per deployment;
- Proxies/reverse proxies/firewalls permit required traffic;
- Certificate chains and hostnames are valid;
- Connection credentials use proper tokens/service identities rather than personal accounts;
- Clocks are synchronized to correlate requests, evaluations, and audits;
- IQ admin endpoints are not exposed to the public Internet outside approved architecture.

For air-gapped environments, dedicated entitlements and intelligence update workflows are required; do not assume an online license automatically covers disconnected setups. Check SAGE/air-gapped licensing and update workflows with Sonatype.

## 8. Matrix: Choosing Lifecycle, Firewall, or Both

| Requirement | Lifecycle | Repository Firewall | Recommendation |
| --- | --- | --- | --- |
| Scan application dependency graphs in builds | Yes | Not primary goal | Lifecycle |
| Policy gates for pull requests/builds/releases | Yes, per integration | Does not replace build gates | Lifecycle |
| Prevent new violating components from entering proxies | Not primary enforcement point | Yes | Firewall |
| Quarantine components fetched from upstream | No | Yes | Firewall |
| Continuous risk monitoring at application level | Yes, per entitlement | Does not replace app monitoring | Lifecycle |
| Review/waive quarantined components | Not primary workflow | Yes | Firewall |
| Combine pre-cache and pre-release controls | Yes | Yes | Both where licenses/workflows permit |

### 8.1. Maturity-Based Rollout Pattern

**Phase 1 — Observe:** connect, audit repositories, and run Lifecycle evaluations without broad blocking. Inventory existing dependencies and identify false positives.

**Phase 2 — Selective Enforcement:** enable quarantine on a subset of proxies with clear owners and consumers; start with high-risk policies, waiver workflows, and developer notifications.

**Phase 3 — CI/CD Policy Gates:** enable Lifecycle integrations at key stages, defining thresholds, exception expirations, and reporting.

**Phase 4 — Expand:** broaden repository/application coverage after measuring false positives, latency, waiver volume, blocked components, and operational load.

Do not turn on blocking for every policy organization-wide on day one. Existing builds may depend on flagged versions; changes require migration plans.

## 9. How to Read License and Feature Matrices

Feature matrices are living documents; each row may depend on multiple simultaneous conditions.

### 9.1. Distinguishing Entitlements by Product Name

- **Lifecycle:** grants access to analysis and integration capabilities matching the Lifecycle license.
- **Repository Firewall:** grants Firewall capabilities; requires Nexus Repository compatibility and IQ Server/artifact repository configuration for full functionality.
- **Nexus Repository Pro/Pro+:** repository manager entitlements and add-on features; does not automatically equate to full Lifecycle.
- **Pro+ subscription:** per current documentation, starting in Nexus Repository 3.97.0, Pro+ includes both Nexus Repository and Repository Firewall entitlements; self-hosted still installs IQ Server 208+ separately and connects it.

### 9.2. Features Depend on Multiple Conditions

| Feature/Workflow | What to Verify |
| --- | --- |
| Lifecycle CI policy evaluation | Lifecycle license, CI platform/plugin version, IQ Server compatibility |
| Lifecycle + Nexus integration | Lifecycle or Firewall license with Nexus Repository Pro per capability matrix |
| Firewall quarantine | Firewall entitlement, Nexus/IQ versions, repository connection, and quarantine configuration |
| Namespace confusion protection | Entitlement, Nexus version, and specific format support |
| Policy-compliant component selection | Supported ecosystem/repository, feature entitlement, and version |
| Automatic quarantine release | Policy/feature availability, version, and workflow configuration |
| Firewall webhooks | Entitlement, version, event support, and endpoint security |
| Hash-based evaluation | Format on supported list and implementation version |

Do not generalize feature availability from a check mark under another product. Consult capability matrices, release notes, and individual feature documentation.

### 9.3. Pre-Contract Checks

Include specific use cases in quote/technical validation requests:

1. Number of Nexus instances and deployment model.
2. Number of IQ Servers/tenants and non-production environments.
3. Required Lifecycle analysis stages: develop, source, build, stage, continuous monitoring.
4. Firewall proxy repositories and package formats to protect.
5. Namespace confusion, policy-compliant selection, webhooks, waivers, and reporting.
6. CI platforms, SCM, build tools, plugin/CLI versions.
7. Air-gapped/disconnected requirements.
8. HA, disaster recovery, support/SLA, and upgrade assistance.
9. Terms, renewals, entitlements, and commercial limits in order forms.

Store sales/contract confirmations and technical support confirmations alongside the selected architecture.

## 10. Designing Policies and Waivers

### 10.1. Policies Need Owners

Each policy should specify:

- Risk category: malicious, vulnerability, license, integrity, namespace, or other;
- Severity/threshold and applicable stage;
- Component/version scope;
- Action: monitor, warn, fail build, quarantine, or block;
- Waiver criteria, approver, rationale, and expiry;
- Exception review/renewal;
- Metrics to track effectiveness.

Never create indefinite waivers just to unblock builds. Waivers require narrow scope, accountable owners, and expiration dates.

### 10.2. Firewall Policies and Proxy Scope

Select policies per protected repository/proxy and dependency behavior. Best practices recommend:

- Letting builds retrieve existing dependencies before turning on enforcement to prevent sudden breakage;
- Enabling enforcement selectively on supported proxy repositories;
- Starting by blocking clear risks such as malicious components, integrity concerns, critical vulnerabilities, and organization-banned licenses;
- Defining handling for components unrecognized by intelligence;
- Communicating clear waiver request workflows;
- Avoiding deletion of legacy components solely due to newly discovered risks if doing so breaks older builds.

These are general rollout guidelines; exact thresholds and policies must be approved by security/legal/product owners.

### 10.3. Waiver Lifecycle

```mermaid
flowchart TD
    BLOCK[Component quarantined or policy violation] --> REQ[Developer submits waiver request]
    REQ --> REVIEW[Security and license review]
    REVIEW -->|Reject| KEEP[Keep blocked and remediate]
    REVIEW -->|Approve scoped exception| WAIVER[Create waiver with rationale and expiry]
    WAIVER --> RELEASE[Release component through supported workflow]
    RELEASE --> MONITOR[Monitor use and waiver expiry]
    MONITOR --> EXPIRE{Expired or risk changed?}
    EXPIRE -->|Yes| REVIEW
    EXPIRE -->|No| MONITOR
```

A waiver is conditional risk acceptance—not altering evaluation results or erasing violations. Retain records of approvers, scopes, rationales, expirations, and re-review decisions.

## 11. Integrating with CI/CD Pipelines

### 11.1. Combined Flow

1. CI resolves dependencies via protected Nexus groups/proxies.
2. Firewall evaluates new components at the proxy against policy and quarantines if needed.
3. Build proceeds with served dependencies.
4. Lifecycle evaluates the application/build at integration stages.
5. Pipeline enforces quality gates per severity/waiver policies.
6. Artifacts release into hosted repositories after passing gates.
7. Store reports, application/build IDs, commits, artifact digests, and decisions.

### 11.2. Identifying Failure Sources

| Build Failure | Where to Check |
| --- | --- |
| Dependency download blocked | Firewall quarantine/policy or repository access |
| Lifecycle policy evaluation failed | Lifecycle violation/quality gate |
| Cannot connect to IQ Server | Network, TLS, token, service availability, compatibility |
| Component Unknown | Unsupported ecosystem/proxy or unrecognized metadata |
| Waiver not taking effect | Scope, expiry, component/version, policy, or sync |
| Build passes despite lingering risks | Stage unscanned, integration missing data, or gate non-enforcing |

Error messages to developers should name the component, repository, policy, owner, and how to request a review—never just generic error codes.

### 11.3. Secrets and Access Control

- Use dedicated service identities for Nexus ↔ IQ and CI ↔ Lifecycle;
- Store tokens in secret managers/CI credential stores;
- Grant least-privilege permissions to integration accounts;
- Never commit IQ user tokens or license files;
- Mask logs and never print `Authorization` headers;
- Rotate credentials per policy, checking for downtime during updates;
- Restrict network paths across Nexus, IQ, CI, and external services;
- Audit changes to repositories, policies, waivers, and credentials.

## 12. PoC: License-Based Integration and Acceptance

### 12.1. Entry Criteria

- Supported Nexus version/edition;
- Valid Lifecycle/Firewall entitlements;
- IQ Server version meeting minimum and compatibility matrix if self-hosted;
- Supported CI platform/client/plugin;
- Maven/npm/Docker lab proxies or Sonatype-supported ecosystems;
- A test dependency set containing clean components, policy-violating components, and unrecognized components;
- Separate accounts/credentials for operators, developers, and integrations.

### 12.2. Step A — Verify License

1. Record Nexus edition/version and deployment model.
2. Check license file/tenant entitlements.
3. Record IQ Server version and solution capabilities.
4. Cross-check minimum requirements and integration matrix.
5. Confirm desired features against documentation/contracts.

### 12.3. Step B — Connect IQ Server

1. Install/provision IQ Server per deployment model.
2. Configure TLS, DNS, firewalls, and service identities.
3. Connect Nexus to IQ Server per release instructions.
4. Verify connection/health.
5. Select lab repositories to protect.

Do not run commands/APIs from another version's documentation without verifying; UI, endpoints, and token workflows can differ.

### 12.4. Step C — Audit Before Enforcement

1. Enable capability/audit on lab proxies.
2. Have consumers download a representative set of dependencies.
3. Review component results and unknowns.
4. Identify the application's existing dependencies.
5. Tune policies and notify developers.

### 12.5. Step D — Quarantine Test

1. Select a safe lab component with a clear test violation.
2. Configure policy action/quarantine on the test proxy.
3. Request the component with a consumer client.
4. Confirm the client cannot download through the proxy while quarantined.
5. Inspect Firewall results/audits.
6. Create a scoped/expiring waiver in the lab, releasing via supported workflow.
7. Re-download and verify results/audits.

### 12.6. Step E — Lifecycle CI Test

1. Connect a supported CLI/plugin to an application ID.
2. Run evaluation on a sample build.
3. Verify reports/violations.
4. Test both passing and failing builds per lab policy.
5. Test waivers and expiration if supported by workflow.
6. Store build ID, commit, policy result, and report reference.

### 12.7. Step F — Acceptance Table

| Check | Expected Result | Evidence |
| --- | --- | --- |
| License entitlement | Entitlement exists for exact features/deployment | License/contract reference |
| Version compatibility | Nexus/IQ/plugins within supported matrix | Version inventory |
| IQ connectivity | Stable Nexus connection, valid TLS | Health/connection evidence |
| Proxy audit | Components evaluated per repository policy | Firewall result |
| Quarantine | Violating components blocked through proxy | Client error + quarantine record |
| Waiver/release | Approved waivers process with exact scope/expiry | Approval/audit record |
| Lifecycle evaluation | CI submits evaluations and receives results | CI log/report reference |
| Quality gate | Policies fail/pass as expected | Pipeline run |
| Developer workflow | Clear notifications and remediation paths | Runbook/test feedback |
| Recovery | Restore/reconnect per runbook | Recovery test record |

**Pass Criteria:** entitlements and versions verified; proxy quarantine operates on supported formats; Lifecycle evaluations and CI gates work per policy; waivers are audited; developers have a clear remediation path when components are blocked.

## 13. Operations, Monitoring, and Troubleshooting

### 13.1. Metrics to Monitor

- Number of protected proxy repositories;
- Number of audited and quarantined components;
- Violations by type/severity;
- Open waivers, expired waivers, and resolution turnaround time;
- Build failures caused by Firewall vs. Lifecycle;
- IQ connectivity/latency and evaluation errors;
- Unknown components by ecosystem;
- Time from quarantine to decision;
- Impact on dependency resolution/build duration;
- Version/plugin/compatibility drift.

### 13.2. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Firewall feature missing despite Pro license | Missing Firewall entitlement or IQ connection | Verify add-on license, versions, and connection |
| Pro+ does not enable Firewall on self-hosted | Nexus below 3.97 or IQ below 208 | Check upgrade paths/versions, install separate IQ, apply license |
| Nexus cannot connect to IQ Server | Wrong DNS/TLS/firewall/token/URL | Check network, certificates, endpoint, and service credentials |
| Firewall audits but does not quarantine | Quarantine option disabled or wrong policy action | Check capability/policy per proxy |
| Legacy dependencies unexpectedly blocked | Enforcement enabled before evaluating existing dependencies | Audit baseline and adjust rollout per best practices |
| Many Unknown components | Unsupported proxy/format or unrecognized components | Check supported source list and metadata |
| CI fails without Firewall violations | Lifecycle evaluation or build integration failed | Identify stage, application ID, and IQ result |
| Build downloads dependencies despite failing policy | CI gate not enforcing, alternate proxy, or non-Nexus cache | Check actual endpoint, stage, and caches |
| Waiver does not release component | Wrong component/version/scope, expired, or other policy | Cross-check waiver record and repository results |
| Plugin/CLI lacks expected feature | Version/deployment lacks capability | Check compatibility matrix and release notes |
| Quarantine disrupts multiple teams | Overly broad policy or rollout lacked baseline | Narrow scope, communicate, process waivers, assess impact |

### 13.3. Build Failure Decision Tree

1. Dependency download rejected from Nexus proxy? Check repository results/quarantine first.
2. Firewall violation present? Identify policy, component, and waiver workflow.
3. No Firewall result? Verify the proxy is protected and format/upstream is supported.
4. Build passed dependency step but Lifecycle gate failed? Read application evaluation/report.
5. No evaluation found? Check plugin/CLI, application ID, network, credentials, and version compatibility.
6. Is the actual endpoint a protected Nexus group/proxy? Check mirrors, alternate registries, local caches, and direct Internet fallbacks.

## 14. Operational Responsibilities

| Role | Responsibility |
| --- | --- |
| License/procurement owner | Verify subscriptions, renewals, entitlements, and contracts |
| Nexus administrator | Configure repositories, connections, proxy protection, and availability |
| IQ/Lifecycle administrator | Manage policies, applications, integrations, and intelligence connections |
| AppSec | Risk thresholds, violation reviews, waiver approvals, and metrics |
| Developer team | Remediate dependencies, update lockfiles, and comply with proxies |
| CI/CD owner | Integrate stages, service identities, quality gates, and evidence |
| Platform/SRE | Network, TLS, sizing, backups, monitoring, and recovery |

Separating owners prevents one person from altering policies, self-approving waivers, and bypassing gates without audit oversight.

## 15. Pre-Production Checklist

- [ ] Clearly defined scope: SDLC evaluation, proxy enforcement, or both.
- [ ] Licenses/entitlements confirmed in contract/tenant.
- [ ] Nexus edition/version meets requirements.
- [ ] IQ Server version and deployment model are compatible.
- [ ] Cloud and self-hosted requirements are not mixed up.
- [ ] CI plugins/CLI/platforms appear in the integrations compatibility matrix.
- [ ] Package ecosystems/proxy upstreams are on the current supported list.
- [ ] TLS, DNS, firewalls, and service identities tested.
- [ ] Target repositories to protect clearly identified.
- [ ] Dependency baseline audited before broad enforcement.
- [ ] Policies include owners, severities, actions, and waiver expirations.
- [ ] Developers know where to request review for quarantined components.
- [ ] Lifecycle gates run at the right stages and pass/fail per policy.
- [ ] Firewall quarantine tested successfully on a lab proxy.
- [ ] No direct bypass paths outside Nexus exist.
- [ ] Logs, reports, digests, and CI evidence stored securely.
- [ ] Metrics, alerts, backup/restore, and upgrade plans ready.
- [ ] Controlled rollback/quarantine-disable plan exists for severe disruptions.

## 16. References

Verify against current Sonatype documentation and your exact versions prior to deployment:

1. [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): Nexus Repository editions and entitlements, including Pro+.
2. [Sonatype Repository Firewall](https://help.sonatype.com/en/repository-firewall.html): Firewall purpose, deployment requirements, IQ/Nexus minimum versions, and supported ecosystems.
3. [Getting Started with Self-Hosted Repository Firewall](https://help.sonatype.com/en/repository-firewall-getting-started.html): installing IQ Server, licensing, and connecting Nexus.
4. [Getting Started with Repository Firewall Cloud](https://help.sonatype.com/en/getting-started-with-repository-firewall-cloud.html): cloud deployment workflow.
5. [License and Features](https://help.sonatype.com/en/licensing-and-features.html): license and feature matrix.
6. [Integrations Capability Matrix](https://help.sonatype.com/en/integrations-compatibility.html): Lifecycle integrations by platform/deployment and license conditions.
7. [Repository Results View](https://help.sonatype.com/en/repository-results-view.html): component requests, evaluations, and proxy results.
8. [Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html): quarantine states and waivers/releases.
9. [Repository Firewall Best Practices](https://help.sonatype.com/en/repository-firewall-best-practices.html): enforcement rollout, proxy scope, quarantine, and waiver guidance.
10. [Sonatype CI and CLI Integrations](https://help.sonatype.com/en/ci-and-cli-integrations.html): policy evaluation via CLI/CI.

Entitlements, supported ecosystems, and feature matrices may change. Use your contract/tenant and release documentation at the time of purchase/deployment to finalize decisions.

## 17. Summary

Lifecycle and Repository Firewall both reduce dependency risk, yet operate at different control points. Lifecycle evaluates applications/components across SDLC stages and can serve as a CI quality gate; Repository Firewall inspects new components flowing through proxy repositories, auditing and quarantining when policy dictates. Integrating both builds layered controls from the moment a dependency enters a repository until an application is built and released.

Deployment decisions must begin with licenses/entitlements, deployment models, Nexus/IQ versions, supported ecosystems, and CI integration matrices. With self-hosted Pro+ starting in Nexus Repository 3.97.0, Firewall entitlement is included, though IQ Server 208+ must still be installed separately and connected; self-hosted Pro requires an add-on Firewall entitlement alongside published minimum versions. After verifying licenses, audit baselines, roll out quarantine in phases, establish expiring waivers, and measure developer/build impact. A PoC succeeds only when policy evaluation, proxy enforcement, readback, auditing, and violation handling all work in real workflows.
