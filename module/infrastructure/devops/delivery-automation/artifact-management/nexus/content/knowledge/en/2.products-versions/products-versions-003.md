# Comparing Community Edition, Pro, and Pro+ by Need

## Lesson Objectives

After this lesson, you will be able to:

- Explain the core value of Sonatype Nexus Repository in the build/release chain and distinguish **Community Edition (CE)**, **Pro**, and **Pro+**.
- Read the feature matrix according to real requirements: capacity, availability, authentication, storage, backup/restore, dependency intake policies, and operational costs.
- Use actual metrics on components, requests, SLA/RPO/RTO requirements, and supply chain risk to recommend the right edition.
- Plan testing, upgrades, and acceptance criteria when adopting Nexus Repository in CI/CD.

> **Reference date: November 30, 2026.** Sonatype introduced **Pro+** starting with the Nexus Repository **3.97.0** line (October 2026). The vendor has also introduced **Enterprise** starting with 3.98.0; this lesson focuses on the three editions CE, Pro, and Pro+ as scoped. Tier names, entitlements, and features can change by version/deployment model; verify official documentation and contracts before purchasing or upgrading.

## 1. Why Distinguish the Editions?

Nexus Repository is the central hub for packages and builds that development teams rely on daily: Maven, npm, PyPI, NuGet libraries, Docker/OCI container images, Helm charts, and many other formats. In delivery automation pipelines, it enables CI/CD to resolve dependencies from a controlled endpoint, store internal artifacts, and reuse released versions.

Three repository concepts to understand before comparing editions:

| Repository Type | Role | Usage Examples |
|---|---|---|
| **Hosted** | Stores content published by the organization | Internal release JARs, private npm packages, application images |
| **Proxy** | Serves as an access/cache point for external repositories | Maven Central, npm registry, Docker Hub |
| **Group** | Provides a single read URL combining multiple format-compatible hosted/proxy repos | Maven group for developers and CI, npm group across all projects |

**CE, Pro, and Pro+ all solve the core artifact repository problem.** Higher tiers are typically chosen for *operational stability, enterprise governance, or dependency control right at organizational ingress*—not simply to use Maven, npm, or Docker.

For example, a five-person team can deploy CE, set up Maven hosted/proxy/group repositories, configure Jenkins, and enforce upload permissions. A multi-team organization needing very low downtime, enterprise IdP login, and disaster recovery will evaluate Pro. If workflows must also automatically block malicious packages, unauthorized licenses, or risky dependencies before builds consume them, Pro+ is the option to evaluate.

## 2. Comparison Table for Decision Making

The tiers below are summarized from Sonatype's [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html), [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html), and [Community Edition Onboarding](https://help.sonatype.com/en/ce-onboarding.html).

| Criterion | Community Edition | Pro | Pro+ |
|---|---|---|---|
| **Best suited for** | Individuals, small teams, non-mission-critical repositories | Multi-team production CI/CD requiring resiliency and official support | Organizations needing both Pro capabilities **and** dependency risk control at intake |
| **License/cost** | Free; self-operated by the organization | Paid, by commercial tier/contract and usage | Paid; adds Repository Firewall entitlement |
| **Deployment** | Self-hosted | Self-hosted; Sonatype-managed cloud service available | Self-hosted; Sonatype-managed cloud service available |
| **Published CE limits** | Up to **40,000 components** and **100,000 requests/day** | No CE free-tier cap; check commercial quotas in contract | Same as Pro; check commercial quotas in contract |
| **Maven/npm/Docker and common formats** | Yes, subject to format technical requirements | Yes | Yes |
| **Hosted/proxy/group, REST API, basic permissions** | Yes | Yes | Yes |
| **External PostgreSQL, LDAP, basic backup/restore** | Yes | Yes | Yes |
| **High Availability/clustering and resilient deployment options** | Not included in CE feature list | Yes | Yes |
| **Enterprise SSO via SAML/OIDC** | Not included in edition table | Yes | Yes |
| **Replication for DR, recovery of accidentally deleted components** | Advanced features not included | Yes | Yes |
| **Component tagging, staging/build promotion** | Not included per feature matrix | Yes | Yes |
| **Automated blocking/quarantine of malware on dependency download** | No built-in Repository Firewall | Can be combined by purchasing separate Firewall entitlement | **Includes Repository Firewall entitlement** |
| **Policy gates by CVSS, risk, package age; license control** | Not built-in | Requires additional Firewall entitlement | Available via Firewall; requires policy configuration |
| **Control of dependencies used by AI agents/MCP** | Not built-in | Requires appropriate solution/entitlement | Available within supported Firewall scope and formats |
| **Vendor commercial support channels** | Primarily docs/community | Included per contract tier | Included per contract tier |

**Two common misconceptions:**

1. **Having format support does not mean having supply chain protection.** For example, all three editions can serve npm; blocking an npm release containing malware before it is downloaded is a separate capability requiring Repository Firewall and proper configuration.
2. **Cloud storage needs separate verification.** Sonatype's detailed feature matrix marks **AWS S3 Blob Stores** as available in CE, whereas the edition comparison page groups cloud blob storage (S3/Azure/GCS) into Pro and above. The two pages are not completely consistent on this point. If S3 on CE is a hard requirement, verify it for your exact version and test in practice before treating it as a purchasing criterion; Azure Blob and Google Blob are placed in Pro/Pro+ in the detailed feature matrix.

### Understanding CE's 40,000 / 100,000 Thresholds Correctly

Sonatype states that CE supports **40,000 total components** and **100,000 requests per day**. When either limit is exceeded, a safeguard may **pause adding new components** until usage drops back below both thresholds. Therefore, do not treat these limits as mere guidelines while continuing to scale production.

- **Component** is the unit managed in repositories. Counts must be measured in Nexus, including both proxy/cache activity and hosted repositories—not merely by counting projects or self-published application versions.
- **Requests/day** measures traffic hitting the Nexus service. A single pipeline run can send many requests; the number of CI jobs does not directly equal the number of requests. Use actual measurements from **Usage Center**/admin screens instead of relying on rough multiplication.
- CE free-tier caps are usage limits. With Pro/Pro+, **quotas, billing, and support terms may still apply per contract**, even though CE's specific caps do not apply.

Rough example: 80 pipelines/day × an average of 150 requests/pipeline = **12,000 requests/day** from CI alone, excluding developers and other tasks. If actual measurements show 35,000 components and 85,000 requests/day with a rapid upward trend, CE is already nearing the zone where an upgrade plan is needed. If peak days hit 130,000 requests, evaluate Pro or perform measured load reduction rather than looking only at monthly averages.

## 3. Deep Dive into Each Edition

### 3.1. Community Edition: A Solid Starting Foundation

**Choose CE when** volumes are small, the team accepts self-operation, and HA clustering, SAML/OIDC SSO, or automated malware blocking at the proxy gateway are not required.

Things a DevOps team can still accomplish on CE:

- Create Maven/npm/Docker repositories as needed; aggregate read URLs via groups.
- Apply repository credentials, roles, and privileges following least privilege; configure LDAP if needed.
- Use APIs, cleanup policies, capacity monitoring, and routine maintenance per specific feature/deployment capabilities.
- Run an external PostgreSQL database, execute backups/restores, and perform recovery drills as baseline operations.
- Integrate Jenkins, GitLab CI/CD, GitHub Actions, or build tools via the respective repository endpoints.

**Key limitations:** CE lacks Pro's HA/clustering, enterprise SSO, and advanced DR orchestration; it does not include Repository Firewall policies like Pro+. Even running CE on Kubernetes or with external PostgreSQL **does not automatically make CE a Sonatype-supported HA deployment**.

**Suitable scenario:** a pilot product team with 12,000 components, 20,000 requests/day, daily backups, and tolerance for scheduled maintenance windows. CE can fit if restore tests succeed and the team has designated operational ownership.

### 3.2. Pro: Prioritizing Reliability, Governance, and Production Operations

**Choose Pro when** the repository is shared infrastructure, a Nexus outage stalls builds/deployments across multiple teams, or enterprise operational standards apply.

Notable capabilities compared to CE:

- **HA/resiliency:** architectural options to handle load and maintain service if a component fails under supported deployment topologies; still requires proper DB, storage, load balancer, and upgrade planning.
- **Identity governance:** SAML/OIDC SSO integrates with corporate IdPs and account lifecycles while maintaining role-based repository permissions.
- **Recovery:** depending on architecture, includes replication/DR and recovery of accidentally deleted components; does not replace tested backups and runbooks.
- **Release workflows:** component tagging, staging/build promotion, and advanced artifact management operations.
- **Support:** engage Sonatype under commercial SLAs for incidents or complex upgrades.

**Pro does not block dangerous packages at ingress by default.** If Firewall is the only added need, Pro can be paired with a **separately purchased Repository Firewall entitlement**; compare that option against Pro+ in terms of feature scope, cost, and real-world operations.

**Suitable scenario:** 30 application teams sharing 120,000 components and 280,000 requests/day, requiring SSO, short RTO, and pipelines deploying multiple times per day. Pro is a better fit than CE even if the organization has not yet enforced malware intake policies.

### 3.3. Pro+: Adding a Dependency Control Gate to Pro Capabilities

**Choose Pro+ when** the organization needs to analyze and make policy decisions **before external dependencies are served to developers, agents, or CI**. Pro+ builds on Pro and **includes the Repository Firewall entitlement**, enabling policies such as:

- Detecting and blocking/quarantining malicious packages, including emerging threats covered by Sonatype intelligence.
- Blocking or flagging packages with critical vulnerabilities, excessive risk scores, overly recent release ages, or architectural policy violations.
- Enforcing software license obligations before dependencies enter active use.
- Protecting package, container, and certain AI/MCP dependency streams **within supported Firewall formats and versions**; track the current compatibility matrix.
- Granting approved waivers with documented justification and expiration dates to handle false positives or legitimate business needs.

**Easy-to-miss self-hosted deployment detail:** Starting in Nexus Repository **3.97.0**, a Pro+ subscription includes Nexus Repository and Firewall entitlements; however, **Repository Firewall runs inside IQ Server**. Therefore, you must **deploy IQ Server version 208 or higher separately**, connect IQ Server to Nexus, and configure which repositories are protected. If you apply a Pro+ license on self-hosted Nexus **older than 3.97.0**, the system continues operating as **Pro** without the expected Pro+ capabilities. On Nexus Cloud, Sonatype manages service components per the tenant's edition, so verify cloud vs. self-hosted operational differences before finalizing architecture.

**Pro+ does not mean every package is safe or every policy works automatically upon applying a license.** Effectiveness depends on connectivity, protected repository scope, policy tuning, intelligence updates, waiver handling, and testing blocked/quarantined flows. Application testing, secret management, and dependency update processes must still be maintained.

**Suitable scenario:** a financial organization with moderate request volume that is required by regulation to stop malicious packages and license-violating libraries at repository ingress. Here, risk control outweighs raw component counts, making Pro+ worth piloting even if load has not crossed CE caps.

## 4. CI/CD Flow and Practical Differences

All editions share the same core repository model. Simple architecture example:

~~~mermaid
flowchart LR
    Dev["Developer / CI runner"] --> Group["Nexus: Maven/npm group"]
    Group --> Hosted["Hosted: internal artifacts"]
    Group --> Proxy["Proxy: external dependencies"]
    Proxy --> Gate{"Intake policy<br/>(when Firewall configured)"}
    Gate -->|Allow| Upstream["Upstream registry"]
    Gate -->|Block or quarantine| Review["Quarantine / owner review"]
~~~

*Conceptual diagram:* With CE and Pro without Firewall, the proxy communicates directly with upstream (skipping the Gate step). With Pro+ and Firewall, evaluation/blocking applies only to repositories and content types configured for protection. The evaluation position in the diagram explains access decisions rather than exact internal HTTP sequencing.

### Maven and npm Usage Examples

Suppose the team creates a Maven group named **maven-public** and an npm group named **npm-all**. Client configuration toward Nexus is largely identical across editions.

~~~xml
<!-- Example in ~/.m2/settings.xml: mirror for dependency resolution -->
<settings>
  <mirrors>
    <mirror>
      <id>company-nexus</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

~~~bash
# npm: read packages through the group
npm config set registry https://nexus.example.org/repository/npm-all/
npm ci
~~~

To **publish**, CI must target the appropriate **hosted repository** (or a separately supported publish method) using an account/token with write permissions on that repository. Do not default to publishing to a group URL out of habit: deploying through a group is edition-conditional, and standard practice across teams is to separate read and write endpoints. For Docker/OCI, use the configured registry endpoint/TLS connector; do not assume Maven or npm URL patterns apply to Docker.

**Impact on builds:** When Firewall blocks a dependency, the Maven/npm job may receive a package download error and fail. This is expected policy behavior; instruct developers on how to inspect the root cause, switch to a compliant version, or request an authorized waiver. Never reconfigure jobs to hit public registries directly to "bypass" the control.

### Additional Workflows to Design for Pro+

1. Specify which proxy repositories act as external dependency ingress points and which scope requires inspection.
2. Define policies by risk severity, license, package age, and project group; establish a dry-run/staging period before enforcing blocks.
3. Connect IQ Server/Firewall and verify both an allowed dependency and one that must be quarantined or blocked.
4. Configure review, waiver, expiration, and audit workflows; ensure only authorized roles can approve exceptions.
5. Measure legitimate block rates, false positives, exception turnaround times, and build impact, adjusting policies with documented change control.

## 5. Selecting an Edition from Real Requirements

Do not start with "how many developers require buying Pro?". Measure **four requirement groups** first, then pick the edition.

| Discovery Question | Data/Criteria to Collect | Impact on Selection |
|---|---|---|
| **Capacity and growth?** | Current components, peak requests/day, 6–12 month forecast, new cache frequency | Near/over CE's 40,000 or 100,000 caps: evaluate Pro/Pro+ |
| **Service criticality?** | Number of pipelines relying on Nexus, SLO, RPO/RTO, maintenance windows, HA/DR needs | Need HA/replication/advanced recovery: consider at least Pro |
| **Governance and operations?** | SAML/OIDC IdP, authorization model, auditing, vendor support requirements | Need SSO or enterprise capabilities: Pro or above |
| **Dependency risk?** | Malware, CVSS, license, supply chain rules, pre-build blocking, exception workflow | Need Firewall right at ingress: consider Pro+ or Pro + standalone Firewall |

### Quick Decision Tree

~~~text
Is it mandatory to block malware/risks/licenses right as dependencies enter?
  Yes -> Evaluate Pro+ (or Pro + standalone Firewall) and test policies.
  No
    Are HA, enterprise SSO, advanced DR, or exceeding CE limits required?
      Yes -> Evaluate Pro.
      No  -> Start with CE; monitor usage, backups, restores, and growth.
~~~

This is a **starting point**, not a final purchasing decision. If you must deploy across multiple geographic regions, use a CDN, or coordinate distribution globally, also evaluate **Enterprise**, an edition Sonatype introduced beyond the three-edition scope of this lesson.

### Three Decision Scenarios

**Scenario A — Small team operating lean.** A team has about 8,000 components, 15,000 requests/day, tolerates 1–2 hours of maintenance, and uses internal authentication. **CE** is a reasonable choice. Conditions: set up roles, HTTPS, backup jobs, and restore tests; add growth alerts so you do not hit limits unexpectedly.

**Scenario B — Shared CI/CD platform.** Multiple departments share 85,000 components and ~150,000 requests/day, requiring corporate IdP, continuous deployment schedules, and short recovery times. **Pro** is the right baseline: design HA/DB/storage per supported documentation, measure real RPO/RTO through drills, and clarify contracted support tiers and consumption limits.

**Scenario C — Supply chain control gateway.** An enterprise has 25,000 components and 50,000 requests/day, yet regulations mandate blocking malicious packages, enforcing license/CVSS policies, and auditing exception approvals. **Pro+** should enter a PoC even though CE could handle the raw counts. The PoC must prove that a dependency is blocked at the proxy, surfaces a clear reason, has an assigned owner to resolve it, and has no direct upstream bypass path.

## 6. Total Cost of Ownership and Acceptance Criteria

**License price is only part of TCO (total cost of ownership).** Account for storage (data, backups, and network traffic), databases, networking, TLS/IdP, Nexus compute hosts, on-call effort, vendor support, DR environments, and—for self-hosted Pro+—the IQ Server/Firewall infrastructure. With Nexus Cloud, pricing may be consumption/usage-based; self-hosted also depends on commercial packaging. List prices and quotas can change, so use current quotes and contracts rather than hardcoded numbers in designs.

A practical acceptance test template:

| Area | Example Testable Criterion |
|---|---|
| Access | Only the CI service account can upload to hosted releases; developers have read-only access |
| Continuity | Simulate a node failure/recovery and measure recovery time against the agreed RTO |
| Data recovery | Perform a test restore from backup in an isolated environment; verify metadata and blob integrity |
| Throughput | Load-test at forecasted peak requests; verify error rate/latency and cache disk usage |
| Pro+ security | A test dependency is blocked by policy; events and waivers capture approvers and audit logs |
| Cost | Compare 12-month TCO projections for self-operated CE, Pro, and Pro+ against actual demand |

In particular, **HA does not replace backups**: if an admin accidentally deletes data or corrupt data replicates, all nodes can be affected. Combine least-privilege permissions, consistent database/blob backups, restore drills, and incident runbooks.

## 7. Implementation or Upgrade Roadmap

1. **Measure baseline:** pull numbers from Usage Center and real monitoring; inventory hosted/proxy/group repositories, formats, tokens/roles, storage, cleanup jobs, hourly/daily traffic, and critical upstreams.
2. **Lock requirements:** document SLO, RPO, RTO, peak load, SSO/HA/DR needs, dependency compliance mandates, growth forecasts, and budget constraints.
3. **Run a PoC on the candidate edition:** verify Maven/npm/Docker endpoints, builds and publishes, restores, and performance; for Pro+, test block/quarantine/waiver flows using safe test packages and agreed control policies.
4. **Verify versions and licenses:** check Sonatype's supported upgrade paths; specifically, self-hosted Pro+ requires Nexus 3.97.0+ and IQ Server 208+ for Firewall. Confirm plugin, database, runtime, blob store compatibility, and downtime windows.
5. **Execute a planned transition:** take and verify backups before upgrading, prepare rollback/runbooks, update CI configs in waves, and verify permissions and upstream paths.
6. **Accept and monitor:** compare pre/post metrics, run one publish and one resolve smoke test per major format, rehearse incident procedures, verify alerts, and train support staff.

### Common Pitfalls

- **Assuming CE cannot serve multiple formats or lacks permissions.** CE supports hosted/proxy/group, many formats, RBAC, and APIs; distinguish baseline repository features from enterprise features.
- **Treating Pro as an out-of-the-box malware scanner.** Firewall intake requires an additional entitlement or Pro+, plus configured policies.
- **Treating Pro+ as a single license flag.** Self-hosted also requires the right Nexus version, IQ Server, and integration setup; policies do not protect repositories left out of scope.
- **Sizing by average requests while ignoring peaks and component counts.** CE has **two** thresholds to watch; proxy caches also count toward growth.
- **Testing only happy-path builds without failure scenarios.** You must verify restores, upstream outages, full disks, permission denials, policy blocks, and vendor support escalation.

## 8. Post-Lesson Self-Check

1. A team has 10,000 components, 30,000 requests/day, and no HA or SSO requirements. Which edition should they trial first, and what should they monitor?
2. Two teams share Nexus, and the company requires SAML login plus fast recovery if one node fails. Why is CE no longer suitable even if request volume remains low?
3. An enterprise on Pro wants to block malware packages before CI downloads dependencies. What entitlement options exist, and what must the PoC verify?
4. After installing a Pro+ license on self-hosted Nexus 3.96, the admin does not see Firewall working. Which version, IQ Server, and configuration prerequisites must be checked?
5. Why can an accurate quarantine policy still fail to protect builds if developers retain direct access to public registries?

**Answer guidance:** (1) CE, tracking both limits plus backups/restores; (2) HA/SSO requirements drive Pro or higher; (3) Pro + standalone Firewall or Pro+, testing block/waiver flows; (4) upgrade to supported 3.97.0+, deploy IQ 208+, and configure integration; (5) bypass paths must be closed and endpoints/policies unified across the entire build flow.

## Official References

- [Sonatype — Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): edition comparisons, limits, and self-hosted Pro+ prerequisites.
- [Sonatype — Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html): detailed format and feature lookup by edition.
- [Sonatype — Community Edition Onboarding](https://help.sonatype.com/en/ce-onboarding.html): 40,000 components / 100,000 requests per day caps, Usage Center, and onboarding conditions.
- [Sonatype — 2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): releases and changes in the 3.97/3.98 lines.
- [Sonatype — Nexus Repository Pricing](https://www.sonatype.com/products/pricing): reference for packaging, metering, and quotes; pricing varies by date, region, and contract.
